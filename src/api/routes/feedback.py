"""
POST /api/v1/feedback — Recommendation feedback endpoint.

Captures whether the sales person accepted, rejected, or rated
a recommended title. Feeds back into buyer profiles.
"""

import structlog
from fastapi import APIRouter

from src.api.schemas.recommend import FeedbackRequest, FeedbackResponse

logger = structlog.get_logger()
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest):
    """Submit feedback on a recommended title.

    Feedback types:
    - 'accepted': Sales person is pitching this title to the buyer
    - 'rejected': Sales person decided not to use this recommendation
    - 'thumbs_up': Title was well-received by the buyer
    - 'thumbs_down': Title was poorly received by the buyer

    This data feeds back into buyer profiles (Phase 4+).
    """
    logger.info(
        "Feedback received",
        request_id=str(request.request_id),
        title_id=request.title_id,
        feedback_type=request.feedback_type,
    )

    # TODO Phase 5: Persist feedback and trigger profile update

    return FeedbackResponse(feedback_id=0, status="accepted")
