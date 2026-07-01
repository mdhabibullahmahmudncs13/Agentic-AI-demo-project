"""
app/models.py — Pydantic models for the CampusFix complaint system.

Columns match the SQLite schema exactly:
  id, raw_text, category, urgency, action_taken, reasoning_log, status, created_at
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class Status(str, enum.Enum):
    """Lifecycle status of a complaint."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    NEEDS_CLARIFICATION = "needs_clarification"


class ComplaintCreate(BaseModel):
    """Request body for creating a new complaint."""

    text: str = Field(..., min_length=1, description="The raw complaint text.")


class Complaint(BaseModel):
    """Core complaint entity returned by the API."""

    id: str
    raw_text: str
    category: Optional[str] = None
    urgency: Optional[str] = None
    action_taken: Optional[str] = None
    reasoning_log: Optional[str] = None  # JSON-encoded reasoning trail
    status: str = Status.PENDING.value
    created_at: datetime
