from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConsignmentCreate(BaseModel):
    origin: str = Field(min_length=2, max_length=255)
    destination: str = Field(min_length=2, max_length=255)
    goods_description: str = Field(min_length=3, max_length=5000)
    weight: Optional[float] = Field(default=None, ge=0.01, le=100000)

    @field_validator("origin", "destination", "goods_description")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field is required.")
        return value


class TrackingEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    location: str
    description: str
    created_at: datetime


class ConsignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tracking_number: str
    origin: str
    destination: str
    goods_description: str
    weight: Optional[float]
    status: str
    created_at: datetime
    updated_at: datetime
    events: list[TrackingEventResponse] = []


class PublicTrackingResponse(BaseModel):
    tracking_number: str
    origin: str
    destination: str
    status: str
    updated_at: datetime
    events: list[TrackingEventResponse]
