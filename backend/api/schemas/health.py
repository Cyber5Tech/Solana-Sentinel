from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health information exposed by the versioned API."""

    service: str = Field(examples=["solana-sentinel-api"])
    version: str = Field(examples=["0.1.0"])
    status: Literal["ok"] = Field(examples=["ok"])
    timestamp: datetime = Field(
        description="Current server time in UTC.",
        examples=["2026-12-08T12:00:00Z"],
    )
