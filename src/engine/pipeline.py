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
from typing import Optional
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
from src.engine.explainer import generate_explanations, generate_rejection_reason
from src.engine.rights_intelligence import RightsIntelligenceService
from src.engine.types import BuyerBrief, Candidate, Slate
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

    def run(self, brief: StructuredBrief, buyer_account_id: int | None = None, raw_text: str | None = None) -> PipelineResult:
        """
        Execute the 6-stage recommendation cascade.
        """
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
        rights_svc = RightsIntelligenceService(self._db, result.rights_data_version)
        universe = rights_svc.evaluate(brief=brief, all_title_ids=all_ids)
        result.stage1_ms = int((time.perf_counter() - t0) * 1000)

        eligible_ids = universe.eligible_title_ids
        result.total_eligible = len(eligible_ids)
        rights_by_title = {ev.title_id: ev for ev in universe.evaluations}
        result.rights_exclusions = [
            {"title_id": ev.title_id, "title": ev.title_name,
             "state": ev.resolution_state.value, "reason": ev.resolution_reason}
            for ev in universe.evaluations if not ev.is_eligible
        ]

        logger.info(
            "Stage 1 complete: Rights Intelligence",
            eligible=len(eligible_ids),
            excluded=len(all_ids) - len(eligible_ids),
            ms=result.stage1_ms,
        )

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

        # Brief text is already built above

        # Run semantic search — ONLY on eligible_ids
        from src.engine.stage3_content_intelligence import (
            embed_brief,
            semantic_search,
            _embedding_model,
        )

        semantic_results: list[tuple[int, float]] = []
        exploration_set: set[int] = set()
        _semantic_fallback = False

        if _embedding_model is not None:
            try:
                brief_vec = embed_brief(brief_text)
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
            # No embedding model — neutral placeholder scores, NOT semantic matches
            logger.warning(
                "Embedding model not loaded — semantic scores are neutral placeholders, not real similarity"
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

        # =====================================================================
        # STAGE 3: Demand Intelligence
        # =====================================================================
        t0 = time.perf_counter()

        safe_territory = brief.territory or "UNKNOWN"
        demand_map = load_demand_features(eligible_ids, safe_territory, self._db)
        buyer_profile = load_buyer_profile(buyer_account_id, self._db)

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

        # =====================================================================
        # STAGE 4: Score + Rank
        # =====================================================================
        t0 = time.perf_counter()

        # Build legacy BuyerBrief for compatibility with stage4 scoring functions
        legacy_brief = BuyerBrief(
            raw_text=brief_text,
            territory=safe_territory,
            platform=brief.platform.value if brief.platform else None,
            budget_max=brief.budget_max,
            budget_currency=brief.budget_currency,
            genres=brief.genres or [],
            language=brief.language,
            positive_preferences=brief.positive_preferences or [],
            requested_talent=getattr(brief, "requested_talent", None) or [],
            talent_match_type=getattr(brief, "talent_match_type", "ALL"),
            negative_preferences=brief.negative_preferences or [],
            subtitles_required=getattr(brief, "subtitles_required", None) or [],
            dubbing_required=getattr(brief, "dubbing_required", None) or [],
            max_titles=brief.max_titles,
        )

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

            cand = Candidate(
                title_id=title_id,
                title_name=profile.title,
                release_year=profile.release_year,
                genres=profile.genres,
                semantic_match=profile.semantic_match,
                is_exploration=profile.is_exploration,
                price=profile.price,
                currency=profile.currency,
                semantic_fallback=_semantic_fallback,
            )
            rights_ev = rights_by_title.get(title_id)
            if rights_ev:
                cand.rights_resolution_state = rights_ev.resolution_state.value
                cand.rights_resolution_reason = rights_ev.resolution_reason or ""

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
            else:
                cand.demand_velocity = 0.5  # neutral placeholder
                cand.demand_is_fallback = True

            cand.star_power = score_star_power(title_id, title_metadata)
            cand.asset_readiness = score_asset_readiness(title_id, title_metadata, legacy_brief)

            # Buyer fit — track fallback (cold-start buyer = no real preference vector)
            cand.buyer_fit = score_buyer_fit(
                title_id=title_id,
                buyer_profile=buyer_profile_dict,
                title_genres=profile.genres,
            )
            cand.buyer_fit_is_fallback = (buyer_profile_dict is None or not buyer_profile_dict.get("genre_preferences"))

            # Budget fit — track fallback (no price = cannot compute real fit)
            cand.budget_fit = score_budget_fit(
                price=cand.price,
                budget_max=brief.budget_max,
                over_budget_decay=self._scoring.over_budget_decay,
                over_budget_max=self._scoring.over_budget_max,
            )
            cand.budget_fit_is_fallback = (cand.price is None)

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
                cand.explanations = ["Semantic match below minimum threshold"]
            else:
                cand.final_score = self._scoring.compute_final_score(cand)

            candidates.append(cand)

        # Sort by final_score descending
        candidates.sort(key=lambda c: c.final_score, reverse=True)

        result.stage4_ms = int((time.perf_counter() - t0) * 1000)
        logger.info(
            "Stage 4 complete: Scoring + Ranking",
            candidates_scored=len(candidates),
            top_score=candidates[0].final_score if candidates else 0,
            ms=result.stage4_ms,
        )

        # =====================================================================
        # STAGE 5: Slate Construction + Explanations
        # =====================================================================
        t0 = time.perf_counter()

        slate = Slate(
            request_id=request_id,
            buyer_account_id=buyer_account_id,
            profile_mode=result.profile_mode,
            titles_after_rights=len(eligible_ids),
            titles_after_semantic=len(semantic_results),
            rights_bitmap_version=result.rights_data_version,
            scoring_weights_version=self._scoring.version,
            embedding_model=result.embedding_model,
        )

        slate = build_slate(
            candidates=candidates,
            brief=legacy_brief,
            slate=slate,
            scoring_config=self._scoring,
            anchor_min_score=0.75,
            filler_max_fraction=0.30,
            max_same_genre=0.50,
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
                candidate.confidence = min(1.0, candidate.final_score * 1.2)
            else:
                # Capture rejection reason for notable excluded candidates
                if candidate.final_score > 0.3:
                    candidate.explanations = [
                        generate_rejection_reason(candidate, profile, brief, selection_cutoff)
                    ]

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
                },
                explanation=candidate.explanations,
                confidence=candidate.confidence,
            ))

        try:
            self._db.commit()
        except Exception as exc:
            logger.warning("Audit record save failed (non-fatal)", error=str(exc))
            self._db.rollback()
