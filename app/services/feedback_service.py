"""Feedback service (thin wrapper kept for symmetry and future expansion)."""
from __future__ import annotations

from sqlmodel import Session

from app.models import Feedback


def record_feedback(session: Session, match_id: int, action: str) -> Feedback:
    fb = Feedback(match_id=match_id, action=action)
    session.add(fb)
    session.commit()
    session.refresh(fb)
    return fb
