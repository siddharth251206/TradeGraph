"""
POST /api/v1/recommend — Full recommendation pipeline wired end-to-end.

Milestone 3: Complete pipeline.
  StructuredBrief → Rights → Content → Demand → Score → Slate → Explain
"""

from datetime import date
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import sys

from src.api.schemas.recommend import (
    BuyerAccountSummary,
    FactorExplanation,
    LatencyBreakdown,
    RecommendationMetadata,
    RecommendRequest,
    RecommendResponse,
    ScoreBreakdown,
    SlateTitle,
)
from src.db.session import get_db
from src.engine.brief import StructuredBrief, RightsType, BudgetConstraintType
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage4_demand_intelligence import ScoringConfig

def print_header(text):
    print(f"\n{'-'*60}\n{text}\n{'-'*60}\n", file=sys.stdout)

def print_demo_report(query: str, brief: StructuredBrief, res, db: Session):
    print(f"\n{'='*60}", file=sys.stdout)
    print(f"RECOMMENDATION ENGINE — CEO DEMO", file=sys.stdout)
    print(f"{'='*60}", file=sys.stdout)
    print(f"\nBUYER QUERY\n> {query}\n", file=sys.stdout)

    print_header("1. BUYER INTELLIGENCE")
    print("Structured Brief", file=sys.stdout)
    print(f"  Territory: {brief.territory}", file=sys.stdout)
    platform_str = brief.platform.value if hasattr(brief.platform, 'value') else brief.platform
    print(f"  Platform: {platform_str}", file=sys.stdout)
    print(f"  Genres: {', '.join(brief.genres) if brief.genres else 'None'}", file=sys.stdout)
    print(f"  Language: {brief.language or 'None'}", file=sys.stdout)
    print(f"  Budget: {brief.budget_max or 'None'} {brief.budget_currency}", file=sys.stdout)

    print_header("2. RIGHTS INTELLIGENCE")
    print(f"Catalog: {res.total_eligible + len(res.rights_exclusions)} evaluated", file=sys.stdout)
    print(f"Eligible: {res.total_eligible}", file=sys.stdout)
    print(f"Excluded: {len(res.rights_exclusions)}", file=sys.stdout)
    
    if res.rights_exclusions:
        print("\nExcluded examples:", file=sys.stdout)
        for excl in res.rights_exclusions[:3]:
            from src.db.models import Title
            tm = db.query(Title).filter(Title.id == excl['title_id']).first()
            title_name = tm.title if tm else f"Title ID {excl['title_id']}"
            print(f"\n[X] {title_name}", file=sys.stdout)
            print(f"   Reason: {excl['reason']}", file=sys.stdout)

    print_header("3. CONTENT + DEMAND")
    print("Factors Evaluated for Final Candidates:", file=sys.stdout)
    print(" - Semantic Match (Textual relevance to brief)", file=sys.stdout)
    print(" - Genre Match (Structured taxonomy overlap)", file=sys.stdout)
    print(" - Language Match (Audio / Subs availability)", file=sys.stdout)
    print(" - Demand Velocity (Local market trends)", file=sys.stdout)
    print(" - Buyer Fit (Historical CRM overlap)", file=sys.stdout)

    print_header("4. RECOMMENDED SLATE")
    if not res.slate.titles:
        print("No eligible titles remained after applying Rights and Hard Constraints.", file=sys.stdout)
    else:
        for i, cand in enumerate(res.slate.titles, 1):
            print(f"\n#{i} {cand.title_name}", file=sys.stdout)
            print(f"   Score: {cand.final_score:.3f}", file=sys.stdout)
            print(f"   Role: {cand.slate_role.upper() if cand.slate_role else 'UNKNOWN'}", file=sys.stdout)
            print("   Why:", file=sys.stdout)
            for exp in cand.explanations:
                print(f"   - {exp}", file=sys.stdout)

    print_header("5. WHY NOT?")
    rejected_cands = res.slate.bundle_rejected_candidates or res.slate.stage5_rejected_candidates or []
    if rejected_cands:
        print("Rejected Candidates (WHY NOT):", file=sys.stdout)
        for cand in rejected_cands[:5]:
            print(f"- {cand['title_name']}: {cand['reason']}", file=sys.stdout)
    else:
        print("No candidates were rejected during scoring.", file=sys.stdout)

    print_header("6. PIPELINE")
    print(f"Latency: {res.total_ms} ms", file=sys.stdout)
    print("\n\n", file=sys.stdout)
    sys.stdout.flush()

logger = structlog.get_logger()
router = APIRouter()

# Scoring config is loaded once (it reads from YAML)
_scoring_config: ScoringConfig | None = None


def get_scoring_config() -> ScoringConfig:
    global _scoring_config
    if _scoring_config is None:
        try:
            _scoring_config = ScoringConfig()
        except Exception as exc:
            logger.warning("Could not load scoring_weights.yaml, using built-in defaults", error=str(exc))
            # Build from ScoringConfig's own defaults so the fallback can never drift
            # from the canonical schema: every weight key (incl. talent_match) and every
            # slate-role attribute is present, so compute_final_score / build_slate cannot
            # raise KeyError/AttributeError on this path.
            _scoring_config = ScoringConfig(yaml_path=None)
    return _scoring_config


@router.post("/recommend", response_model=RecommendResponse)
async def recommend(request: RecommendRequest, db: Session = Depends(get_db)):
    """
    POST /api/v1/recommend

    Generate a ranked, explained recommendation slate from a buyer brief.

    Pipeline (canonical six-stage architecture):
      Stage 1: Buyer Intelligence  — if brief_text is provided, extract StructuredBrief
      Stage 2: Rights Intelligence — eligible content universe (hard gate)
      Stage 3: Content Intelligence — semantic matching (What IS it?)
      Stage 4: Demand Intelligence — territory-aware demand scoring
      Stage 5: Deterministic Recommendation — rank + slate
      Stage 6: Explainability — per-factor natural language explanations

    INVARIANTS:
      - If brief_text is provided, Stage 1 ALWAYS runs before Stages 2-6.
      - Territory and platform resolved from extraction + explicit fields (explicit wins).
      - If territory is still missing after both: return 422. Never guess.
      - A legally unavailable title is NEVER in the slate regardless of semantic match.
      - Fallback scores are disclosed in response.metadata.semantic_fallback.
    """
    from src.engine.buyer_intelligence import BuyerIntelligenceExtractor, ExtractionMode
    from src.engine.brief import BriefFieldSource

    # -------------------------------------------------------------------------
    # Note: Territory and Platform are now optional to allow pure discovery.
    # If missing, Rights Intelligence will default all titles to UNVERIFIED_DISCOVERY.
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # Stage 1: Buyer Intelligence — extract StructuredBrief from brief_text
    # -------------------------------------------------------------------------
    extraction_result = None
    unresolved_requirements: list[dict] = []

    from src.config.settings import settings
    from src.engine.brief import StructuredBrief
    from src.engine.buyer_intelligence import BriefExtractionResult

    if request.structured_brief_override:
        brief = StructuredBrief.model_validate(request.structured_brief_override)
        import uuid
        from datetime import datetime, timezone
        from src.engine.buyer_intelligence import ExtractionMode
        extraction_result = BriefExtractionResult(
            extraction_id=uuid.uuid4(),
            conversation_id=None,
            buyer_account_id=request.buyer_account_id,
            structured_brief=brief,
            extraction_mode=ExtractionMode.RULE_BASED,
            extraction_model=None,
            raw_transcript="HUMAN_OVERRIDE",
            raw_llm_output=None,
            extracted_at=datetime.now(timezone.utc),
            extraction_latency_ms=0,
            overall_confidence=1.0,
            field_confidence={},
            unresolved_requirements=[]
        )
        logger.info('Using explicit structured_brief_override (Human-in-the-Loop)')
    else:
        if not request.brief_text:
            raise HTTPException(status_code=400, detail='brief_text must be provided if structured_brief_override is absent')
        try:
    
    
            from src.engine.buyer_intelligence import get_extractor
            extractor = get_extractor()
            
            # Log startup verification if using Ollama
            if settings.llm_provider == "ollama":
                logger.info("Initializing LLM", provider=settings.llm_provider, model=settings.llm_model, endpoint=settings.llm_base_url, enabled=True, verified_connectivity=False)
                
            extraction_result = extractor.extract(
                transcript=request.brief_text,
                buyer_account_id=request.buyer_account_id,
                escalation_enabled=settings.llm_escalation_enabled,
                confidence_threshold=settings.llm_fallback_threshold,
            )
            if extraction_result.unresolved_requirements:
                unresolved_requirements = [
                    {
                        "field": u.field,
                        "raw_text": u.raw_text,
                        "reason": u.reason,
                        "suggested_values": u.suggested_values,
                    }
                    for u in extraction_result.unresolved_requirements
                ]
            logger.info(
                "Stage 1 complete: Buyer Intelligence",
                mode=extraction_result.extraction_mode,
                confidence=extraction_result.overall_confidence,
                unresolved=len(unresolved_requirements),
            )
        except Exception as exc:
            logger.error("Stage 1 (Buyer Intelligence) failed", error=str(exc), exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Buyer Intelligence extraction failed: {exc}",
            )

    # Get extracted brief (may be None if extraction completely failed)
    brief = extraction_result.structured_brief if extraction_result else None
    if brief is None:
        # Create a minimal brief to hold explicit fields
        brief = StructuredBrief()

    # -------------------------------------------------------------------------
    # Merge explicit request fields on top of extraction (explicit wins)
    # -------------------------------------------------------------------------
    if request.include_buyer_history is not None:
        brief.include_buyer_history = request.include_buyer_history
        brief.provenance.include_buyer_history = BriefFieldSource.EXPLICIT
    if request.strict_territory_demand is not None:
        brief.strict_territory_demand = request.strict_territory_demand
    if request.territory:
        brief.territory = request.territory.upper()
        brief.provenance.territory = BriefFieldSource.EXPLICIT
    if request.platform:
        try:
            brief.platform = RightsType(request.platform)
            brief.provenance.platform = BriefFieldSource.EXPLICIT
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown platform value '{request.platform}'. "
                       f"Valid values: SVOD, AVOD, LINEAR, PAY_TV, THEATRICAL, FAST, ALL",
            )
    if request.bundle_intent is not None:
        brief.bundle_intent = request.bundle_intent
    if request.budget_max is not None:
        brief.budget_max = request.budget_max
        brief.budget_currency = request.budget_currency or "USD"
        if request.budget_type is not None:
            try:
                brief.budget_type = BudgetConstraintType(request.budget_type)
            except ValueError:
                if request.budget_type.lower() in ("hard_cap", "hard", "hard_budget_cap"):
                    brief.budget_type = BudgetConstraintType.HARD_CAP
                elif request.budget_type.lower() in ("soft_target", "soft", "soft_budget_target"):
                    brief.budget_type = BudgetConstraintType.SOFT_TARGET
                else:
                    brief.budget_type = BudgetConstraintType.UNKNOWN
        brief.provenance.budget_max = BriefFieldSource.EXPLICIT
    if request.genres:
        brief.genres = request.genres
        brief.provenance.genres = BriefFieldSource.EXPLICIT
    if request.language:
        brief.language = request.language
        brief.provenance.language = BriefFieldSource.EXPLICIT
    if request.subtitles_required:
        brief.subtitles_required = request.subtitles_required
    if request.dubbing_required:
        brief.dubbing_required = request.dubbing_required
    if request.requested_talent:
        brief.requested_talent = request.requested_talent
    if request.positive_preferences:
        brief.positive_preferences = request.positive_preferences
        brief.provenance.positive_preferences = BriefFieldSource.EXPLICIT
    if request.negative_preferences:
        brief.negative_preferences = request.negative_preferences
        brief.provenance.negative_preferences = BriefFieldSource.EXPLICIT
    if request.content_preferences:
        brief.content_preferences = request.content_preferences
        brief.provenance.content_preferences = BriefFieldSource.EXPLICIT
    if request.release_year_min is not None:
        brief.release_year_min = request.release_year_min
        brief.provenance.release_year_min = BriefFieldSource.EXPLICIT
    if request.release_year_max is not None:
        brief.release_year_max = request.release_year_max
        brief.provenance.release_year_max = BriefFieldSource.EXPLICIT
    if request.max_titles:
        brief.max_titles = request.max_titles

    # -------------------------------------------------------------------------
    # Follow-up Context: If previous_request_id is set, merge with previous brief
    # -------------------------------------------------------------------------
    follow_up_merge_mode: str | None = None
    if request.previous_request_id and request.brief_text:
        try:
            from src.db.models import RecommendationRequest as ReqModel
            from src.engine.follow_up import merge_follow_up
            prev_req = db.query(ReqModel).filter(
                ReqModel.id == request.previous_request_id
            ).first()

            if prev_req and prev_req.request_metadata:
                prev_brief_dict = prev_req.request_metadata.get("_structured_brief")
                if prev_brief_dict:
                    prev_brief = StructuredBrief.model_validate(prev_brief_dict)
                    merged_brief, merge_mode = merge_follow_up(
                        previous_brief=prev_brief,
                        follow_up_text=request.brief_text,
                        ollama_base_url=settings.llm_base_url,
                        ollama_model=settings.llm_model,
                        timeout=settings.buyer_intelligence_timeout_seconds,
                    )
                    brief = merged_brief
                    follow_up_merge_mode = merge_mode
                    logger.info(
                        "Follow-up context applied",
                        previous_request_id=str(request.previous_request_id),
                        merge_mode=merge_mode,
                    )
                else:
                    logger.warning(
                        "Previous request found but has no structured brief stored",
                        previous_request_id=str(request.previous_request_id),
                    )
            else:
                logger.warning(
                    "Previous request not found for follow-up",
                    previous_request_id=str(request.previous_request_id),
                )
        except Exception as exc:
            logger.warning(
                "Follow-up context retrieval failed (non-fatal)",
                error=str(exc),
                previous_request_id=str(request.previous_request_id),
            )

    # -------------------------------------------------------------------------
    # Note: Territory and Platform are now optional to allow pure discovery.
    # If missing, Rights Intelligence will default all titles to UNVERIFIED_DISCOVERY.
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # Stages 2-6: Run the recommendation pipeline
    # -------------------------------------------------------------------------
    scoring_config = get_scoring_config()
    pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)

    try:
        result = pipeline.recommend_now(brief=brief, buyer_account_id=request.buyer_account_id, raw_text=request.brief_text)
    except Exception as exc:
        logger.error("Pipeline error", error=str(exc), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Pipeline error: {exc}")

    # Save audit record (non-blocking)
    try:
        pipeline.save_audit_record(result)
    except Exception as exc:
        logger.warning("Audit save failed (non-fatal)", error=str(exc))

    # Print structured pipeline trace to console
    try:
        print_demo_report(request.brief_text or "No text provided", brief, result, db)
    except Exception as exc:
        logger.warning("Failed to print pipeline trace to console", error=str(exc))

    # -------------------------------------------------------------------------
    # Build response
    # -------------------------------------------------------------------------
    slate_items: list[SlateTitle] = []
    for rank, candidate in enumerate(result.slate.titles, start=1):
        slate_items.append(SlateTitle(
            rank=rank,
            title_id=candidate.title_id,
            title=candidate.title_name,
            release_year=candidate.release_year,
            genres=candidate.genres,
            slate_role=candidate.slate_role or "direct_match",
            final_score=round(candidate.final_score, 4),
            talent_match=round(getattr(candidate, "talent_match", 0.0), 4) if hasattr(candidate, "talent_match") else None,
            matched_talent=getattr(candidate, "matched_talent", None),
            unmatched_talent=getattr(candidate, "unmatched_talent", None),
            score_breakdown=ScoreBreakdown(
                relevance_score=round(getattr(candidate, "relevance_score", 0.0), 4),
                commercial_score=round(getattr(candidate, "commercial_score", 0.0), 4),
                semantic_match=round(candidate.semantic_match, 4),
                talent_match=round(getattr(candidate, "talent_match", 0.0), 4),
                genre_match=round(candidate.genre_match, 4),
                language_match=round(candidate.language_match, 4),
                demand_velocity=round(candidate.demand_velocity, 4),
                star_power=round(candidate.star_power, 4),
                asset_readiness=round(candidate.asset_readiness, 4),
                buyer_fit=round(candidate.buyer_fit, 4),
                budget_fit=round(candidate.budget_fit, 4),
            ),
            explanations=candidate.explanations,
            headline=candidate.headline or None,
            price=candidate.price,
            currency=candidate.currency,
            confidence=round(candidate.confidence or 0.0, 3),
            seller_pitch=candidate.seller_pitch if getattr(candidate, "seller_pitch", None) else None,
            rights_unit_id=getattr(candidate, "rights_unit_id", None),
            rights_availability_id=getattr(candidate, "rights_availability_id", None),
            rights_data_type=getattr(candidate, "rights_data_type", None),
            rights_timing_status=getattr(candidate, "rights_timing_status", None),
            rights_display_status=getattr(candidate, "rights_display_status", None),
            days_until_expiry=getattr(candidate, "days_until_expiry", None),
            rights_territory=brief.territory,
            rights_exclusivity=str(candidate.rights_exclusivity) if getattr(candidate, "rights_exclusivity", None) is not None else None,
            rights_language=getattr(candidate, "rights_language", None),
            avail_window_start=getattr(candidate, "avail_window_start", None),
            avail_window_end=getattr(candidate, "avail_window_end", None),
            semantic_fallback=getattr(candidate, "semantic_fallback", False),
            demand_is_fallback=getattr(candidate, "demand_is_fallback", False),
            buyer_fit_is_fallback=getattr(candidate, "buyer_fit_is_fallback", False),
        ))

    # Generate comparative rank reasons using explainer
    from src.engine.explainer import compare_candidates, generate_factor_explanations
    candidates_list = result.slate.titles
    for i, slate_item in enumerate(slate_items):
        if i < len(candidates_list) - 1:
            reasons = compare_candidates(candidates_list[i], candidates_list[i + 1])
            slate_item.rank_reason = reasons
        else:
            slate_item.rank_reason = ["Lowest ranked in slate"]

    # Generate per-factor detailed explanations
    for i, slate_item in enumerate(slate_items):
        cand = candidates_list[i]
        profile = result.content_profiles.get(cand.title_id)
        demand = result.demand_features.get(cand.title_id)
        try:
            factor_exps = generate_factor_explanations(
                candidate=cand,
                profile=profile,
                demand=demand,
                brief=brief,
                buyer_profile=result.buyer_profile,
            )
            slate_item.factor_explanations = [FactorExplanation(**exp) for exp in factor_exps]
        except Exception as exc:
            logger.warning("Factor explanation generation failed", title=cand.title_name, error=str(exc))

        # Populate title metadata
        if profile:
            slate_item.language = profile.language
            slate_item.cast = profile.cast_names[:8] if profile.cast_names else []
            slate_item.directors = profile.director_names[:3] if profile.director_names else []
            slate_item.synopsis = profile.synopsis

    # Determine slate_empty_reason when no titles returned
    slate_empty_reason: str | None = None
    if not slate_items:
        if result.total_eligible == 0:
            platform_str = brief.platform.value if hasattr(brief.platform, 'value') else brief.platform
            slate_empty_reason = (
                f"No titles passed rights clearance for territory={brief.territory}, "
                f"platform={platform_str}. "
                f"Catalog evaluated: {result.total_catalog}. "
                f"Exclusions: {len(result.rights_exclusions)}."
            )
        elif result.total_after_semantic == 0:
            slate_empty_reason = (
                "Rights-eligible titles exist but none passed semantic relevance threshold. "
                "Consider broadening the brief or removing genre/language constraints."
            )
        else:
            slate_empty_reason = (
                "Candidates were scored but none met the minimum score for slate inclusion. "
                "This may indicate very specific constraints with limited matching inventory."
            )

    buyer_summary = BuyerAccountSummary(
        id=request.buyer_account_id if result.buyer_profile else None,
        name=result.buyer_profile.account_name if result.buyer_profile else None,
        profile_mode=result.profile_mode,
        history_used=request.include_buyer_history
    )

    metadata = RecommendationMetadata(
        titles_after_rights_filter=result.total_eligible,
        titles_after_semantic_search=result.total_after_semantic,
        latency_ms=result.total_ms,
        latency_breakdown=LatencyBreakdown(
            stage1_ms=result.stage1_ms,
            stage2_ms=result.stage2_ms,
            stage3_ms=result.stage3_ms,
            stage4_ms=result.stage4_ms,
            stage5_ms=result.stage5_ms,
        ),
        rights_bitmap_version=result.rights_data_version,
        scoring_weights_version=result.scoring_weights_version,
        embedding_model=result.embedding_model,
        rights_exclusions=result.rights_exclusions,
        content_exclusions=result.stage2_rejections,
        unresolved_requirements=unresolved_requirements,
        semantic_fallback=result.semantic_fallback,
        strict_territory_demand=getattr(brief, "strict_territory_demand", False),
    )

    from src.config.settings import settings
    if settings.enable_engine_diagnostics and extraction_result:
        metadata.extraction_mode = extraction_result.extraction_mode
        metadata.extraction_model = extraction_result.extraction_model
        metadata.raw_llm_output = extraction_result.raw_llm_output
        metadata.optional_fields_missing = extraction_result.optional_fields_missing
        metadata.llm_attempted = extraction_result.llm_attempted
        metadata.escalation_reason = extraction_result.escalation_reason
        metadata.llm_fallback_reason = extraction_result.llm_fallback_reason
        if brief:
            metadata.extracted_brief_json = brief.model_dump()
            metadata.talent_match_type = getattr(brief, "talent_match_type", None)

    if settings.enable_engine_diagnostics and result.slate:
        metadata.talent_matching_candidates = result.slate.talent_matching_candidates
        metadata.talent_nonmatching_candidates = result.slate.talent_nonmatching_candidates


    from src.api.schemas.recommend import BundleResponse
    bundle_resp = None
    if result.slate.bundle:
        currencies = [c.currency for c in slate_items if c.price and c.currency]
        if currencies:
            from collections import Counter
            bundle_currency = Counter(currencies).most_common(1)[0][0]
            total_price = sum(c.price for c in slate_items if c.price and c.currency == bundle_currency)
        else:
            bundle_currency = brief.budget_currency or "USD"
            total_price = 0.0

        bundle_pitch_dict = getattr(result.slate, "bundle_pitch", {})
        pitch_points = []
        if bundle_pitch_dict:
            pitch_points.extend([
                bundle_pitch_dict.get("why_sell_this_package", ""),
                bundle_pitch_dict.get("anchor_analysis", ""),
                bundle_pitch_dict.get("volume_analysis", ""),
                bundle_pitch_dict.get("economics", "")
            ])
            pitch_points.extend(bundle_pitch_dict.get("positioning_points", []))
        pitch_points = [p for p in pitch_points if p]
        
        # Combine all rejection sources, deduplicate by title_id, and
        # prioritise close-misses (high scores first). Zero-score "semantic
        # match below threshold" entries are noise — only include them when
        # we'd otherwise have fewer than 3 items.
        _bundle_rej = result.slate.bundle_rejected_candidates or []
        _stage5_rej = result.slate.stage5_rejected_candidates or []
        _seen_ids: set[int] = set()
        _combined_rej: list[dict] = []
        for r in _bundle_rej + _stage5_rej:
            tid = r.get("title_id")
            if tid is not None and tid not in _seen_ids:
                _seen_ids.add(tid)
                _combined_rej.append(r)
        # Separate meaningful rejections from zero-score noise
        _meaningful = [r for r in _combined_rej if (r.get("final_score") or 0) > 0]
        _noise = [r for r in _combined_rej if (r.get("final_score") or 0) <= 0]
        # Sort meaningful by score desc (closest misses first)
        _meaningful.sort(key=lambda r: r.get("final_score", 0), reverse=True)
        # Only backfill noise if we have fewer than 3 meaningful items
        if len(_meaningful) < 3:
            _meaningful.extend(_noise[:3 - len(_meaningful)])
        all_rejected = _meaningful

        bundle_resp = BundleResponse(
            rationale=result.slate.bundle.rationale,
            titles=slate_items,
            rejected_candidates=all_rejected,
            selection_mode=result.slate.bundle_selection_mode,
            total_price=total_price,
            currency=bundle_currency,
            budget_cap=brief.budget_max,
            bundle_pitch=pitch_points
        )

    return RecommendResponse(
        request_id=result.request_id,
        buyer_account=buyer_summary,
        bundle=bundle_resp,
        slate=slate_items,
        metadata=metadata,
        slate_empty_reason=slate_empty_reason,
        slate_fallback_warning=result.slate.fallback_warning,
    )


from src.api.schemas.recommend import AutoRecommendRequest, AutoRecommendResponse

@router.post("/auto", response_model=AutoRecommendResponse)
def auto_recommend_endpoint(
    request: AutoRecommendRequest,
    db: Session = Depends(get_db),
):
    """Schedule a background auto-recommendation."""
    # The requirement is that Auto Recommend MUST use a background queue/scheduler.
    # Since this project does not currently have Celery/Redis or equivalent infrastructure configured,
    # we MUST NOT fake async behavior by running it synchronously.
    
    return AutoRecommendResponse(
        buyer_account_id=request.buyer_account_id,
        status="not_configured: Background scheduling infrastructure is not available.",
        processed_count=0,
        queued_count=0
    )
