from typing import Optional
from zoneinfo import available_timezones
from pydantic import BaseModel, Field, field_validator


class NewMessageModel(BaseModel):
    """Body of POST /api/public/{slug}/conversations/{id}/messages
    and of POST /api/business/conversations/{id}/messages (the owner's answer)"""
    content: str = Field(min_length=1, max_length=4000)
    # The customer's own time zone, from their browser (e.g. "Europe/London"). Unknown values are ignored.
    timezone: Optional[str] = Field(default=None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value):
        return value if value in available_timezones() else None
