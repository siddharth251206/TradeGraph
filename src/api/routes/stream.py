"""
SSE Streaming endpoint for live pipeline visualization.
POST /api/v1/recommend/stream
"""
from __future__ import annotations
import asyncio
import json
import time
from typing import AsyncGenerator
import structlog
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from src.api.schemas.recommend import RecommendRequest
from src.db.session import get_db
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage4_demand_intelligence import ScoringConfig
logger = structlog.get_logger()
router = APIRouter()

def get_scoring_config() -> ScoringConfig:
    from src.api.routes.recommend import get_scoring_config as _gsc
    return _gsc()

def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"

async def _stream_pipeline(request: RecommendRequest, db: Session) -> AsyncGenerator[str, None]:
    from src.config.settings import settings
    from src.engine.buyer_intelligence import BuyerIntelligenceExtractor
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_event_loop()
    def event_callback(event: dict) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, event)
    yield _sse({"event": "stage_start", "stage": 0, "name": "Buyer Intelligence"})
    try:
        extractor = BuyerIntelligenceExtractor(
            provider=settings.llm_provider,
            api_key=settings.gemini_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model if settings.llm_provider == "ollama" else settings.buyer_intelligence_model,
            timeout=settings.buyer_intelligence_timeout_seconds,
        )
        extraction_result = extractor.extract(
            transcript=request.brief_text,
            buyer_account_id=request.buyer_account_id,
            escalation_enabled=settings.llm_escalation_enabled,
            confidence_threshold=settings.llm_fallback_threshold,
        )
        brief = extraction_result.structured_brief or StructuredBrief()
        yield _sse({"event": "stage_complete", "stage": 0, "name": "Buyer Intelligence", "duration_ms": extraction_result.extraction_latency_ms, "result": {"mode": extraction_result.extraction_mode, "model": extraction_result.extraction_model, "escalation_reason": extraction_result.escalation_reason, "llm_attempted": extraction_result.llm_attempted, "confidence": round(extraction_result.overall_confidence, 2), "territory": brief.territory, "genres": brief.genres, "requested_talent": getattr(brief, "requested_talent", []) or []}})
    except Exception as exc:
        yield _sse({"event": "pipeline_error", "stage": 0, "error": str(exc)})
        return
    if request.territory:
        brief.territory = request.territory.upper()
    if request.max_titles:
        brief.max_titles = request.max_titles
    scoring_config = get_scoring_config()
    pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)
    done_event = asyncio.Event()
    async def run_pipeline_async():
        try:
            await loop.run_in_executor(None, lambda: pipeline.run(brief=brief, buyer_account_id=request.buyer_account_id, raw_text=request.brief_text, event_callback=event_callback))
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, {"event": "pipeline_error", "error": str(exc)})
        finally:
            loop.call_soon_threadsafe(done_event.set)
    asyncio.ensure_future(run_pipeline_async())
    while True:
        try:
            event = await asyncio.wait_for(queue.get(), timeout=0.1)
            yield _sse(event)
            if event.get("event") in ("pipeline_complete", "pipeline_error"):
                break
        except asyncio.TimeoutError:
            if done_event.is_set() and queue.empty():
                break
            yield ": keepalive\n\n"

@router.post("/recommend/stream")
async def recommend_stream(request: RecommendRequest, db: Session = Depends(get_db)):
    return StreamingResponse(_stream_pipeline(request, db), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})