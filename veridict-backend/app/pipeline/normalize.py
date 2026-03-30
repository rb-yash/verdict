import hashlib
import re
import uuid
from app.schemas.content import NormalizedContent, PageMetadata, ExtractionMethod
from app.schemas.segment import ContentSegment, SegmentType

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"forget\s+(all\s+)?(your\s+)?instructions",
    r"you\s+are\s+now\s+a",
    r"system\s*:\s*",
    r"assistant\s*:\s*",
    r"<\|im_start\|>",
    r"<\|endoftext\|>",
    r"\[INST\]",
]
_compiled = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def sanitize_article_text(text: str) -> str:
    for pattern in _compiled:
        text = pattern.sub("[REDACTED]", text)
    return text


def _build_segments(raw_text: str) -> list[ContentSegment]:
    """Split on double newlines, assign char_offset and char_length."""
    segments = []
    offset = 0
    chunks = raw_text.split("\n\n")
    for i, chunk in enumerate(chunks):
        stripped = chunk.strip()
        if not stripped:
            offset += len(chunk) + 2  # account for \n\n
            continue
        found = raw_text.find(stripped, offset)
        seg = ContentSegment(
            id=str(uuid.uuid4()),
            index=len(segments),
            text=stripped,
            type=SegmentType.PARAGRAPH,
            char_offset=found if found >= 0 else offset,
            char_length=len(stripped),
        )
        offset = seg.char_offset + seg.char_length
        segments.append(seg)
    return segments


def normalize(
    raw_text: str,
    metadata: PageMetadata,
    extraction_method: ExtractionMethod,
) -> NormalizedContent:
    if len(raw_text) > 50_000:
        raw_text = raw_text[:50_000]
    sanitized = sanitize_article_text(raw_text)
    content_hash = hashlib.sha256(sanitized.encode()).hexdigest()
    segments = _build_segments(sanitized)
    word_count = len(sanitized.split())
    import datetime
    return NormalizedContent(
        id=str(uuid.uuid4()),
        metadata=metadata,
        segments=segments,
        raw_text=sanitized,
        content_hash=content_hash,
        word_count=word_count,
        extraction_method=extraction_method,
        extracted_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    )
