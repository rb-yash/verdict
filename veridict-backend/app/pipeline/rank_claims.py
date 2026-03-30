import json
from pydantic import BaseModel, RootModel
from app.schemas.claims import Claim
from app.llm.router import LLMRouter, TaskType

CLAIM_TYPE_WEIGHTS: dict[str, float] = {
    "statistical": 1.0,
    "attribution": 0.9,
    "causal": 0.85,
    "factual": 0.8,
    "predictive": 0.5,
}

CHECKWORTHINESS_PROMPT = """Classify each claim as checkworthy or not.

A claim IS checkworthy if it:
- Makes a specific, falsifiable factual assertion
- Contains a number, date, or measurable quantity
- Attributes a statement to a specific person/organization
- Describes a verifiable cause-and-effect relationship

A claim is NOT checkworthy if it:
- Is a subjective opinion
- Is vague or unfalsifiable
- Is trivially true or common knowledge
- Is a future prediction (unless forecast date has passed)

CLAIMS:
{claims_json}

Respond as JSON array: [{{"claim_id": "...", "checkworthy": true/false, "reason": "..."}}]"""


class CheckworthinessResult(BaseModel):
    claim_id: str
    checkworthy: bool
    reason: str = ""


class ResultList(RootModel[list[CheckworthinessResult]]):
    pass


async def rank_claims(
    claims: list[Claim],
    llm_router: LLMRouter,
    max_claims: int = 10,
) -> list[Claim]:
    if not claims:
        return []

    # Checkworthiness classification (single batched call)
    claims_json = json.dumps([{"claim_id": c.id, "text": c.text} for c in claims])

    try:
        result = await llm_router.complete_json(
            TaskType.EXTRACTION,
            CHECKWORTHINESS_PROMPT.format(claims_json=claims_json),
            response_type=ResultList,
        )
        worthy_ids = {r.claim_id for r in result.root if r.checkworthy}
        filtered = [c for c in claims if c.id in worthy_ids]
    except Exception:
        filtered = claims  # On LLM failure, keep all claims

    # Score and sort
    max_offset = max((c.char_offset for c in filtered), default=1)
    max_offset = max(max_offset, 1)

    def score(claim: Claim) -> float:
        type_weight = CLAIM_TYPE_WEIGHTS.get(claim.type, 0.8)
        position_weight = 1.0 - (claim.char_offset / max_offset) * 0.3
        return type_weight * position_weight

    ranked = sorted(filtered, key=score, reverse=True)
    return ranked[:max_claims]
