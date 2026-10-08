"""Feedback endpoint: records user actions on match results."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.database import get_session
from app.models import Feedback, MatchResult
from app.schemas import FeedbackCreate, FeedbackRead
from app.security import require_api_key

router = APIRouter(prefix="/feedback", tags=["feedback"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=FeedbackRead, status_code=status.HTTP_201_CREATED)
async def post_feedback(body: FeedbackCreate, session: Session = Depends(get_session)) -> FeedbackRead:
    """Record a user action (click, save, accept, reject) on a match result."""
    match = session.get(MatchResult, body.match_id)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Match result {body.match_id} not found.")

    fb = Feedback(match_id=body.match_id, action=body.action)
    session.add(fb)
    session.commit()
    session.refresh(fb)
    return FeedbackRead.model_validate(fb)
