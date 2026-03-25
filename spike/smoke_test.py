"""
Veridict Phase 0 — Smoke Test Spike

Single-file end-to-end validation of the core hypothesis:
  article → extract claims → verify with LLM

NOTE: This spike uses OpenAI only (no search API).
Verification is done from the model's training knowledge rather than
real-time web retrieval. This is intentional for the spike — it validates
claim extraction quality and verdict coherence before wiring up retrieval.
Production pipeline (Phase 5) adds real-time Serper search + page fetching.

Usage:
  1. Add OPENAI_API_KEY to .env (or set it in your shell)
  2. pip install -r requirements.txt
  3. python smoke_test.py [--url URL]
"""

import argparse
import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field

import httpx
from openai import AsyncOpenAI
from readability import Document

try:
    from config import OPENAI_API_KEY
except ImportError:
    sys.exit("ERROR: spike/config.py not found. Create it from config.py.example.")

if not OPENAI_API_KEY or OPENAI_API_KEY == "sk-...":
    sys.exit("ERROR: Paste your OpenAI API key into spike/config.py")

client = AsyncOpenAI(api_key=OPENAI_API_KEY)

DEFAULT_URL = "https://www.theverge.com/2025/1/21/24348504/donald-trump-ai-safety-executive-order-rescind"

VERDICT_VALUES = [
    "supported",
    "partially_supported",
    "questionable",
    "likely_false",
    "not_fact_checkable",
    "outdated",
]


# ─────────────────────────── Data Classes ───────────────────────────


@dataclass
class ExtractedClaim:
    text: str
    type: str
    temporal_scope: str
    original_text: str = ""


@dataclass
class VerificationResult:
    claim: str
    verdict: str
    explanation: str
    key_facts: list[str] = field(default_factory=list)
    model_used: str = ""
    confidence: float = 0.0


# ─────────────────────────── Step 1: Fetch Article ───────────────────────────


async def fetch_article(url: str) -> tuple[str, str]:
    """Fetch article and extract readable text using readability-lxml."""
    print(f"\n{'='*60}")
    print(f"STEP 1: Fetching article")
    print(f"URL: {url}")
    print(f"{'='*60}")

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as http:
        response = await http.get(url, headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        })
        response.raise_for_status()

    doc = Document(response.text)
    title = doc.title()

    from lxml.html import fromstring
    tree = fromstring(doc.summary())
    text = tree.text_content().strip()

    word_count = len(text.split())
    print(f"  Title:      {title}")
    print(f"  Words:      {word_count}")
    print(f"  Preview:    {text[:200]}...")

    if word_count < 100:
        sys.exit(f"ERROR: Article too short ({word_count} words). Extraction may have failed.")

    return title, text


# ─────────────────────────── Step 2: Extract Claims ───────────────────────────


EXTRACTION_PROMPT = """You are a fact-checking assistant. Extract the top 5 most important
checkworthy factual claims from this article.

Focus on:
- Specific factual assertions (numbers, dates, named events)
- Statistical claims
- Causal claims
- Attribution claims (who said/did what)

Skip: opinions, predictions, vague statements, and obvious truisms.

For each claim:
- text: the claim as a complete standalone sentence (resolve all pronouns)
- type: one of [factual, statistical, causal, predictive, attribution]
- temporal_scope: one of [current, historical, time_unspecified, forecast, recurring]
- original_text: the exact quote from the article

Respond in JSON: {"claims": [...]}"""


async def extract_claims(article_text: str) -> list[ExtractedClaim]:
    """Extract checkworthy claims using gpt-4o-mini."""
    print(f"\n{'='*60}")
    print(f"STEP 2: Extracting claims  (gpt-4o-mini)")
    print(f"{'='*60}")

    t0 = time.time()
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": EXTRACTION_PROMPT},
            {"role": "user", "content": f"<article>\n{article_text[:8000]}\n</article>"},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )
    elapsed = time.time() - t0

    raw = json.loads(response.choices[0].message.content)
    claims = [
        ExtractedClaim(
            text=c["text"],
            type=c.get("type", "factual"),
            temporal_scope=c.get("temporal_scope", "current"),
            original_text=c.get("original_text", ""),
        )
        for c in raw.get("claims", [])
    ]

    usage = response.usage
    cost = (usage.prompt_tokens * 0.15 + usage.completion_tokens * 0.6) / 1_000_000

    print(f"  Extracted {len(claims)} claims in {elapsed:.1f}s")
    print(f"  Tokens: {usage.prompt_tokens} in + {usage.completion_tokens} out  |  ~${cost:.4f}")

    for i, c in enumerate(claims, 1):
        print(f"\n  [{i}] ({c.type}, {c.temporal_scope})")
        print(f"      {c.text}")

    return claims


# ─────────────────────────── Step 3: Verify Claims ───────────────────────────


VERIFICATION_PROMPT = """You are a meticulous fact-checker. Verify this claim using your knowledge.

Follow these steps:
STEP 1: Recall the key facts you know that are relevant to this claim.
STEP 2: Compare those facts to the claim's specific assertions.
STEP 3: Assign a verdict based on the comparison.

Claim: {claim}
Claim type: {claim_type}
Temporal scope: {temporal_scope}

Respond in JSON:
{{
  "step1_facts": ["key fact 1", "key fact 2", ...],
  "step2_comparison": "brief comparison of known facts vs the claim",
  "verdict": one of {verdicts},
  "explanation": "2-3 sentence plain-language explanation of the verdict",
  "confidence": 0.0 to 1.0
}}

Important: if you are uncertain or the claim refers to events very close to your knowledge cutoff,
prefer "questionable" over a confident false/true verdict."""


async def verify_claim(claim: ExtractedClaim) -> VerificationResult:
    """Verify a single claim using gpt-4o chain-of-thought."""
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": VERIFICATION_PROMPT.format(
                    claim=claim.text,
                    claim_type=claim.type,
                    temporal_scope=claim.temporal_scope,
                    verdicts=json.dumps(VERDICT_VALUES),
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    raw = json.loads(response.choices[0].message.content)
    return VerificationResult(
        claim=claim.text,
        verdict=raw.get("verdict", "questionable"),
        explanation=raw.get("explanation", ""),
        key_facts=raw.get("step1_facts", []),
        model_used="gpt-4o",
        confidence=raw.get("confidence", 0.0),
    )


async def verify_all_claims(claims: list[ExtractedClaim]) -> list[VerificationResult]:
    """Verify all claims concurrently."""
    print(f"\n{'='*60}")
    print(f"STEP 3: Verifying claims  (gpt-4o, concurrent)")
    print(f"{'='*60}")

    t0 = time.time()
    results = await asyncio.gather(*[verify_claim(c) for c in claims])
    elapsed = time.time() - t0

    VERDICT_EMOJI = {
        "supported": "\033[92m✓\033[0m",
        "partially_supported": "\033[93m~\033[0m",
        "questionable": "\033[93m?\033[0m",
        "likely_false": "\033[91m✗\033[0m",
        "not_fact_checkable": "\033[90m–\033[0m",
        "outdated": "\033[95m⟳\033[0m",
    }

    for i, r in enumerate(results, 1):
        emoji = VERDICT_EMOJI.get(r.verdict, "?")
        print(f"\n  [{i}] {emoji} {r.verdict.upper()}  (confidence: {r.confidence:.0%})")
        print(f"      Claim: {r.claim}")
        print(f"      {r.explanation}")

    print(f"\n  Verified {len(results)} claims in {elapsed:.1f}s")
    return results


# ─────────────────────────── Step 4: Report ───────────────────────────


def print_report(
    url: str,
    title: str,
    claims: list[ExtractedClaim],
    results: list[VerificationResult],
    total_time: float,
):
    print(f"\n{'='*60}")
    print(f"FINAL REPORT")
    print(f"{'='*60}")
    print(f"Article:  {title}")
    print(f"URL:      {url}")
    print(f"Claims:   {len(claims)}")
    print(f"Time:     {total_time:.1f}s")

    verdict_counts: dict[str, int] = {}
    for r in results:
        verdict_counts[r.verdict] = verdict_counts.get(r.verdict, 0) + 1

    print(f"\nVerdict Distribution:")
    for v in VERDICT_VALUES:
        count = verdict_counts.get(v, 0)
        if count:
            print(f"  {v:25s} {'█' * count} ({count})")

    print(f"\nDetailed Results:")
    for i, (claim, result) in enumerate(zip(claims, results), 1):
        print(f"\n  ── Claim {i} ──────────────────────────")
        print(f"  Type:       {claim.type} | {claim.temporal_scope}")
        print(f"  Text:       {claim.text}")
        print(f"  Verdict:    {result.verdict}  ({result.confidence:.0%} confidence)")
        print(f"  Reasoning:  {result.explanation}")
        if result.key_facts:
            print(f"  Key facts recalled:")
            for f in result.key_facts[:3]:
                print(f"    • {f}")

    print(f"\n{'='*60}")
    print(f"SPIKE LIMITATIONS")
    print(f"{'='*60}")
    print("""
This spike verifies from OpenAI's training knowledge — NOT real-time web retrieval.
That means:
  • Claims near the model's knowledge cutoff may be marked "questionable" correctly
  • Very recent claims (post-cutoff) will always be "questionable" or "not_fact_checkable"
  • The production pipeline (Phase 5) adds Serper search + page fetching for
    real-time evidence, which fixes this

What to evaluate:
  1. Are the 5 extracted claims actually the most important checkworthy ones?
  2. Are pronouns correctly resolved in claim text?
  3. Do the verdicts match your own knowledge of the article's claims?
  4. Are explanations clear and specific (not vague)?
  5. Any obvious hallucinations in the "key facts recalled" section?
""")


# ─────────────────────────── Main ───────────────────────────


async def main():
    parser = argparse.ArgumentParser(description="Veridict Phase 0 Smoke Test (OpenAI only)")
    parser.add_argument("--url", default=DEFAULT_URL, help="Article URL to analyze")
    args = parser.parse_args()

    t0 = time.time()

    title, article_text = await fetch_article(args.url)
    claims = await extract_claims(article_text)

    if not claims:
        sys.exit("ERROR: No claims extracted.")

    results = await verify_all_claims(claims)
    print_report(args.url, title, claims, results, time.time() - t0)


if __name__ == "__main__":
    asyncio.run(main())
