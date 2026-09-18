from pydantic import BaseModel
from uuid import UUID
from datetime import datetime


class SessionResponse(BaseModel):
    id:         UUID
    title:      str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SessionCreateResponse(BaseModel):
    id:    UUID
    title: str

    class Config:
        from_attributes = True