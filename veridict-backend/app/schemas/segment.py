from enum import StrEnum
from pydantic import Field

from app.schemas.base import CamelModel


class SegmentType(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    QUOTE = "quote"
    LIST_ITEM = "list_item"


class ContentSegment(CamelModel):
    id: str
    index: int = Field(ge=0)
    text: str = Field(min_length=1)
    type: SegmentType
    char_offset: int = Field(ge=0)
    char_length: int = Field(ge=1)
