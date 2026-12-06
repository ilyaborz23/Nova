from pydantic import BaseModel, Field


class NewMessageModel(BaseModel):
    """Body of POST /api/conversations/{id}/messages"""
    content: str = Field(min_length=1, max_length=10000)
