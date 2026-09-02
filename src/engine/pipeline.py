"""
Recommendation Pipeline Orchestrator — Milestone 3.

Wires Stages 2-6 into a single deterministic, auditable pipeline:

  StructuredBrief (from Stage 1: Buyer Intelligence)
      [Stage 2] Rights Intelligence  → eligible_title_ids
      [Stage 3] Content Intelligence → ContentProfile per title
                                     → semantic_match scores
      [Stage 4] Demand Intelligence  → DemandFeatureRow per title
                                     → Candidate scoring
      [Stage 5] Recommendation Engine → Rank + Slate
      [Stage 6] Explainability       → per-factor explanations

CRITICAL INVARIANTS:
  1. A title filtered by Stage 2 (Rights) NEVER re-enters via semantic search
  2. Demand features are territory-specific — no global fallback
  3. All scoring factors have deterministic missing-data behavior
  4. Every recommendation is storable for audit/replay
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional
from uuid import UUID, uuid4

import numpy as np
import structlog

from src.engine.brief import StructuredBrief
from src.engine.content_profile import (
    ContentProfile,
    build_brief_text,
    load_content_profiles,
    apply_semantic_scores,
)
from src.engine.demand_features import (
    DemandFeatureRow,
    BuyerProfileData,
    load_demand_features,
    load_buyer_profile,
    NEUTRAL_SCORE,
)
from src.engine.explainer import generate_explanations, generate_rejection_reason, generate_headline, generate_seller_pitch, generate_bundle_pitch
from src.engine.rights_intelligence import RightsIntelligenceService
from src.engine.rights_domain import RightsTimingStatus
from src.engine.types import Candidate, Slate
from src.engine.stage4_demand_intelligence import (
    ScoringConfig,
    score_demand_velocity,
    score_star_power,
    score_asset_readiness,
    score_buyer_fit,
    score_budget_fit,
    score_genre_match,
    score_language_match,
    score_talent_match,
)
from src.engine.hard_constraints import validate_hard_constraints
from src.engine.stage5_recommendation_engine import build_slate

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Pipeline result (full auditability)
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    """Full output of the recommendation pipeline — sufficient for audit."""
    request_id: UUID
    brief: StructuredBrief

    # Timing
    started_at: datetime
    stage1_ms: int = 0  # Rights Intelligence
    stage2_ms: int = 0  # Semantic search (content intelligence)
    stage3_ms: int = 0  # Demand feature loading
    stage4_ms: int = 0  # Scoring + ranking
    stage5_ms: int = 0  # Slate + explain
    total_ms: int = 0

    # Universe counts
    total_catalog: int = 0
    total_eligible: int = 0
    total_after_semantic: int = 0
    total_in_slate: int = 0

    # Versioning (for audit/replay)
    rights_data_version: Optional[str] = None
    scoring_weights_version: Optional[str] = None
    embedding_model: str = "all-MiniLM-L6-v2"

    # Buyer
    buyer_profile: Optional[BuyerProfileData] = None
    profile_mode: str = "cold_start"

    # Slate
    slate: Slate = None  # type: ignore

    # Scores for all evaluated candidates (not just slate) — for audit
    all_candidates: list[Candidate] = field(default_factory=list)
    content_profiles: dict[int, ContentProfile] = field(default_factory=dict)
    demand_features: dict[int, DemandFeatureRow] = field(default_factory=dict)
    rights_exclusions: list[dict] = field(default_factory=list)
    stage2_rejections: list[dict] = field(default_factory=list)

    # Truthfulness flags for the response layer
    semantic_fallback: bool = False   # True when embedding model was not available


# ---------------------------------------------------------------------------
# The Pipeline
# ---------------------------------------------------------------------------

class RecommendationPipeline:
    """
    Orchestrates the full recommendation pipeline.

    Stateless — all state is passed in or loaded from DB each call.
    Can be called concurrently from multiple FastAPI workers.
    """

    def __init__(self, db_session, scoring_config: Optional[ScoringConfig] = None):
        self._db = db_session
        self._scoring = scoring_config or ScoringConfig()

    def recommend_now(self, brief: StructuredBrief, buyer_account_id: int | None = None, raw_text: str | None = None, event_callback: Optional[Callable[[dict], None]] = None):
        """Synchronous seller recommendation path."""
        return self.run(brief, buyer_account_id, raw_text, event_callback)

    def auto_recommend(self, buyer_account_id: int, triggers: list[str]) -> str:
        """
        Auto Recommend boundary contract.
        
        This defines the input needed to queue a background auto-recommendation.
        Actual execution requires an async queue (e.g. Celery) which is outside
        the scope of this deterministic engine boundary.
        """
        return f"Auto-recommendation queued for buyer {buyer_account_id} based on {triggers}"

    def run(
        self,
        brief: StructuredBrief,
        buyer_account_id: int | None = None,
        raw_text: str | None = None,
        event_callback: Optional[Callable[[dict], None]] = None,
    ) -> PipelineResult:
        """
        Execute the 6-stage recommendation cascade.

        Args:
            brief: The validated StructuredBrief from Stage 1.
            buyer_account_id: Optional buyer account for profile loading.
            raw_text: Raw query text for semantic search.
            event_callback: Optional callable that receives stage event dicts.
                            Used by SSE streaming endpoint. Pipeline works without it.
        """
        def _emit(event: dict) -> None:
            """Non-blocking event emission — ignores any callback errors."""
            if event_callback:
                try:
                    event_callback(event)
                except Exception:
                    pass  # Never let event emission crash the pipeline
        # Generate a request ID internally if this is called directly
        from uuid import uuid4
        request_id = uuid4()

        result = PipelineResult(
            request_id=request_id,
            brief=brief,
            started_at=datetime.now(timezone.utc),
            scoring_weights_version=self._scoring.version,
        )
        t_start = time.perf_counter()

        logger.info("Pipeline started", request_id=str(request_id), territory=brief.territory, platform=brief.platform)

        # Build raw text once
        brief_text = build_brief_text(brief, raw_text)

        _emit({
            "event": "pipeline_start",
            "request_id": str(request_id),
            "brief_summary": {
                "territory": brief.territory,
                "platform": brief.platform.value if brief.platform else None,
                "genres": brief.genres,
                "language": brief.language,
                "requested_talent": getattr(brief, "requested_talent", []) or [],
                "release_year_min": brief.release_year_min,
            },
        })

        # --- Get all active title IDs ---
        from src.db.models import Title, BitmapVersion
        all_ids: list[int] = [
            t.id for t in self._db.query(Title.id).filter(Title.status == "active").all()
        ]
        result.total_catalog = len(all_ids)

        if not all_ids:
            logger.warning("Empty catalog — no titles to recommend")
            result.slate = Slate(request_id=request_id, buyer_account_id=buyer_account_id, profile_mode="cold_start")
            return result

        # --- Get rights data version ---
        bv = self._db.query(BitmapVersion).filter(BitmapVersion.is_current == True).first()
        result.rights_data_version = bv.version if bv else None

        # =====================================================================
        # STAGE 1: Rights Intelligence
        # =====================================================================
        t0 = time.perf_counter()
        from src.config.settings import settings
        rights_svc = RightsIntelligenceService(
            self._db,
            result.rights_data_version,
            expiry_soon_days=settings.rights_expiry_soon_days,
        )
        universe = rights_svc.evaluate(brief=brief, all_title_ids=all_ids)
        result.stage1_ms = int((time.perf_counter() - t0) * 1000)

        eligible_ids = universe.eligible_title_ids
        result.total_eligible = len(eligible_ids)
        rights_by_title = {ev.title_id: ev for ev in universe.evaluations}
        # Smart filtering of rights exclusions for UI relevance ("Heartbreakers")
        # Only show titles that actually matched the requested talent, genres, or were explicitly named
        excluded_ids = [ev.title_id for ev in universe.evaluations if not ev.is_eligible]
        relevant_excl_ids = set(excluded_ids) # Default to all if no filter
        if excluded_ids:
            from src.db.models import Title
            from src.engine.talent_matching import normalize_person_name
            excl_titles = self._db.query(Title).filter(Title.id.in_(excluded_ids)).all()
            
            req_talent = [normalize_person_name(t) for t in (getattr(brief, "requested_talent", []) or [])]
            req_genres = [g.lower() for g in (brief.genres or [])]
            req_sim = [t.lower() for t in (brief.similarity_titles or [])]
            
            if req_talent or req_sim or req_genres:
                relevant_excl_ids = set()
                for t in excl_titles:
                    if t.title and t.title.lower() in req_sim:
                        relevant_excl_ids.add(t.id)
                        continue
                    title_talent = [normalize_person_name(x) for x in (t.cast_names or []) + getattr(t, "director_names", [])]
                    if req_talent and any(x in title_talent for x in req_talent):
                        relevant_excl_ids.add(t.id)
                        continue
                    if req_genres:
                        t_genres = [g.lower() for g in (t.genres or [])]
                        if any(g in t_genres for g in req_genres):
                            relevant_excl_ids.add(t.id)
                            
        result.rights_exclusions = [
            {"title_id": ev.title_id, "title": ev.title_name,
             "state": ev.resolution_state.value, "reason": ev.resolution_reason}
            for ev in universe.evaluations if not ev.is_eligible and ev.title_id in relevant_excl_ids
        ]

        logger.info(
            "Stage 1 complete: Rights Intelligence",
            eligible=len(eligible_ids),
            excluded=len(all_ids) - len(eligible_ids),
            ms=result.stage1_ms,
        )
        _emit({
            "event": "stage_complete",
            "stage": 1,
            "name": "Rights Intelligence",
            "duration_ms": result.stage1_ms,
            "result": {"eligible": len(eligible_ids), "excluded": len(all_ids) - len(eligible_ids)},
        })

        if not eligible_ids:
            logger.warning("No eligible titles after rights filter")
            result.slate = Slate(request_id=request_id, buyer_account_id=buyer_account_id, profile_mode="cold_start")
            return result

        # =====================================================================
        # STAGE 2: Content Intelligence (semantic search on ELIGIBLE only)
        # =====================================================================
        t0 = time.perf_counter()

        # Load content profiles for eligible titles
        profiles = load_content_profiles(eligible_ids, self._db)

        # Apply negative preferences hard-gate against genres
        if hasattr(brief, "negative_preferences") and brief.negative_preferences:
            neg_prefs = {np.strip().lower() for np in brief.negative_preferences}
            surviving_ids = []
            for tid in eligible_ids:
                p = profiles.get(tid)
                if p and getattr(p, "genres", None):
                    p_genres_lower = {g.lower() for g in p.genres}
                    # If this title has a negative genre, exclude it completely.
                    overlap = p_genres_lower.intersection(neg_prefs)
                    if overlap:
                        result.stage2_rejections.append({
                            "title_id": tid,
                            "reason": f"Negative preference match on genre: {', '.join(overlap)}",
                            "title_name": p.title if p else str(tid)
                        })
                        continue
                surviving_ids.append(tid)
            eligible_ids = surviving_ids

        # Apply release year hard-gates
        if getattr(brief, "release_year_min", None) is not None or getattr(brief, "release_year_max", None) is not None:
            surviving_ids = []
            for tid in eligible_ids:
                p = profiles.get(tid)
                if p:
                    y = p.release_year
                    if y is not None:
                        if brief.release_year_min is not None and y < brief.release_year_min:
                            continue
                        if brief.release_year_max is not None and y > brief.release_year_max:
                            continue
                surviving_ids.append(tid)
            eligible_ids = surviving_ids

        # Apply subtitles/dubbing hard-gates
        if getattr(brief, "subtitles_required", None):
            req_subs = {s.lower().strip() for s in brief.subtitles_required}
            surviving_ids = []
            for tid in eligible_ids:
                p = profiles.get(tid)
                if p:
                    avail = getattr(p, "subtitle_languages", [])
                    if isinstance(avail, list):
                        avail_subs = {s.lower().strip() for s in avail if isinstance(s, str)}
                    else:
                        avail_subs = set()

                    if not req_subs.issubset(avail_subs):
                        continue
                surviving_ids.append(tid)
            eligible_ids = surviving_ids

        if getattr(brief, "dubbing_required", None):
            req_dubs = {d.lower().strip() for d in brief.dubbing_required}
            surviving_ids = []
            for tid in eligible_ids:
                p = profiles.get(tid)
                if p:
                    avail = getattr(p, "dubbing_languages", [])
                    if isinstance(avail, list):
                        avail_dubs = {d.lower().strip() for d in avail if isinstance(d, str)}
                    else:
                        avail_dubs = set()

                    if not req_dubs.issubset(avail_dubs):
                        continue
                surviving_ids.append(tid)
            eligible_ids = surviving_ids

        # If everything was excluded, return early
        if not eligible_ids:
            logger.warning("No eligible titles after negative preferences filter")
            result.slate = Slate(request_id=request_id, buyer_account_id=buyer_account_id, profile_mode="cold_start")
            result.slate.titles_after_rights = len(rights_by_title)
            result.slate.titles_after_semantic = 0
            return result

        # Brief text is already built above

        # Run semantic search — ONLY on eligible_ids
        from src.engine.stage3_content_intelligence import (
            embed_brief,
            semantic_search,
            _embedding_model,
            _embedding_matrix,
            _title_ids,
        )

        semantic_results: list[tuple[int, float]] = []
        exploration_set: set[int] = set()
        _semantic_fallback = False

        if _embedding_model is not None and _embedding_matrix is not None and _title_ids:
            try:
                brief_vec = embed_brief(brief_text, similarity_titles=getattr(brief, 'similarity_titles', []))
                # exploration_fraction=0 for determinism (no randomness in pipeline)
                raw_results = semantic_search(
                    brief_embedding=brief_vec,
                    available_title_ids=eligible_ids,
                    top_k=len(eligible_ids),  # consider all eligible
                    exploration_fraction=0.0,  # fully deterministic
                )
                semantic_results = raw_results
            except Exception as exc:
                logger.warning(
                    "Semantic search failed — falling back to neutral scores (NOT semantic evidence)",
                    error=str(exc),
                )
                semantic_results = [(tid, 0.5) for tid in eligible_ids]
                _semantic_fallback = True
        else:
            # No embedding model OR no title-embedding matrix loaded —
            # neutral placeholder scores, NOT semantic matches. Flag as fallback so
            # the 0.5 placeholders are never labelled as real content relevance.
            logger.warning(
                "Embedding model/matrix not loaded — semantic scores are neutral placeholders, not real similarity"
            )
            semantic_results = [(tid, 0.5) for tid in eligible_ids]
            _semantic_fallback = True

        result.semantic_fallback = _semantic_fallback

        # Apply scores back to profiles
        apply_semantic_scores(profiles, semantic_results, exploration_set)

        result.total_after_semantic = len(semantic_results)
        result.stage2_ms = int((time.perf_counter() - t0) * 1000)

        logger.info(
            "Stage 2 complete: Content Intelligence",
            candidates=len(semantic_results),
            top_score=max((s for _, s in semantic_results), default=0),
            semantic_fallback=_semantic_fallback,
            ms=result.stage2_ms,
        )
        _emit({
            "event": "stage_complete",
            "stage": 2,
            "name": "Content Intelligence",
            "duration_ms": result.stage2_ms,
            "result": {
                "candidates": len(semantic_results),
                "semantic_fallback": _semantic_fallback,
            },
        })

        # =====================================================================
        # STAGE 3: Demand Intelligence
        # =====================================================================
        t0 = time.perf_counter()

        safe_territory = brief.territory or "UNKNOWN"
        strict_terr = getattr(brief, "strict_territory_demand", False)
        demand_map = load_demand_features(
            eligible_ids,
            safe_territory,
            self._db,
            strict_territory_demand=strict_terr,
        )

        # Seller-controlled buyer history toggle (Iteration 1).
        # When include_buyer_history=False (default), pipeline runs cold-start
        # even if buyer_account_id is known — no silent history injection.
        # When True, buyer profile is loaded for buyer_fit scoring + pivot detection.
        _use_history = getattr(brief, "include_buyer_history", False) and buyer_account_id is not None
        buyer_profile = load_buyer_profile(buyer_account_id if _use_history else None, self._db)

        result.demand_features = demand_map
        result.buyer_profile = buyer_profile
        result.profile_mode = buyer_profile.profile_mode if buyer_profile else "cold_start"

        result.stage3_ms = int((time.perf_counter() - t0) * 1000)
        logger.info(
            "Stage 3 complete: Demand Intelligence",
            demand_found=sum(1 for d in demand_map.values() if not d.is_missing),
            demand_missing=sum(1 for d in demand_map.values() if d.is_missing),
            ms=result.stage3_ms,
        )
        _emit({
            "event": "stage_complete",
            "stage": 3,
            "name": "Demand Intelligence",
            "duration_ms": result.stage3_ms,
            "result": {
                "demand_found": sum(1 for d in demand_map.values() if not d.is_missing),
                "demand_missing": sum(1 for d in demand_map.values() if d.is_missing),
                "buyer_profile": buyer_profile.profile_mode if buyer_profile else "cold_start",
            },
        })

        # =====================================================================
        # STAGE 4: Score + Rank
        # =====================================================================
        t0 = time.perf_counter()

        # Build title_metadata dict for stage4 scoring
        title_metadata = {
            tid: {
                "star_power_global": p.star_power_global,
                "genres": p.genres,
                "language": p.language,
                "has_subtitles": p.has_subtitles,
                "has_dubbing": p.has_dubbing,
                "subtitle_languages": getattr(p, "subtitle_languages", []),
                "dubbing_languages": getattr(p, "dubbing_languages", []),
                "cast_names": getattr(p, "cast_names", []),
                "director_names": getattr(p, "director_names", []),
            }
            for tid, p in profiles.items()
        }

        # Build title_embeddings dict for buyer_fit
        title_embeddings = {
            tid: p.embedding.tolist() if p.embedding is not None else []
            for tid, p in profiles.items()
        }

        # Convert buyer profile for stage4 compatibility
        buyer_profile_dict = None
        if buyer_profile and not buyer_profile.is_cold_start:
            buyer_profile_dict = {
                "preference_vector": buyer_profile.preference_vector,
                "genre_preferences": buyer_profile.genre_preferences,
            }

        # Build demand features in the format stage4 expects
        demand_features_legacy = {
            (tid, safe_territory.upper()): {
                "composite_demand_score": df.adjusted_score
            }
            for tid, df in demand_map.items()
        }

        # Build candidates
        candidates: list[Candidate] = []
        for title_id in eligible_ids:
            profile = profiles.get(title_id)
            if not profile:
                continue

            demand = demand_map.get(title_id)

            rights_eval = rights_by_title.get(title_id)
            cand = Candidate(
                title_id=title_id,
                title_name=profile.title,
                release_year=profile.release_year,
                genres=profile.genres,
                semantic_match=profile.semantic_match,
                is_exploration=profile.is_exploration,
                price=rights_eval.price if rights_eval else profile.price,
                currency=rights_eval.currency if rights_eval else profile.currency,
                semantic_fallback=_semantic_fallback,
            )
            rights_ev = rights_by_title.get(title_id)
            if rights_ev:
                cand.rights_resolution_state = rights_ev.resolution_state.value
                cand.rights_resolution_reason = rights_ev.resolution_reason or ""
                # Iteration 2: wire rights timing metadata
                cand.rights_expiry_date = rights_ev.rights_expiry_date
                cand.rights_available_from = rights_ev.rights_available_from
                cand.days_until_expiry = rights_ev.days_until_expiry
                cand.days_until_available = rights_ev.days_until_available
                cand.avail_window_start = rights_ev.avail_window_start
                cand.avail_window_end = rights_ev.avail_window_end
                cand.rights_timing_status = rights_ev.rights_timing_status or ""
                cand.rights_display_status = rights_ev.rights_display_status or ""
                cand.rights_display_detail = rights_ev.rights_display_detail or ""
                cand.rights_data_type = rights_ev.data_type
                cand.rights_exclusivity = rights_ev.exclusivity
                cand.rights_buyer_licensee = rights_ev.buyer_licensee
                cand.rights_source_id = rights_ev.source_rights_id
                cand.rights_unit_id = rights_ev.rights_record_id
                cand.rights_availability_id = rights_ev.rights_availability_id
                cand.holdback_days = rights_ev.holdback_days
                cand.rights_language = rights_ev.rights_language

            # Demand Intelligence scoring
            cand.genre_match = score_genre_match(brief.genres, cand.genres)
            
            req_talent = getattr(brief, "requested_talent", None) or []
            match_type = getattr(brief, "talent_match_type", "ALL")
            score_tm, matched_names = score_talent_match(
                req_talent,
                title_metadata.get(title_id, {}).get("cast_names", []),
                title_metadata.get(title_id, {}).get("director_names", []),
                match_type=match_type,
            )
            cand.talent_match = score_tm
            cand.matched_talent = matched_names
            
            # Normalize to find unmatched talent accurately (avoiding space/casing false negatives)
            from src.engine.talent_matching import normalize_person_name
            norm_matched = {normalize_person_name(m) for m in matched_names}
            cand.unmatched_talent = [t for t in req_talent if normalize_person_name(t) not in norm_matched]
            
            if req_talent:
                cand.talent_eligible = (score_tm > 0.0)
            else:
                cand.talent_eligible = True
            
            lang_val = title_metadata.get(title_id, {}).get("language")
            cand.language_match = score_language_match(
                brief.language,
                str(lang_val) if lang_val is not None else None,
                title_metadata.get(title_id, {}).get("subtitle_languages", []),
                title_metadata.get(title_id, {}).get("dubbing_languages", []),
            )

            # Demand velocity — track fallback
            if demand and not demand.is_missing:
                cand.demand_velocity = score_demand_velocity(
                    title_id, safe_territory, demand_features_legacy
                )
                cand.demand_is_fallback = False
                cand.demand_is_territory_specific = getattr(demand, 'is_territory_specific', True)
            else:
                cand.demand_velocity = 0.5  # neutral placeholder
                cand.demand_is_fallback = True
                cand.demand_is_territory_specific = False

            cand.star_power = score_star_power(title_id, title_metadata)
            cand.asset_readiness = score_asset_readiness(title_id, title_metadata, brief)

            # Buyer fit — track fallback (cold-start buyer = no real preference vector)
            cand.buyer_fit = score_buyer_fit(
                title_id=title_id,
                buyer_profile=buyer_profile_dict,
                title_genres=profile.genres,
            )
            cand.buyer_fit_is_fallback = (buyer_profile_dict is None or not buyer_profile_dict.get("genre_preferences"))

            # Budget fit — track fallback (no price = cannot compute real fit)
            cand.budget_fit_is_fallback = (cand.price is None or cand.currency is None or cand.currency != brief.budget_currency)
            cand.budget_fit = score_budget_fit(
                price=cand.price,
                budget_max=brief.budget_max,
                price_currency=cand.currency,
                budget_currency=brief.budget_currency,
                over_budget_decay=self._scoring.over_budget_decay,
                over_budget_max=self._scoring.over_budget_max,
            )

            # Brief constraint: apply Hard Constraints Validator
            is_eligible, rejection_reason = validate_hard_constraints(
                candidate=cand,
                profile=profile,
                brief=brief,
                scoring_config=self._scoring,
            )
            
            if not is_eligible:
                cand.final_score = 0.0
                # Exclude from normal candidate pool but record in all_candidates
                # with rejection reason set as an explanation.
                cand.explanations = [rejection_reason] if rejection_reason else []
                candidates.append(cand)
                continue

            # Final score — only if semantic is above threshold
            # (when semantic is fallback, min_semantic_score check is still applied
            #  so fallback titles with 0.5 DO pass unless threshold > 0.5)
            if cand.semantic_match < self._scoring.min_semantic_score:
                cand.final_score = 0.0
                reasons = ["Semantic match below minimum threshold"]
                if not getattr(cand, "talent_eligible", True):
                    unmatched = getattr(cand, "unmatched_talent", [])
                    if unmatched:
                        reasons.append(f"Missing requested talent: {', '.join(unmatched)}")
                    else:
                        reasons.append("Did not match requested talent")
                cand.explanations = reasons
            else:
                cand.final_score = self._scoring.compute_final_score(cand)

            candidates.append(cand)

        # Sort by final_score descending
        # Iteration 2: Rights-aware ordering
        # To ensure expiring titles are surfaced earlier WITHOUT sacrificing overall relevance,
        # we bucket final_score into broad relevance bands (e.g. 0.1 increments).
        # Within the same relevance band, rights urgency determines the order.
        def get_rights_urgency(c: Candidate) -> int:
            if c.rights_timing_status == RightsTimingStatus.EXPIRING_SOON.value and c.days_until_expiry is not None:
                return 10000 - c.days_until_expiry
            return 0

        candidates.sort(
            key=lambda c: (
                round(c.final_score, 1),
                get_rights_urgency(c),
                c.final_score
            ),
            reverse=True
        )

        result.stage4_ms = int((time.perf_counter() - t0) * 1000)
        logger.info(
            "Stage 4 complete: Scoring + Ranking",
            candidates_scored=len(candidates),
            top_score=candidates[0].final_score if candidates else 0,
            ms=result.stage4_ms,
        )
        _emit({
            "event": "stage_complete",
            "stage": 4,
            "name": "Scoring and Ranking",
            "duration_ms": result.stage4_ms,
            "result": {
                "candidates_scored": len(candidates),
                "top_score": round(candidates[0].final_score, 3) if candidates else 0,
                "talent_gate_active": bool(getattr(brief, "requested_talent", [])),
            },
        })

        # =====================================================================
        # STAGE 5: Slate Construction + Explanations
        # =====================================================================
        t0 = time.perf_counter()

        slate = Slate(
            request_id=request_id,
            buyer_account_id=buyer_account_id,
            profile_mode=result.profile_mode,
            titles_after_rights=len(eligible_ids),
            titles_after_semantic=len(candidates),  # All eligible IDs continue, semantic search overlay is non-filtering
            rights_bitmap_version=result.rights_data_version,
            scoring_weights_version=self._scoring.version,
            embedding_model=result.embedding_model,
        )

        slate = build_slate(
            candidates=candidates,
            brief=brief,
            slate=slate,
            scoring_config=self._scoring,
        )
        result.total_in_slate = len(slate.titles)

        # Generate explanations for selected titles
        selected_ids = {c.title_id for c in slate.titles}
        selection_cutoff = slate.titles[-1].final_score if slate.titles else 0.0

        for candidate in candidates:
            profile = profiles.get(candidate.title_id)
            demand = demand_map.get(candidate.title_id)

            if not profile:
                continue

            if candidate.title_id in selected_ids:
                candidate.explanations = generate_explanations(
                    candidate=candidate,
                    profile=profile,
                    demand=demand,
                    brief=brief,
                    buyer_profile=buyer_profile,
                )
                candidate.headline = generate_headline(
                    candidate=candidate,
                    profile=profile,
                    demand=demand,
                    brief=brief,
                    buyer_profile=buyer_profile,
                )
                candidate.seller_pitch = generate_seller_pitch(
                    candidate=candidate,
                    profile=profile,
                    demand=demand,
                    brief=brief,
                    buyer_profile=buyer_profile,
                )
                candidate.confidence = min(1.0, candidate.final_score * 1.2)
            else:
                # Capture rejection reason for notable excluded candidates
                if candidate.final_score > 0.3:
                    candidate.explanations = [
                        generate_rejection_reason(candidate, profile, brief, selection_cutoff)
                    ]

        if slate.bundle:
            currencies = [c.currency for c in slate.titles if c.price and c.currency]
            if currencies:
                from collections import Counter
                bundle_currency = Counter(currencies).most_common(1)[0][0]
                total_price = sum(float(c.price) for c in slate.titles if c.price and c.currency == bundle_currency)
            else:
                total_price = 0.0
            slate.bundle_pitch = generate_bundle_pitch(brief, slate.titles, total_price)

        result.stage5_ms = int((time.perf_counter() - t0) * 1000)
        result.total_ms = result.stage1_ms + result.stage2_ms + result.stage3_ms + result.stage4_ms + result.stage5_ms
        result.slate = slate
        result.all_candidates = candidates
        result.content_profiles = profiles

        logger.info(
            "Pipeline complete",
            request_id=str(request_id),
            slate_size=len(slate.titles),
            total_ms=result.total_ms,
            stage1_ms=result.stage1_ms,
            stage2_ms=result.stage2_ms,
            stage3_ms=result.stage3_ms,
            stage4_ms=result.stage4_ms,
            stage5_ms=result.stage5_ms,
        )
        _emit({
            "event": "stage_complete",
            "stage": 5,
            "name": "Slate Construction and Explainability",
            "duration_ms": result.stage5_ms,
            "result": {"slate_size": len(slate.titles)},
        })
        _emit({
            "event": "pipeline_complete",
            "request_id": str(request_id),
            "total_ms": result.total_ms,
            "slate_size": len(slate.titles),
        })

        return result

    def save_audit_record(self, result: PipelineResult) -> None:
        """Persist the recommendation request + results for audit/replay."""
        from src.db.models import RecommendationRequest, RecommendationResult
        import json

        brief = result.brief

        req = RecommendationRequest(
            id=result.request_id,
            buyer_account_id=result.buyer_profile.account_id if result.buyer_profile else None,
            brief_text=build_brief_text(brief),
            territory_code=brief.territory,
            platform_code=brief.platform.value if brief.platform else None,
            budget_max=brief.budget_max,
            budget_currency=brief.budget_currency,
            genres=brief.genres,
            request_metadata={
                "discovery_mode": brief.territory is None or brief.platform is None,
                "requested_talent": getattr(brief, "requested_talent", []) or [],
                "positive_preferences": brief.positive_preferences or [],
                "negative_preferences": brief.negative_preferences or [],
                "language": brief.language,
                # Full brief JSON stored for follow-up context retrieval
                "_structured_brief": brief.model_dump(mode="json"),
            },
            rights_bitmap_version=result.rights_data_version,
            scoring_weights_version=result.scoring_weights_version,
            embedding_model_version=result.embedding_model,
            profile_mode=result.profile_mode,
            total_candidates_stage1=result.total_eligible,
            total_candidates_stage2=result.total_after_semantic,
            latency_ms=result.total_ms,
            latency_stage1_ms=result.stage1_ms,
            latency_stage2_ms=result.stage2_ms,
            latency_stage3_ms=result.stage3_ms,
            latency_stage4_ms=result.stage4_ms,
            latency_stage5_ms=result.stage5_ms,
            created_at=result.started_at,
        )
        self._db.add(req)

        for rank, candidate in enumerate(result.slate.titles, start=1):
            self._db.add(RecommendationResult(
                request_id=result.request_id,
                title_id=candidate.title_id,
                rank=rank,
                slate_role=candidate.slate_role,
                final_score=candidate.final_score,
                score_breakdown={
                    "semantic_match": candidate.semantic_match,
                    "talent_match": getattr(candidate, "talent_match", 0.0),
                    "demand_velocity": candidate.demand_velocity,
                    "star_power": candidate.star_power,
                    "asset_readiness": candidate.asset_readiness,
                    "buyer_fit": candidate.buyer_fit,
                    "budget_fit": candidate.budget_fit,
                    # Iteration 2: rights timing provenance
                    "rights_timing_status": candidate.rights_timing_status,
                    "rights_display_status": candidate.rights_display_status,
                    "rights_expiry_date": str(candidate.rights_expiry_date) if candidate.rights_expiry_date else None,
                    "rights_available_from": str(candidate.rights_available_from) if candidate.rights_available_from else None,
                    "days_until_expiry": candidate.days_until_expiry,
                },
                explanation=candidate.explanations,
                confidence=candidate.confidence,
            ))

        try:
            self._db.commit()
        except Exception as exc:
            logger.warning("Audit record save failed (non-fatal)", error=str(exc))
            self._db.rollback()
