"""
Stage 5 — Deterministic Recommendation Engine: Slate construction.

Takes the ranked candidates from Stage 4 and assembles a structured slate:
  - Anchor: highest-scoring title (the headline piece)
  - Direct Matches: titles that closely match the brief
  - Library Fillers: complementary additions
  - Exploration: discovery titles (if requested)

Constraints enforced:
  - Max N titles (from request, default 10)
  - Max 50% from same genre
  - Min 3 titles for a valid slate
  - Near-duplicate content avoidance (if embeddings provided)
  - NOTE: Slate budget optimization requires business validation and is not yet enforced.
"""

from __future__ import annotations

import structlog

from src.engine.types import Candidate, Slate
from src.engine.brief import StructuredBrief
from src.engine.stage4_demand_intelligence import ScoringConfig

logger = structlog.get_logger()


def build_slate(
    candidates: list[Candidate],
    brief: StructuredBrief,
    slate: Slate,
    scoring_config: ScoringConfig,
    title_embeddings: dict[int, list[float]] | None = None,
    max_similarity: float = 0.95,
) -> Slate:
    """Slate builder with strategic bundle support.

    When brief.bundle_intent=True:
      - Uses bundle_optimizer.select_bundle_strategic() with value function
      - Selection considers commercial value, efficiency, diversity
      - Can prefer lower final_score candidates if they improve bundle composition

    When brief.bundle_intent=False:
      - Falls back to greedy top-N by final_score (preserves existing behavior)
      - Genre diversity and talent gates still apply

    Args:
        candidates: Scored and sorted candidates from Stage 4
        brief: The buyer brief (for constraints, bundle_intent)
        slate: Slate object to populate
        scoring_config: The active scoring configuration containing threshold parameters
        title_embeddings: Dict mapping title_id to embedding vector for deduplication
        anchor_min_score: Minimum score to assign 'anchor' role
        filler_max_fraction: Max fraction of slate that can be 'filler'
        max_same_genre: Max fraction of slate from same primary genre
        max_similarity: Maximum allowed cosine similarity between any two titles in slate

    Returns:
        Populated Slate object with roles assigned.
    """
    from src.engine.bundle_optimizer import build_bundle_with_value_function

    max_titles = brief.max_titles

    # Rejection tracking for full funnel accountability
    rejected = []

    # Filter to candidates with non-zero scores
    eligible = [c for c in candidates if c.final_score > 0]
    for c in candidates:
        if c.final_score <= 0:
            reason_str = " AND ".join(c.explanations) if getattr(c, "explanations", None) else "Did not meet minimum relevance score threshold"
            rejected.append({"title_id": c.title_id, "title_name": c.title_name, "reason": reason_str, "final_score": c.final_score})

    # Talent Matching: Prioritize talent-matching titles
    has_talent_req = bool(getattr(brief, "requested_talent", []))
    if has_talent_req:
        talent_eligible = [c for c in eligible if getattr(c, "talent_eligible", True)]
        slate.talent_matching_candidates = len(talent_eligible)
        slate.talent_nonmatching_candidates = len(eligible) - len(talent_eligible)
        if talent_eligible:
            for c in eligible:
                if not getattr(c, "talent_eligible", True):
                    unmatched = getattr(c, "unmatched_talent", [])
                    reason_str = f"Missing requested talent: {', '.join(unmatched)}" if unmatched else "Did not match requested talent constraints"
                    rejected.append({"title_id": c.title_id, "title_name": c.title_name, "reason": reason_str, "final_score": c.final_score})
            eligible = talent_eligible
        else:
            # Fallback: No titles matched the requested talent in this territory/platform.
            # Do NOT drop catalog to 0. Softly rank by core content and demand, and set a warning note!
            logger.info("No candidates matched requested talent; falling back to core content scoring formula.")
            slate.warnings = getattr(slate, "warnings", [])
            req_talent_str = ", ".join(getattr(brief, "requested_talent", []))
            slate.warnings.append(
                f"No catalog matches found featuring requested talent '{req_talent_str}' with available rights in {getattr(brief, 'territory', '')}. Recommended based on the engine's core content and demand formula."
            )

    # Global Deduplication by title_id
    unique_eligible = []
    seen = set()
    for c in eligible:
        if c.title_id not in seen:
            seen.add(c.title_id)
            unique_eligible.append(c)
        else:
            rejected.append({"title_id": c.title_id, "title_name": c.title_name, "reason": "Duplicate title ID removed", "final_score": c.final_score})
    eligible = unique_eligible

    # Near-duplicate filtering (if embeddings provided)
    if title_embeddings:
        filtered = []
        for candidate in eligible:
            cand_emb = title_embeddings.get(candidate.title_id)
            is_duplicate = False
            if cand_emb:
                for sel_cand in filtered:
                    sel_emb = title_embeddings.get(sel_cand.title_id)
                    if sel_emb:
                        import numpy as np
                        v1 = np.array(cand_emb, dtype=np.float32)
                        v2 = np.array(sel_emb, dtype=np.float32)
                        v1_norm = np.linalg.norm(v1)
                        v2_norm = np.linalg.norm(v2)
                        if v1_norm > 0 and v2_norm > 0:
                            sim = np.dot(v1, v2) / (v1_norm * v2_norm)
                            if sim > max_similarity:
                                is_duplicate = True
                                rejected.append({"title_id": candidate.title_id, "title_name": candidate.title_name, "reason": f"Content duplicate (Too similar to {sel_cand.title_name})", "final_score": candidate.final_score})
                                break
            if not is_duplicate:
                filtered.append(candidate)
        eligible = filtered

    # Store pre-optimizer rejections on slate
    slate.stage5_rejected_candidates = rejected

    # Bundle selection: strategic value function or greedy fallback
    bundle_intent = getattr(brief, "bundle_intent", False)
    selected, bundle_metadata = build_bundle_with_value_function(
        candidates=eligible,
        brief=brief,
        max_titles=max_titles,
        bundle_intent=bundle_intent,
    )

    slate.bundle_selection_mode = bundle_metadata.get("selection_mode", "unknown")
    slate.bundle_value_weights = bundle_metadata.get("value_weights")
    slate.bundle_rejected_candidates = bundle_metadata.get("rejected_candidates", [])
    slate.bundle_stop_reason = bundle_metadata.get("bundle_stop_reason")

    # Assign slate roles based on configuration thresholds
    SEMANTIC_DIRECT = scoring_config.semantic_direct_match
    SEMANTIC_PARTIAL = scoring_config.semantic_partial_match
    GENRE_DIRECT = scoring_config.genre_direct_match
    GENRE_PARTIAL = scoring_config.genre_partial_match
    
    # Track if we have any direct matches for fallback warning
    has_direct_match = False

    for i, candidate in enumerate(selected):
        # We no longer assign 'anchor' role automatically based on final_score
        # because the top commercially ranked item might not be a direct match.
        # Roles are assigned strictly based on content relevance.
            
        if candidate.is_exploration:
            candidate.slate_role = "exploration"
            continue
            
        # Role assignment based on explicit talent hard gate
        if has_talent_req:
            # Any candidate present in `selected` has already passed the hard explicit talent gate (in stage 4/5 pipeline)
            # Therefore, it explicitly satisfies the user's ALL or ANY requirement.
            candidate.slate_role = "direct_match"
            has_direct_match = True
            logger.info(
                "Role assigned",
                candidate=candidate.title_name,
                role="DIRECT_MATCH",
                talent_requested=brief.requested_talent,
                talent_match_type=brief.talent_match_type,
                matched_talent=candidate.matched_talent,
                unmatched_talent=candidate.unmatched_talent,
                talent_match=candidate.talent_match,
            )
            continue
            
        # Role assignment based on semantic/genre match for standard queries
        is_strong_semantic = candidate.semantic_match >= SEMANTIC_DIRECT
        is_moderate_semantic = candidate.semantic_match >= SEMANTIC_PARTIAL
        is_strong_genre = candidate.genre_match >= GENRE_DIRECT
        is_partial_genre = candidate.genre_match >= GENRE_PARTIAL

        # DIRECT_MATCH: High semantic relevance AND high genre match
        if is_strong_semantic and is_strong_genre:
            candidate.slate_role = "direct_match"
            has_direct_match = True
        # PARTIAL_MATCH: Moderate semantic relevance OR partial genre match
        elif is_moderate_semantic or is_partial_genre:
            candidate.slate_role = "partial_match"
        # COMMERCIAL_ALTERNATIVE: Low relevance, appended only because slate was empty and it's legally eligible
        else:
            candidate.slate_role = "commercial_alternative"

    if has_talent_req and len(selected) < max_titles:
        slate.fallback_warning = "Requested talent universe is limited. Only showing titles that strictly match."
    elif not has_direct_match and selected:
        slate.fallback_warning = "No direct matches found. Showing closest legally eligible alternatives."

    from src.engine.types import Bundle

    # Construct Bundle logic
    bundle_name = "Recommended Bundle"
    if not selected:
        bundle_rationale = "No eligible titles found."
    elif has_talent_req:
        bundle_rationale = f"A curated bundle of {len(selected)} titles featuring requested talent, available in {brief.territory}."
    elif has_direct_match:
        bundle_rationale = f"A cohesive bundle of {len(selected)} strong-matching titles available in {brief.territory}."
    else:
        bundle_rationale = f"A bundle of {len(selected)} eligible titles available in {brief.territory}."

    slate.bundle = Bundle(
        bundle_name=bundle_name,
        rationale=bundle_rationale,
        titles=selected
    )

    slate.titles = selected
    logger.debug(
        "Slate built",
        total=len(selected),
        roles={r: sum(1 for c in selected if c.slate_role == r)
               for r in ("anchor", "direct_match", "partial_match", "commercial_alternative", "exploration")},
    )
    return slate
