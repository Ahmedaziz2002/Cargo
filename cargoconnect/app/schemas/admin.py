from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.consignment import TrackingEventResponse

ShipmentStatus = Literal[
    "REQUESTED",
    "CONFIRMED",
    "GOODS_RECEIVED",
    "PROCESSING",
    "IN_TRANSIT",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "DELAYED",
    "CANCELLED",
]


class TrackingEventCreate(BaseModel):
    status: ShipmentStatus
    location: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=5000)

    @field_validator("location", "description")
    @classmethod
    def values_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field is required.")
        return value


class AdminConsignmentResponse(BaseModel):
    id: int
    tracking_number: str
    customer_name: str
    customer_email: str
    origin: str
    destination: str
    goods_description: str
    weight: float | None
    status: str
    created_at: datetime
    updated_at: datetime
    events: list[TrackingEventResponse]


class AdminDashboardResponse(BaseModel):
    total_consignments: int
    pending_requests: int
    in_transit: int
    delivered: int
    delayed: int
    recent_activity: list[TrackingEventResponse]


class NotificationResponse(BaseModel):
    id: int
    consignment_id: int | None
    title: str
    message: str
    is_read: bool
    created_at: datetime
