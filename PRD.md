# Veridict — Product Requirements Document

**Version:** 1.0
**Date:** 2026-03-12
**Status:** Draft

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [Product Vision](#2-product-vision)
3. [MVP Scope](#3-mvp-scope)
4. [User Flow](#4-user-flow)
5. [Verdict Taxonomy](#5-verdict-taxonomy)
6. [Evidence Strength Labels](#6-evidence-strength-labels)
7. [UI Design Spec](#7-ui-design-spec)
8. [UX Principles](#8-ux-principles)
9. [Claim Types](#9-claim-types)
10. [Temporal Scope for Claims](#10-temporal-scope-for-claims)
11. [Graceful Degradation Rules](#11-graceful-degradation-rules)
12. [Privacy Policy](#12-privacy-policy)
13. [What is NOT in MVP](#13-what-is-not-in-mvp)
14. [Milestone Plan](#14-milestone-plan)
15. [Eval Strategy](#15-eval-strategy)
16. [Product Principles](#16-product-principles)

---

## 1. Problem Statement

Misinformation spreads faster than corrections. By the time a claim is debunked, it has already reached millions of readers and shaped opinions, decisions, and behavior. The correction rarely catches up.

Existing fact-checking tools — Snopes, PolitiFact, FactCheck.org — are fundamentally reactive and manual. They require users to:

- Notice a suspect claim while reading
- Leave the article they are reading
- Navigate to a separate fact-checking site
- Search for the specific claim
- Interpret a verdict that may be weeks or months old
- Return to the original article and resume reading

This workflow has three fatal flaws:

1. **Friction kills intent.** Most readers will not interrupt their reading flow to fact-check a claim, even if they suspect it is wrong.
2. **Coverage is sparse.** Manual fact-checkers can only investigate a small fraction of published claims. The vast majority of misinformation never gets checked.
3. **The experience is disconnected.** Fact-checking happens outside the context of the article, breaking the reading flow entirely.

The result: readers absorb misinformation passively, with no practical tool to challenge it in the moment.

**The gap:** There is no tool that performs automated, AI-powered fact-checking directly within the reading experience, as the user reads.

**Activation model:** When Veridict is enabled, readable articles are analyzed automatically in the background as the user navigates. There is no per-article "Analyze" button. The user's only action is enabling the global toggle; after that, every article page triggers extraction and verification without further interaction.

---

## 2. Product Vision

**"Verify what you read, as you read it."**

Veridict brings AI-powered fact-checking directly into your browser as a side panel. While you read an article, Veridict silently extracts checkable claims, verifies each one against freshly retrieved web evidence, and surfaces verdicts alongside the source article — without interrupting your reading flow.

Veridict is not a replacement for human judgment. It is a tool to surface evidence, flag uncertainty, and make the cost of verifying claims effectively zero.

**Core belief:** Informed readers make better decisions. The barrier to verification should be as close to zero as possible.

---

## 3. MVP Scope

### In Scope

| Feature | Description |
|---|---|
| Article fact-checking | Text articles only — web pages with readable article content |
| Chrome extension | Side panel UI, popup toggle, content script, background service worker |
| Claim extraction | LLM-powered extraction of checkable factual claims from article text |
| Claim verification | Retrieval-augmented verification using web search + LLM reasoning. Both the retrieval layer and LLM layer support pluggable providers so multiple providers can be tested, swapped, or used for redundancy |
| Evidence display | Sources, snippets, and explanation shown per claim |
| Progressive SSE analysis | Claims stream into the UI as they are verified, not all at once |
| Global on/off toggle | Default OFF; user must explicitly enable Veridict |
| Verdict taxonomy | Six verdict types with color codes (see Section 5) |
| Evidence strength labels | Qualitative labels replacing numeric confidence scores |
| Graceful degradation | Defined fallback behavior for retrieval, LLM, and provider failures |
| Claim limit per article | Top 10 highest-ranked claims analyzed per article (configurable); keeps latency, cost, and UX predictable |

### Out of Scope for MVP

See Section 13 for the explicit exclusion list.

---

## 4. User Flow

The following describes the end-to-end user journey for the MVP.

1. **User installs the extension** from the Chrome Web Store. The global toggle defaults to OFF. No analysis occurs until the user opts in.

2. **User enables the toggle** by clicking the Veridict extension icon in the Chrome toolbar and flipping the toggle in the popup. The extension is now active.

3. **User navigates to an article.** Any page navigation triggers the content script to evaluate whether the page contains a readable article.

4. **Content script extracts article text** using `@mozilla/readability`. This library strips navigation, ads, and boilerplate from the DOM, leaving only the article title, byline, publication date, and body text. If the page does not yield readable article content, the side panel shows a "No article detected" state.

5. **Background Service Worker sends normalized content to the backend.** The extracted article metadata (title, site, date) and body text are sent as a POST request to the Veridict Python backend. The request opens an SSE (Server-Sent Events) connection for the response stream.

6. **Backend streams SSE events progressively.** The backend processes the article in stages:
   - `event: analysis.started` — acknowledged, processing started
   - `event: claims.extracted` — list of extracted claims sent to the client
   - `event: claim.verified` — emitted once per claim as each verification completes
   - `event: analysis.completed` — all claims verified, summary included, stream closes
   - `event: analysis.failed` — unrecoverable error, stream closes with error payload

7. **Side panel shows claims appearing one by one with verdicts.** As each `claim.verified` event arrives, the claim card renders in the side panel with its verdict badge and evidence strength label. Claims do not wait for all others to finish.

8. **User clicks a claim to see evidence sources and explanation.** Clicking a claim card opens the claim detail drawer (slide-in panel). The drawer shows:
   - The claim text
   - The verdict badge
   - A plain-language explanation of the verdict
   - A list of evidence source cards (URL, domain, snippet, strength badge)

9. **User can filter by verdict type.** A filter strip above the claim list allows the user to show only claims matching a specific verdict type (e.g., "show only Questionable and Likely False").

10. **Revisited pages serve cached results.** If Veridict has a recent cached analysis for the same article, it displays cached results immediately without re-contacting the backend. The cache key is `content_hash + domain` (not URL alone), because news sites frequently update articles without changing URLs. A URL-only lookup is used as a fast secondary check, but content hash is authoritative — if the article text has changed since the last analysis, the cache is considered stale. A background refresh is triggered only if the cache is stale (older than the configured TTL or content hash mismatch). Page refreshes, back-navigation, and duplicate tabs all hit the cache first. This reduces backend cost, eliminates redundant LLM/search API calls, and makes revisited articles feel instant.

---

## 5. Verdict Taxonomy

Each verified claim receives exactly one verdict from the following taxonomy. Verdicts are displayed with color-coded badges in the UI.

| Verdict | Color | Hex | Definition |
|---|---|---|---|
| **Supported** | Green | `#22C55E` | Multiple reliable sources confirm this claim. The evidence is consistent and comes from high-quality, independent sources. |
| **Partially Supported** | Amber | `#F59E0B` | Some evidence supports the claim, but with meaningful caveats, missing context, or important nuance that changes the interpretation. |
| **Questionable** | Amber-Orange | `#F97316` | Conflicting evidence exists, or the available sources are of low reliability. The claim cannot be confidently confirmed or denied. |
| **Likely False** | Red | `#DC2626` | Strong evidence from reliable sources directly contradicts this claim. The weight of evidence points toward the claim being false. |
| **Not Fact-Checkable** | Gray | `#6B7280` | The claim is an opinion, prediction, value judgment, or otherwise unfalsifiable statement that cannot be verified against evidence. |
| **Outdated** | Purple | `#8B5CF6` | The claim was accurate at some point but has been superseded by newer, more current information. |

### Verdict Assignment Guidelines

- The LLM assigns verdicts based on the retrieved evidence, not prior training knowledge.
- If retrieved evidence is insufficient to distinguish between verdicts, the claim should receive "Questionable" rather than "Likely False."
- "Not Fact-Checkable" is assigned at claim extraction time, before retrieval, when the claim is structural (opinion, prediction, value statement).
- "Outdated" requires at least one source that explicitly notes supersession or a more recent source that contradicts an older one.

---

## 6. Evidence Strength Labels

Numeric confidence scores (e.g., "73% confident") are not shown in the Veridict UI. Research on trust calibration shows that precise-looking numbers create false certainty and are misinterpreted by users. Instead, Veridict uses the following qualitative evidence strength labels.

| Label | Criteria | Display Context |
|---|---|---|
| **Strong evidence** | 3 or more corroborating high-quality sources (established news outlets, government sources, peer-reviewed research, primary sources) | Shown on claim card and in detail drawer |
| **Mixed evidence** | Sources partially agree or disagree; evidence is present but not conclusive | Shown on claim card and in detail drawer |
| **Limited evidence** | Fewer than 3 sources found, or sources are of marginal quality; low confidence in verdict | Shown on claim card and in detail drawer |
| **Insufficient evidence** | Unable to find relevant sources for this claim; verdict is highly uncertain | Shown on claim card; detail drawer explains why |

The evidence strength label is independent of the verdict. A claim can be "Supported" with "Limited evidence" (one strong source) or "Questionable" with "Mixed evidence" (multiple conflicting sources).

### Source Priority

When evaluating evidence, Veridict prioritizes sources in the following order. Higher-priority sources carry more weight in verdict determination and receive higher relevance scores.

| Priority | Source Type | Examples |
|---|---|---|
| 1 | Primary sources and official records | Court documents, published datasets, official transcripts, press releases from the subject |
| 2 | Government and public-agency sources | CDC, BLS, WHO, national statistics offices, regulatory filings |
| 3 | Peer-reviewed and academic sources | Published research papers, meta-analyses, institutional reports |
| 4 | Major reputable reporting | Established news organizations with editorial standards and correction policies |
| 5 | Secondary and lower-trust sources | Blogs, opinion sites, aggregators, social media — used only when higher-quality evidence is unavailable |

This hierarchy is a product-level principle, not just an implementation detail. It directly affects user trust: verdicts backed by primary and institutional sources are inherently more credible than those relying on secondary reporting.

---

## 7. UI Design Spec

### Side Panel Layout

The Veridict side panel is a Chrome side panel (using the `chrome.sidePanel` API) that opens alongside the article page. It does not overlay or obstruct the article content.

#### Fixed Header

- Veridict logo (wordmark, left-aligned)
- Global on/off toggle (right-aligned)
- Subtle bottom border separating header from content area

#### Content Info Card

Displayed immediately after extraction, before any claims are shown:

- Article title (truncated to 2 lines)
- Site/domain name
- Publication date (if available)
- "Analyzing..." loading indicator while claims are being processed

#### Verdict Summary Bar

Displayed after the first claim is verified:

- Total claims found (e.g., "12 claims")
- Verdict distribution chips (color-coded count per verdict type)
- Updates in real time as claims stream in

#### Article Summary Card

Displayed after all claims are verified (when `analysis.completed` is received):

- Collapsible card positioned between the verdict summary bar and the claim list
- Contains a 3–4 sentence LLM-generated overview of the article's main claims and what Veridict found
- Default state: collapsed (showing only the first sentence with a "Show more ▼" toggle)
- Not shown during analysis; appears only after completion
- If analysis fails before completion, no summary card is shown

#### Claim List

- Scrollable list below the article summary card (or verdict summary bar if summary is absent)
- Each claim card contains:
  - Claim text (truncated to 3 lines, expandable)
  - Verdict badge (color-coded, from taxonomy)
  - Evidence strength label
  - Chevron icon indicating the card is clickable
- Claims appear progressively as SSE events arrive
- Skeleton placeholder cards shown for claims still being verified
- Filter strip (above the list): pill buttons for each verdict type; "All" selected by default

#### Claim Detail Drawer

Slide-in panel (from the right edge of the side panel) triggered by clicking a claim card:

- Back button (closes drawer, returns to claim list)
- Claim text (full, not truncated)
- Verdict badge (large, with label text)
- Plain-language explanation (2–4 sentences, written by the LLM)
- "Evidence" section header
- Evidence source cards (top 3–5 per claim, ranked by relevance and source priority):
  - Domain/site name (favicon if available)
  - URL (truncated)
  - Snippet (relevant excerpt from the source, 1–3 sentences)
  - Strength badge (Strong / Mixed / Limited / Insufficient)
- When credible sources disagree, evidence cards from both sides of the disagreement are shown rather than only those supporting the assigned verdict. This prevents cherry-picking and maintains user trust.
- If no sources found: empty state with explanation text

#### Loading States

- Skeleton UI: animated gray placeholder blocks for claim cards not yet received
- "Extracting claims..." state shown while waiting for `claims_extracted` event
- "Verifying..." state shown on individual skeleton cards while those claims are in-flight

#### Error States

- Retrieval failure: inline message on the affected claim card, "Insufficient evidence found — retry?"
- Backend unreachable: full-panel error state with retry button
- No article detected: informational state ("Veridict works on text articles. This page doesn't appear to contain one.")
- Extension disabled: prompt to enable via the popup toggle

---

## 8. UX Principles

### Progressive Disclosure

Claims appear in the side panel as they are individually verified, not in a single batch at the end. This creates a sense of live activity, reduces perceived wait time, and allows users to start engaging with results immediately. The most recently verified claim scrolls into view automatically unless the user has manually scrolled the list.

### No Numeric Confidence Scores in UI

Numeric scores (percentages, decimals, star ratings) are not exposed anywhere in the user interface. Evidence strength labels (Strong, Mixed, Limited, Insufficient) communicate uncertainty at the appropriate level of precision. This prevents users from over-anchoring on spurious precision and reduces misinterpretation.

### Default OFF

Veridict is OFF by default after installation. The user must make a deliberate choice to enable analysis. This:

- Respects user autonomy and avoids unsolicited data collection
- Ensures the extension does not slow down browsing for users who are not actively using it
- Creates a meaningful opt-in moment that sets user expectations

### Non-Intrusive Passive Signaling

The side panel does **not** open automatically when analysis begins. Veridict analyzes in the background while enabled, and communicates state passively through the extension toolbar badge icon. The user opens the side panel only when they choose to.

**Badge states:**

| Badge | Meaning |
|---|---|
| Gray dot | Veridict is enabled but no article detected on this page |
| Pulsing blue | Analysis in progress (extracting / verifying) |
| Green checkmark | Analysis complete — no concerning claims found |
| Amber warning | Analysis complete — one or more claims are Questionable, Likely False, or Outdated |
| Red exclamation | Analysis complete — one or more claims are Likely False |

This keeps the product helpful without being intrusive. The badge provides a glanceable passive signal; the side panel provides depth when the user wants it.

**Mid-analysis side panel state:** If the user opens the side panel while analysis is in progress, they should see: the content info card immediately (article title, site, date), skeleton placeholder cards for claims not yet extracted, and a mix of verified claim cards and "Verifying..." placeholder cards for claims that have been extracted but not yet verified. The panel is always useful regardless of when the user opens it.

### Graceful Degradation Over Hard Failure

Every failure mode has a defined fallback (see Section 11). Veridict should never show a blank panel, a cryptic error, or disappear silently. Users should always see either a result or a clear explanation of why a result is unavailable, with a path to retry.

### Transparency

Veridict shows its work. Every verdict is accompanied by:

- The specific sources used to reach the verdict
- A plain-language explanation of the reasoning
- The evidence strength label indicating how much evidence was found

Users are never asked to trust a verdict without being given the evidence behind it.

---

## 9. Claim Types

The claim extraction stage classifies each extracted claim into one of the following types. Claim type informs how verification is approached and how results are presented.

**Scope:** Veridict evaluates individual fact-checkable claims within an article, regardless of whether the page is labeled news, analysis, or opinion. An opinion piece that contains factual background claims, cherry-picked statistics, or attributed quotes will have those specific claims extracted and verified. Subjective conclusions and value judgments within the same article will be classified as "Not Fact-Checkable." The article's editorial label does not gate whether claims are checked.

| Claim Type | Description | Examples |
|---|---|---|
| **Factual** | A direct assertion about a state of the world that can be verified against evidence | "The unemployment rate fell to 3.7% last month." |
| **Statistical** | A claim involving a specific number, percentage, rate, or quantitative comparison | "Carbon emissions increased by 12% since 2010." |
| **Causal** | A claim asserting that one thing caused or influences another | "The policy change led to a 20% drop in crime rates." |
| **Predictive** | A claim about what will happen in the future | "The new law will create 50,000 jobs." |
| **Attribution** | A claim that a specific statement, action, or belief is attributable to a specific person or entity | "The CEO said the company would never lay off workers." |

### Claim-Type-Specific Verification Rules

Claim type is a *classification taxonomy* — what kind of statement it is. The rules below define *verification policy* — how each type is handled during the verification pipeline.

| Claim Type | Verification Rule |
|---|---|
| **Factual** | Primary MVP target. Standard retrieval + evidence analysis pipeline. |
| **Statistical** | Primary MVP target. Query generation emphasizes data sources, official statistics, and reports. |
| **Causal** | Verify the asserted cause-effect relationship. Requires evidence showing correlation *and* a plausible mechanism or expert attribution. Higher bar for "Supported." |
| **Predictive** | Assigned "Not Fact-Checkable" unless the predicted event's date has already passed, in which case the prediction is verified against what actually occurred. |
| **Attribution** | Verified by checking whether the attributed person or entity actually made the statement or took the action. Primary sources (transcripts, official records) preferred. |

### Claim Ranking Criteria

When an article contains more claims than the per-article limit (default: 10), the extraction stage must rank claims and select the most valuable ones for verification. Trivial claims (e.g., "The company announced the policy on Tuesday") should be deprioritized.

**Ranking priority (highest to lowest):**

| Rank | Criteria | Rationale |
|---|---|---|
| 1 | Numerical or statistical claims | Most objectively verifiable; highest user value |
| 2 | Causal claims | Assertions of cause-effect are often misleading and high-impact |
| 3 | Controversial or surprising claims | Claims that contradict common understanding or are polarizing |
| 4 | High-impact public claims | Claims about public figures, policy, health, or safety that affect many people |
| 5 | Attribution claims | Quotes and attributed statements |
| 6 | Routine factual claims | Low-stakes assertions (dates, meeting locations, minor details) |

Claims classified as "Not Fact-Checkable" (opinions, predictions, value judgments) are excluded from the verification queue entirely — they appear in the UI with their verdict pre-assigned, but do not consume verification slots.

---

## 10. Temporal Scope for Claims

Each extracted claim is tagged with a temporal scope that affects how the verification pipeline constructs search queries and interprets evidence recency.

| Temporal Scope | Definition | Verification Behavior |
|---|---|---|
| **current** | The claim refers to a present or recent state of affairs | Prioritize sources from the last 12 months; flag sources older than 2 years |
| **historical** | The claim refers to a past event or historical fact | Accept older sources; verify date of claim's subject against source dates |
| **time_unspecified** | No time reference in the claim | Treat as current; use most recent available sources |
| **forecast** | The claim makes a prediction about the future | Assign "Not Fact-Checkable" unless the forecast date has passed |
| **recurring** | The claim describes a pattern or recurring phenomenon | Use longitudinal sources; flag if the pattern has changed recently |

---

## 11. Graceful Degradation Rules

Veridict is designed to fail gracefully. Every external dependency (web retrieval, LLM providers, backend services) has a defined degradation path.

### Retrieval Failure

**Trigger:** The web search step returns no results, times out, or returns an error.

**Behavior:** The claim is assigned the verdict **Questionable** (from the verdict taxonomy) with the evidence strength label **Insufficient evidence** and a verification status of `insufficient_evidence`. The detail drawer displays: "We were unable to find relevant sources for this claim. This may be because the claim is too specific, too recent, or uses unusual terminology." A retry button is shown.

> **Note:** "Insufficient evidence" is an evidence strength label (Section 6), not a verdict. The verdict taxonomy (Section 5) is the only source of verdict values. When retrieval fails, the claim still receives a real verdict — Questionable — paired with the evidence strength label that explains *why* the verdict is uncertain.

### LLM Failure

**Trigger:** The primary LLM provider returns an error, rate limit, or timeout.

**Behavior:**
1. Automatically retry with the fallback LLM provider (configured in backend settings).
2. If the fallback also fails, the claim is assigned a verification status of `verification_unavailable`. **No verdict is assigned** — the claim card displays a gray status badge (visually distinct from verdict badges) reading "Verification unavailable" with the explanation: "Claim verification failed due to a temporary service issue. You can retry or check back later."
3. A retry button is shown on the affected claim card. Once verification succeeds on retry, the status badge is replaced with an actual verdict badge.

> **Note:** "Verification unavailable" is a verification *status*, not a verdict. The verdict taxonomy (Section 5) is the only source of verdict values. A claim may exist in one of three states: `pending` (not yet verified), `verified` (verdict assigned), or `verification_unavailable` (verification attempted but failed). Only `verified` claims carry a verdict.

### Source Fetch Failure

**Trigger:** The full-page content of a search result URL cannot be fetched (4xx, 5xx, timeout, paywalled).

**Behavior:** Use the search snippet from the search API response in place of the full page content. The source card displays a note: "Full source content unavailable — snippet only." Verdict is still assigned based on available snippet evidence.

### All Providers Fail

**Trigger:** All LLM and retrieval providers are unavailable simultaneously.

**Behavior:**
1. If the backend has cached results for this article (or a substantially similar article), serve the cached results with a staleness indicator showing the cache timestamp.
2. If no cache is available, display the full-panel message: "Veridict is temporarily unavailable. Our verification service is experiencing issues. Please try again in a few minutes." A retry button resubmits the article for analysis.

### Backend Unreachable

**Trigger:** The Chrome extension cannot establish a connection to the backend.

**Behavior:** Side panel shows: "Unable to connect to Veridict servers. Check your internet connection or try again later." Retry button is shown.

---

## 12. Privacy Policy

Veridict is designed with a minimal data footprint. The following commitments define the privacy posture of the MVP.

### What We Do Not Store

- No personally identifiable information (PII) is stored on the backend at any point.
- Article text is processed transiently. It is loaded into memory for analysis and is not persisted to any database or storage system after analysis completes.
- No browsing history is sent to the backend. The extension only sends the content of the currently active article when the user has Veridict enabled.

### What We Process

- The text content of articles the user actively reads while Veridict is enabled (extracted by `@mozilla/readability`).
- Article metadata: title, domain, and publication date (if present in the article).

### Search Query Construction

- Web search queries are derived from individual extracted claims, not from the raw article text. This limits the information surface exposed to third-party search APIs.
- Search queries are short, factual phrases designed to find evidence for a specific claim. They do not contain article titles, author names, or user-identifying information.

### Data in Transit

- All communication between the Chrome extension and the Veridict backend uses HTTPS. All data is encrypted in transit.
- All communication between the Veridict backend and third-party LLM/search providers uses HTTPS.

### Third-Party Provider Data Handling

- Only the minimum necessary content is sent to third-party LLM providers. Claim extraction sends article text segments; verification sends individual claims and retrieved evidence snippets. Full article text is never sent in a single payload where a smaller segment suffices.
- Search queries sent to third-party search providers are derived from individual claims, not raw article text. This limits the information surface exposed to search APIs.
- Third-party provider data usage must be configured to disable training data retention where available (e.g., OpenAI API data usage policy opt-out, Anthropic API zero-retention). The exact legal and contractual terms depend on provider agreements, but the architectural default is to select providers and configurations that do not retain user data for model training.

### User Control

- The global toggle (default OFF) means no data is sent to the backend unless the user has actively enabled the extension.
- Disabling the toggle immediately halts all in-progress analysis and prevents any further data from being sent.

---

## 13. What is NOT in MVP

The following are explicitly out of scope for the MVP. These exclusions are deliberate and should not be treated as future roadmap commitments unless separately scoped.

| Exclusion | Reason |
|---|---|
| Video transcript fact-checking | Requires audio/video processing pipeline; out of scope |
| Audio fact-checking | Same as above |
| PDF fact-checking | PDF parsing is a separate complexity; different use case |
| Image OCR and fact-checking | Computer vision pipeline out of scope |
| Multi-language support | LLM prompts and evaluation are English-only for MVP |
| User accounts and authentication | No persistent user state in MVP |
| Browser history access | Not needed; privacy-preserving design intentional |
| Social sharing of verdicts | Post-MVP feature |
| Mobile app | Chrome extension only |
| Firefox support | Chrome extension APIs differ; Firefox port is post-MVP |
| Safari support | Same as Firefox |
| Microsoft Edge support | Although Chromium-based, cross-browser testing is post-MVP |
| Collaborative or crowdsourced fact-checking | Requires user accounts and social infrastructure |
| Custom claim sources or allowlists | Power-user feature; post-MVP |
| Offline mode | Requires caching of full retrieval pipeline; post-MVP |

---

## 14. Milestone Plan

### Phase 0 — Spike: Manual Smoke Test

**Goal:** Validate that the core pipeline concept works end-to-end before building infrastructure.

**Tasks:**
- Hardcode a single known article in a test script
- Run claim extraction manually using an LLM API call
- Manually verify 3–5 extracted claims against web search
- Document: what kinds of claims are extracted, how well retrieval works, what verdict quality looks like
- Identify major risks and unknowns before committing to architecture

**Exit criteria:** At least 5 claims extracted and manually verified with satisfactory quality. Team has consensus on the LLM and retrieval approach.

---

### Phase 1 — Article Extraction + Claim Extraction Pipeline

**Goal:** Build the ingestion and extraction layer of the backend.

**Tasks:**
- Set up Python backend (FastAPI) with SSE endpoint
- Integrate `@mozilla/readability` in the extension content script for article extraction and normalization (extraction happens in the browser, not the Python backend)
- Build LLM-powered claim extraction prompt with structured output (claim text, type, temporal scope)
- Build basic Chrome extension skeleton: content script, background SW, popup toggle
- Content script sends extracted article to backend; backend returns extracted claims
- Evaluation: run against 3–5 seed articles; review claim quality manually

**Exit criteria:** Backend reliably extracts 80%+ of checkable claims from seed articles with acceptable precision (few spurious extractions).

---

### Phase 2 — Retrieval + Verification Pipeline

**Goal:** Build the verification layer: retrieve evidence and assign verdicts.

**Tasks:**
- Integrate web search API (Brave Search, Serper, or equivalent)
- Build retrieval step: construct search queries from claims, fetch results, extract snippets
- Build verification prompt: LLM reasons over evidence and assigns verdict + evidence strength + explanation
- Implement fallback LLM provider
- Implement graceful degradation rules (Section 11)
- Evaluation: run against seed dataset with known verdicts; compute accuracy metrics

**Exit criteria:** Verdict accuracy meets target on seed dataset (see Section 15). Graceful degradation tested for each failure mode.

---

### Phase 3 — Side Panel UI + SSE Integration

**Goal:** Build the complete UI and connect it to the streaming backend.

**Tasks:**
- Implement Chrome side panel with the layout specified in Section 7
- Implement SSE client in background SW; relay events to side panel
- Implement claim card, verdict badges, verdict summary bar, filter strip
- Implement claim detail drawer with evidence source cards
- Implement skeleton loading states and error states
- End-to-end integration test: extension on a real article, claims streaming into UI

**Exit criteria:** Full user flow (Section 4) works end-to-end on at least 5 real-world articles without critical bugs.

---

### Phase 4 — Polish, Eval Harness, Graceful Degradation, Caching

**Goal:** Harden the system for real-world use.

**Tasks:**
- Build automated eval harness (see Section 15)
- Add response caching layer (by article URL + content hash) to reduce duplicate API calls
- Stress test graceful degradation scenarios (kill each provider; verify fallback behavior)
- UX polish: transitions, typography, spacing, color consistency
- Performance profiling: ensure side panel does not noticeably slow down the browser tab
- Manual QA pass across 20+ articles from diverse domains (news, science, politics, finance)
- Documentation: extension README, backend deployment guide

**Exit criteria:** Eval harness runs cleanly. All graceful degradation paths confirmed working. No critical bugs in QA pass.

---

## 15. Eval Strategy

Evaluation is a first-class concern, not an afterthought. The MVP eval strategy covers claim extraction quality, verdict accuracy, and retrieval quality.

### Initial Smoke-Test Dataset

The initial dataset is intentionally small — it exists to validate the pipeline works end-to-end, not to establish statistical confidence in accuracy.

- **Claims dataset:** 10–15 claims with known verdicts, manually labeled by the team. Covers all six verdict types; includes at least one claim of each type (Factual, Statistical, Causal, Attribution).
- **Articles dataset:** 3–5 full articles from diverse domains (political news, science reporting, financial news, health reporting). At least one article known to contain significant misinformation.

### Pre-Beta Eval Target

Before any external beta release, the eval dataset must be expanded to:

- **Claims:** 100+ claims across all verdict types and claim types, sourced from at least 5 distinct content domains
- **Articles:** 20+ articles from diverse publishers (mainstream news, science journals, opinion sites, financial reports, health/medical)
- **Adversarial cases:** At least 10 claims designed to trigger false positives (true claims that look suspicious) and 10 designed to trigger false negatives (false claims that look plausible)

This expanded dataset is the minimum threshold for confidence in accuracy claims.

### Metrics

| Component | Metric | Target |
|---|---|---|
| Claim extraction | Precision (fraction of extracted claims that are real, checkable claims) | > 85% |
| Claim extraction | Recall (fraction of real claims that are extracted) | > 75% |
| Verdict assignment | Accuracy against seed dataset with known verdicts | > 80% |
| Retrieval | MRR (Mean Reciprocal Rank of first relevant result) | > 0.6 |
| Retrieval | NDCG@5 (quality of top-5 results) | > 0.65 |

**Pre-beta metric expansion:** Before beta, the eval harness should add severity-weighted verdict error metrics — specifically, false positive rate for "Likely False" verdicts and false negative rate for clearly false claims. Plain accuracy can mask dangerous behavior: a system that is 80% accurate but wrong on its harshest verdicts is worse than one that is 75% accurate but conservative. Calibration metrics and a severity-weighted error score should be defined in the technical spec.

### False Positive Optimization

Veridict optimizes against false positives (wrongly flagging a true claim as false or questionable). A wrongly flagged true claim:

- Damages the credibility of the tool
- Misleads the user
- Causes more harm than a missed false claim (which the user simply reads without Veridict's help)

Therefore:

- When uncertain between **Questionable** and **Likely False**, prefer **Questionable**. Wrongly labeling a claim as "Likely False" is the most damaging false positive.
- When uncertain between **Supported** and **Partially Supported**, prefer **Partially Supported** — unless the omitted nuance would not materially change the reader's understanding. If in doubt, "Partially Supported" is the more honest outcome and maintains credibility.

### Time-Boxed Spikes

Each phase (Section 14) is time-boxed to approximately one week. At the end of each spike:

- Run the eval harness
- Review metrics
- Decide: proceed as planned, adjust architecture, or pause and investigate

This prevents over-investment in a pipeline direction that does not perform before the full system is built.

---

## 16. Product Principles

These four principles govern every product and engineering decision in Veridict.

### Accuracy Over Speed

Veridict is not a real-time ticker. Users can tolerate 10–30 seconds for a thorough verification. What they cannot tolerate is being misled by a fast but wrong verdict. Latency optimizations are always secondary to correctness. Never sacrifice verification quality for speed.

**Latency targets** (for a typical 5-claim article on a stable connection):

| Stage | Target |
|---|---|
| Article content received by backend | < 1 second |
| Claims extracted and streamed to UI | < 5 seconds |
| First verified claim returned | < 10 seconds |
| Full analysis complete (5 claims) | < 30 seconds |

These are targets, not hard guarantees. Complex articles with many claims or slow search providers may exceed these. The progressive SSE model ensures users see incremental results even if total completion takes longer.

### Transparency Over Black-Box

Every verdict must be explainable. Users must be able to see the sources, read the snippets, and understand why Veridict reached the conclusion it did. A verdict with no visible evidence is worse than no verdict at all. The system must expose its reasoning at every step.

### Graceful Degradation Over Hard Failure

The internet is unreliable. LLM APIs have rate limits. Search APIs go down. Veridict must be resilient to partial failures. Users should always see a useful state — either a result or a clear, honest explanation of why a result is unavailable — with a path to retry. Silent failures and blank panels are unacceptable.

### Evidence Over Opinion

Veridict does not generate verdicts based on model opinion or prior training knowledge alone. All verdicts must be grounded in retrieved external evidence. If evidence cannot be found, the system must prefer uncertainty (Questionable + Insufficient evidence) over speculation. The LLM is a reasoning engine that evaluates retrieved evidence — it is not an oracle that "knows" whether claims are true. This principle prevents the system from hallucinating verdicts and maintains the credibility of every result.
