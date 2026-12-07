from pydantic import BaseModel, Field


class NewMessageModel(BaseModel):
    """Body of POST /api/public/{slug}/conversations/{id}/messages
    and of POST /api/business/conversations/{id}/messages (the owner's answer)"""
    content: str = Field(min_length=1, max_length=4000)
