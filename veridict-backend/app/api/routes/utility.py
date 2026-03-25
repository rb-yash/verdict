from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel

from app.config import settings
from app.schemas.claims import Claim, ClaimVerificationResult
from app.schemas.content import NormalizedContent

router = APIRouter()


def _require_api_key(x_api_key: str = Header(None)) -> str:
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
    return x_api_key


def _resolve_openai_key(x_openai_key: str = Header(None)) -> str:
    key = x_openai_key or settings.openai_api_key
    if not key:
        raise HTTPException(status_code=400, detail="No OpenAI API key provided. Set it in the extension settings.")
    return key


class ExtractClaimsRequest(BaseModel):
    content: NormalizedContent


class ExtractClaimsResponse(BaseModel):
    claims: list[Claim]


class VerifyClaimRequest(BaseModel):
    claim: Claim


@router.post("/api/v1/claims/extract", response_model=ExtractClaimsResponse)
async def extract_claims_endpoint(
    request: ExtractClaimsRequest,
    api_key: str = Depends(_require_api_key),
    openai_key: str = Depends(_resolve_openai_key),
):
    from app.pipeline.extract_claims import extract_claims
    from app.pipeline.dedup_claims import deduplicate_claims
    from app.llm.openai_provider import OpenAIProvider
    from app.llm.router import LLMRouter
    from openai import AsyncOpenAI

    llm_router = LLMRouter(primary=OpenAIProvider(api_key=openai_key))
    openai_client = AsyncOpenAI(api_key=openai_key)

    claims = await extract_claims(request.content, llm_router)
    claims = await deduplicate_claims(claims, openai_client)
    return ExtractClaimsResponse(claims=claims)


@router.post("/api/v1/claims/verify", response_model=ClaimVerificationResult)
async def verify_claim_endpoint(
    request: VerifyClaimRequest,
    api_key: str = Depends(_require_api_key),
    openai_key: str = Depends(_resolve_openai_key),
):
    from app.pipeline.verify import verify_claim
    from app.llm.openai_provider import OpenAIProvider
    from app.llm.router import LLMRouter

    llm_router = LLMRouter(primary=OpenAIProvider(api_key=openai_key))
    result = await verify_claim(request.claim, evidence=[], llm_router=llm_router)
    return result


class SummarizeRequest(BaseModel):
    results: list[ClaimVerificationResult]


@router.post("/api/v1/summarize")
async def summarize_endpoint(
    request: SummarizeRequest,
    api_key: str = Depends(_require_api_key),
    openai_key: str = Depends(_resolve_openai_key),
):
    from app.pipeline.aggregate import aggregate_summary
    from app.llm.openai_provider import OpenAIProvider
    from app.llm.router import LLMRouter

    llm_router = LLMRouter(primary=OpenAIProvider(api_key=openai_key))
    summary = await aggregate_summary(request.results, llm_router)
    return summary
