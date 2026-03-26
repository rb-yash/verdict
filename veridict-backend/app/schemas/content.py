from enum import StrEnum
from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.segment import ContentSegment


class ExtractionMethod(StrEnum):
    READABILITY = "readability"
    ARTICLE_TAG = "article_tag"
    PARAGRAPH_AGGREGATION = "paragraph_aggregation"


class PageMetadata(CamelModel):
    url: str = Field(description="Canonical URL of the article")
    title: str = Field(min_length=1, description="Page/article title")
    site_name: str | None = None
    publish_date: str | None = Field(default=None, description="ISO 8601 date string")
    author: str | None = None
    language: str | None = Field(default=None, description="BCP 47 language tag, e.g. 'en'")
    content_type: str | None = Field(
        default=None,
        description="'article' | 'blog' | 'press_release' | 'unknown'",
    )


class NormalizedContent(CamelModel):
    id: str = Field(description="UUID, content fingerprint-derived")
    metadata: PageMetadata
    segments: list[ContentSegment] = Field(default_factory=list)
    raw_text: str = Field(min_length=1, description="Full concatenated article text")
    content_hash: str = Field(description="SHA-256 of raw_text")
    word_count: int = Field(ge=0)
    extraction_method: ExtractionMethod
    extracted_at: str = Field(description="ISO 8601 timestamp")
