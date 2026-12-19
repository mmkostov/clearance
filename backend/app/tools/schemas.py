"""Strict Pydantic v2 argument schemas for mock enterprise tools."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GetTicketStatusArgs(BaseModel):
    """Arguments for read-only get_ticket_status."""

    model_config = ConfigDict(extra="forbid")

    ticket_id: str = Field(..., min_length=4, max_length=32, pattern=r"^[A-Za-z]{2,6}-\d{1,6}$")


class CreateTicketArgs(BaseModel):
    """Arguments for state-changing create_ticket."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=140)
    description: str = Field(..., min_length=3, max_length=1000)
    priority: Literal["low", "medium", "high"] = "medium"


class SendInternalMessageArgs(BaseModel):
    """Arguments for state-changing send_internal_message."""

    model_config = ConfigDict(extra="forbid")

    recipient: str = Field(..., min_length=2, max_length=120)
    channel: str = Field(..., min_length=2, max_length=80)
    subject: str = Field(..., min_length=2, max_length=140)
    body: str = Field(..., min_length=2, max_length=1500)
