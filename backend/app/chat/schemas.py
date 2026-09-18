from pydantic import BaseModel
from uuid import UUID
from datetime import datetime


class MessageCreateRequest(BaseModel):
    content: str


class MessageResponse(BaseModel):
    id:         UUID
    role:       str
    content:    str
    pdf_link:   str | None = None
    created_at: datetime

    class Config:
        from_attributes = True