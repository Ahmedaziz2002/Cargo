from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank.")
        return value


class SupportQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    consignment_id: int | None = Field(default=None, gt=0)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question cannot be blank.")
        return value


class SupportAnswer(BaseModel):
    answer: str
    forwarded_to_staff: bool
    consignment_id: int | None = None
    intent: Literal["conversation", "shipment_info", "needs_staff", "clarify"]


class SupportChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_role: Literal["customer", "assistant"]
    message: str
    created_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    consignment_id: int
    sender_id: int
    recipient_id: int
    message: str
    created_at: datetime
    is_read: bool


class AdminMessageResponse(BaseModel):
    id: int
    consignment_id: int
    tracking_number: str
    customer_name: str
    customer_email: str
    sender_id: int
    sender_name: str
    sender_role: str
    message: str
    created_at: datetime
    is_read: bool
