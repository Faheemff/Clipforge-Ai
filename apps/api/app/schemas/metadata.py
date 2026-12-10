"""Copy-ready short video metadata contract."""

from typing import Annotated

from pydantic import BaseModel, Field


class ClipMetadata(BaseModel):
    title_options: Annotated[list[str], Field(min_length=3, max_length=3)]
    description: Annotated[str, Field(min_length=20, max_length=5000)]
    hashtags: Annotated[list[str], Field(min_length=15, max_length=20)]
    pinned_comment: Annotated[str, Field(min_length=10, max_length=1000)]
    thumbnail_text: Annotated[str, Field(min_length=1, max_length=60)]
