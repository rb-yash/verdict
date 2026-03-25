"""
Phase 1 Testing Gate — Schema correctness tests.

Covers every item in the BUILD_PLAN Phase 1 Testing Gate:
- Enum serialization
- Round-trip JSON
- Field validation (required fields, constraints)
- Cross-field model_validator rules
"""

import pytest
from pydantic import ValidationError

from app.schemas import (
    # segment
    SegmentType,
    ContentSegment,
    # content
    ExtractionMethod,
    PageMetadata,
    NormalizedContent,
    # evidence
    EvidenceStrength,
    EvidenceStance,
    SourceEvidence,
    # claims
    ClaimType,
    ClaimTemporalScope,
    VerdictLabel,
    VerificationStatus,
    Claim,
    ClaimVerificationResult,
    # api
    AnalysisStatus,
    AnalysisOptions,
    AnalysisRequest,
    AnalysisSummary,
    PageAnalysisResponse,
    # events
    AnalysisStartedPayload,
    ClaimsExtractedPayload,
    ClaimVerificationStartedPayload,
    ClaimVerifiedPayload,
    AnalysisCompletedPayload,
    AnalysisFailedPayload,
)


# ======================== Fixtures ========================

def _segment() -> ContentSegment:
    return ContentSegment(
        id="seg-1",
        index=0,
        text="The economy grew 3% last year.",
        type=SegmentType.PARAGRAPH,
        char_offset=0,
        char_length=31,
    )


def _metadata() -> PageMetadata:
    return PageMetadata(
        url="https://example.com/article",
        title="Test Article",
        language="en",
    )


def _normalized_content() -> NormalizedContent:
    return NormalizedContent(
        id="content-1",
        metadata=_metadata(),
        segments=[_segment()],
        raw_text="The economy grew 3% last year.",
        content_hash="abc123",
        word_count=6,
        extraction_method=ExtractionMethod.READABILITY,
        extracted_at="2026-03-18T12:00:00Z",
    )


def _source_evidence() -> SourceEvidence:
    return SourceEvidence(
        id="ev-1",
        url="https://reuters.com/article",
        title="Economy grows 3%",
        snippet="The economy expanded by 3% according to official data.",
        relevance_score=0.92,
        trust_score=0.85,
        strength=EvidenceStrength.STRONG,
        stance=EvidenceStance.SUPPORTS,
        accessed_at="2026-03-18T12:00:00Z",
    )


def _claim() -> Claim:
    return Claim(
        id="claim-1",
        text="The economy grew 3% last year.",
        original_text="The economy grew 3% last year.",
        segment_id="seg-1",
        char_offset=0,
        char_length=31,
        type=ClaimType.STATISTICAL,
        temporal_scope=ClaimTemporalScope.HISTORICAL,
        check_worthy=True,
        rank=0,
        context="Context sentence before. The economy grew 3% last year. Context sentence after.",
    )


def _verification_result(
    status: VerificationStatus = VerificationStatus.VERIFIED,
    verdict: VerdictLabel | None = VerdictLabel.SUPPORTED,
) -> ClaimVerificationResult:
    return ClaimVerificationResult(
        claim_id="claim-1",
        verification_status=status,
        verdict=verdict,
        evidence_strength=EvidenceStrength.STRONG,
        internal_confidence=0.92,
        explanation="The claim is well-supported by Reuters.",
        evidence=[_source_evidence()],
        verified_at="2026-03-18T12:01:00Z",
    )


# ======================== Enum serialization ========================

class TestEnumSerialization:
    def test_all_verdict_labels_serialize_correctly(self):
        expected = {
            VerdictLabel.SUPPORTED: "supported",
            VerdictLabel.PARTIALLY_SUPPORTED: "partially_supported",
            VerdictLabel.QUESTIONABLE: "questionable",
            VerdictLabel.LIKELY_FALSE: "likely_false",
            VerdictLabel.NOT_FACT_CHECKABLE: "not_fact_checkable",
            VerdictLabel.OUTDATED: "outdated",
        }
        for label, value in expected.items():
            assert label == value, f"{label} should serialize to '{value}'"

    def test_all_claim_types_serialize_correctly(self):
        expected = {
            ClaimType.FACTUAL: "factual",
            ClaimType.STATISTICAL: "statistical",
            ClaimType.CAUSAL: "causal",
            ClaimType.PREDICTIVE: "predictive",
            ClaimType.ATTRIBUTION: "attribution",
        }
        for ct, value in expected.items():
            assert ct == value

    def test_all_temporal_scopes_serialize_correctly(self):
        expected = {
            ClaimTemporalScope.CURRENT: "current",
            ClaimTemporalScope.HISTORICAL: "historical",
            ClaimTemporalScope.TIME_UNSPECIFIED: "time_unspecified",
            ClaimTemporalScope.FORECAST: "forecast",
            ClaimTemporalScope.RECURRING: "recurring",
        }
        for scope, value in expected.items():
            assert scope == value

    def test_all_evidence_strength_values_serialize_correctly(self):
        assert EvidenceStrength.STRONG == "strong"
        assert EvidenceStrength.MIXED == "mixed"
        assert EvidenceStrength.LIMITED == "limited"
        assert EvidenceStrength.INSUFFICIENT == "insufficient"

    def test_all_evidence_stance_values_serialize_correctly(self):
        assert EvidenceStance.SUPPORTS == "supports"
        assert EvidenceStance.CONTRADICTS == "contradicts"
        assert EvidenceStance.NEUTRAL == "neutral"
        assert EvidenceStance.MIXED == "mixed"

    def test_all_extraction_method_values_serialize_correctly(self):
        assert ExtractionMethod.READABILITY == "readability"
        assert ExtractionMethod.ARTICLE_TAG == "article_tag"
        assert ExtractionMethod.PARAGRAPH_AGGREGATION == "paragraph_aggregation"

    def test_all_segment_type_values_serialize_correctly(self):
        assert SegmentType.HEADING == "heading"
        assert SegmentType.PARAGRAPH == "paragraph"
        assert SegmentType.QUOTE == "quote"
        assert SegmentType.LIST_ITEM == "list_item"

    def test_all_verification_status_values_serialize_correctly(self):
        assert VerificationStatus.PENDING == "pending"
        assert VerificationStatus.VERIFIED == "verified"
        assert VerificationStatus.VERIFICATION_UNAVAILABLE == "verification_unavailable"

    def test_all_analysis_status_values_serialize_correctly(self):
        assert AnalysisStatus.IN_PROGRESS == "in_progress"
        assert AnalysisStatus.COMPLETED == "completed"
        assert AnalysisStatus.FAILED == "failed"

    def test_invalid_verdict_label_raises(self):
        with pytest.raises(ValidationError):
            ClaimVerificationResult(
                claim_id="c1",
                verification_status=VerificationStatus.VERIFIED,
                verdict="totally_made_up",  # type: ignore[arg-type]
                evidence_strength=EvidenceStrength.STRONG,
                internal_confidence=0.9,
                explanation="test",
                evidence=[],
                verified_at="2026-03-18T12:00:00Z",
            )


# ======================== Round-trip serialization ========================

class TestRoundTripSerialization:
    def test_claim_round_trips(self):
        original = _claim()
        json_str = original.model_dump_json()
        restored = Claim.model_validate_json(json_str)
        assert original == restored

    def test_claim_verification_result_round_trips(self):
        original = _verification_result()
        json_str = original.model_dump_json()
        restored = ClaimVerificationResult.model_validate_json(json_str)
        assert original == restored

    def test_normalized_content_round_trips(self):
        original = _normalized_content()
        json_str = original.model_dump_json()
        restored = NormalizedContent.model_validate_json(json_str)
        assert original == restored

    def test_source_evidence_round_trips(self):
        original = _source_evidence()
        json_str = original.model_dump_json()
        restored = SourceEvidence.model_validate_json(json_str)
        assert original == restored

    def test_page_analysis_response_round_trips(self):
        summary = AnalysisSummary(
            overview="The article makes several factual claims.",
            verdict_counts={
                VerdictLabel.SUPPORTED: 2,
                VerdictLabel.PARTIALLY_SUPPORTED: 1,
                VerdictLabel.QUESTIONABLE: 0,
                VerdictLabel.LIKELY_FALSE: 1,
                VerdictLabel.NOT_FACT_CHECKABLE: 0,
                VerdictLabel.OUTDATED: 0,
            },
            dominant_verdict=VerdictLabel.SUPPORTED,
        )
        original = PageAnalysisResponse(
            analysis_id="a1",
            content_id="c1",
            status=AnalysisStatus.COMPLETED,
            claims=[_claim()],
            verifications=[_verification_result()],
            summary=summary,
            completed_at="2026-03-18T12:05:00Z",
        )
        json_str = original.model_dump_json()
        restored = PageAnalysisResponse.model_validate_json(json_str)
        assert original == restored

    def test_analysis_summary_verdict_counts_preserves_all_labels(self):
        """All 6 VerdictLabel keys must survive round-trip."""
        all_verdicts = {label: i for i, label in enumerate(VerdictLabel)}
        summary = AnalysisSummary(
            overview="Test overview.",
            verdict_counts=all_verdicts,
            dominant_verdict=VerdictLabel.SUPPORTED,
        )
        restored = AnalysisSummary.model_validate_json(summary.model_dump_json())
        assert len(restored.verdict_counts) == 6
        for label in VerdictLabel:
            assert label in restored.verdict_counts


# ======================== Null / optional field handling ========================

class TestOptionalFields:
    def test_page_analysis_response_without_completed_at_omits_field(self):
        """completed_at=None should not appear as 'null' in API responses."""
        response = PageAnalysisResponse(
            analysis_id="a1",
            content_id="c1",
            status=AnalysisStatus.IN_PROGRESS,
        )
        data = response.model_dump(exclude_none=True)
        assert "completed_at" not in data
        assert "failed_at" not in data
        assert "error" not in data
        assert "summary" not in data

    def test_source_evidence_without_site_name_is_valid(self):
        ev = _source_evidence()
        assert ev.site_name is None

    def test_page_metadata_minimal(self):
        """Only url and title are required."""
        meta = PageMetadata(url="https://example.com", title="Test")
        assert meta.site_name is None
        assert meta.language is None


# ======================== Field validation ========================

class TestFieldValidation:
    def test_analysis_request_with_empty_url_raises(self):
        with pytest.raises(ValidationError):
            AnalysisRequest(url="", content=_normalized_content())

    def test_analysis_request_with_missing_content_raises(self):
        with pytest.raises(ValidationError):
            AnalysisRequest(url="https://example.com", content=None)  # type: ignore[arg-type]

    def test_normalized_content_with_empty_raw_text_raises(self):
        with pytest.raises(ValidationError):
            NormalizedContent(
                id="c1",
                metadata=_metadata(),
                raw_text="",  # min_length=1
                content_hash="abc",
                word_count=0,
                extraction_method=ExtractionMethod.READABILITY,
                extracted_at="2026-03-18T12:00:00Z",
            )

    def test_normalized_content_with_negative_word_count_raises(self):
        with pytest.raises(ValidationError):
            NormalizedContent(
                id="c1",
                metadata=_metadata(),
                raw_text="some text",
                content_hash="abc",
                word_count=-1,  # ge=0 required
                extraction_method=ExtractionMethod.READABILITY,
                extracted_at="2026-03-18T12:00:00Z",
            )

    def test_claim_with_empty_context_raises(self):
        with pytest.raises(ValidationError):
            Claim(
                id="c1",
                text="Some claim.",
                original_text="Some claim.",
                segment_id="s1",
                char_offset=0,
                char_length=11,
                type=ClaimType.FACTUAL,
                check_worthy=True,
                rank=0,
                context="",  # min_length=1
            )

    def test_claim_missing_text_raises(self):
        with pytest.raises(ValidationError):
            Claim(
                id="c1",
                text="",  # min_length=1
                original_text="original",
                segment_id="s1",
                char_offset=0,
                char_length=1,
                type=ClaimType.FACTUAL,
                check_worthy=True,
                rank=0,
                context="some context",
            )

    def test_source_evidence_relevance_score_out_of_range_raises(self):
        with pytest.raises(ValidationError):
            SourceEvidence(
                id="ev-1",
                url="https://example.com",
                title="Test",
                snippet="Some snippet.",
                relevance_score=1.5,  # > 1.0
                trust_score=0.5,
                strength=EvidenceStrength.STRONG,
                stance=EvidenceStance.SUPPORTS,
                accessed_at="2026-03-18T12:00:00Z",
            )

    def test_source_evidence_trust_score_negative_raises(self):
        with pytest.raises(ValidationError):
            SourceEvidence(
                id="ev-1",
                url="https://example.com",
                title="Test",
                snippet="Some snippet.",
                relevance_score=0.5,
                trust_score=-0.1,  # < 0.0
                strength=EvidenceStrength.STRONG,
                stance=EvidenceStance.SUPPORTS,
                accessed_at="2026-03-18T12:00:00Z",
            )

    def test_internal_confidence_out_of_range_raises(self):
        with pytest.raises(ValidationError):
            ClaimVerificationResult(
                claim_id="c1",
                verification_status=VerificationStatus.VERIFIED,
                verdict=VerdictLabel.SUPPORTED,
                evidence_strength=EvidenceStrength.STRONG,
                internal_confidence=1.1,  # > 1.0
                explanation="test",
                evidence=[],
                verified_at="2026-03-18T12:00:00Z",
            )

    def test_segment_char_length_zero_raises(self):
        with pytest.raises(ValidationError):
            ContentSegment(
                id="s1",
                index=0,
                text="x",
                type=SegmentType.PARAGRAPH,
                char_offset=0,
                char_length=0,  # ge=1 required
            )

    def test_analysis_options_defaults(self):
        opts = AnalysisOptions()
        assert opts.max_claims == 10
        assert opts.skip_cache is False

    def test_analysis_failed_payload_requires_nonempty_code(self):
        with pytest.raises(ValidationError):
            AnalysisFailedPayload(code="", message="Something failed", retryable=False)


# ======================== Cross-field validators ========================

class TestCrossFieldValidators:
    def test_verified_status_requires_verdict(self):
        """verification_status=verified must have a non-None verdict."""
        with pytest.raises(ValidationError, match="verdict must be set"):
            ClaimVerificationResult(
                claim_id="c1",
                verification_status=VerificationStatus.VERIFIED,
                verdict=None,  # invalid: verified but no verdict
                evidence_strength=EvidenceStrength.STRONG,
                internal_confidence=0.9,
                explanation="test",
                evidence=[],
                verified_at="2026-03-18T12:00:00Z",
            )

    def test_non_verified_status_must_have_null_verdict(self):
        """verification_status=pending must have verdict=None."""
        with pytest.raises(ValidationError, match="verdict must be None"):
            ClaimVerificationResult(
                claim_id="c1",
                verification_status=VerificationStatus.PENDING,
                verdict=VerdictLabel.SUPPORTED,  # invalid: not verified yet
                evidence_strength=EvidenceStrength.INSUFFICIENT,
                internal_confidence=0.0,
                explanation="pending",
                evidence=[],
                verified_at="2026-03-18T12:00:00Z",
            )

    def test_unavailable_status_with_null_verdict_is_valid(self):
        """verification_unavailable + verdict=None is the correct degraded state."""
        result = _verification_result(
            status=VerificationStatus.VERIFICATION_UNAVAILABLE,
            verdict=None,
        )
        assert result.verdict is None
        assert result.verification_status == VerificationStatus.VERIFICATION_UNAVAILABLE


# ======================== Event payload schemas ========================

class TestEventPayloads:
    def test_analysis_started_payload(self):
        p = AnalysisStartedPayload(
            analysis_id="a1",
            content_id="c1",
            estimated_claims=10,
        )
        assert p.analysis_id == "a1"

    def test_claims_extracted_payload(self):
        p = ClaimsExtractedPayload(claims=[_claim()], total_claims=1)
        assert len(p.claims) == 1

    def test_claim_verification_started_payload(self):
        p = ClaimVerificationStartedPayload(claim_id="claim-1")
        assert p.claim_id == "claim-1"

    def test_claim_verified_payload(self):
        p = ClaimVerifiedPayload(verification=_verification_result())
        assert p.verification.verdict == VerdictLabel.SUPPORTED

    def test_analysis_completed_payload(self):
        summary = AnalysisSummary(
            overview="Test.",
            verdict_counts={label: 0 for label in VerdictLabel},
            dominant_verdict=VerdictLabel.SUPPORTED,
        )
        p = AnalysisCompletedPayload(
            analysis_id="a1",
            summary=summary,
            total_claims=5,
            verdict_counts={label: 0 for label in VerdictLabel},
        )
        assert p.total_claims == 5

    def test_analysis_failed_payload_retryable(self):
        p = AnalysisFailedPayload(
            code="LLM_UNAVAILABLE",
            message="OpenAI is down.",
            retryable=True,
        )
        assert p.retryable is True
