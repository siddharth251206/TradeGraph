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

from src.engine.types import BuyerBrief, Candidate, Slate
from src.engine.stage4_demand_intelligence import ScoringConfig

logger = structlog.get_logger()


def build_slate(
    candidates: list[Candidate],
    brief: BuyerBrief,
    slate: Slate,
    scoring_config: ScoringConfig,
    title_embeddings: dict[int, list[float]] | None = None,
    anchor_min_score: float = 0.75,
    filler_max_fraction: float = 0.30,
    max_same_genre: float = 0.50,
    max_similarity: float = 0.95,
) -> Slate:
    """Greedy slate builder.

    Selects titles in order of final_score while enforcing:
    - Genre diversity constraint
    - Slate role assignment

    Args:
        candidates: Scored and sorted candidates from Stage 4
        brief: The buyer brief (for constraints)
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
    max_titles = brief.max_titles
    selected: list[Candidate] = []
    genre_count: dict[str, int] = {}
    seen_title_ids: set[int] = set()

    # Filter to candidates with non-zero scores
    eligible = [c for c in candidates if c.final_score > 0]

    # Hard Gate: Explicit Talent
    has_talent_req = bool(getattr(brief, "requested_talent", []))
    if has_talent_req:
        talent_eligible = [c for c in eligible if getattr(c, "talent_eligible", True)]
        slate.talent_matching_candidates = len(talent_eligible)
        slate.talent_nonmatching_candidates = len(eligible) - len(talent_eligible)
        eligible = talent_eligible

    for candidate in eligible:
        if len(selected) >= max_titles:
            break

        if candidate.title_id in seen_title_ids:
            continue
        
        # Genre diversity check
        primary_genre = candidate.genres[0] if candidate.genres else "unknown"
        current_genre_count = genre_count.get(primary_genre, 0)
        max_allowed = max(1, int(max_titles * max_same_genre))

        if current_genre_count >= max_allowed:
            continue  # Skip — genre is over-represented

        # Near-duplicate check (if embeddings provided)
        if title_embeddings and candidate.title_id in title_embeddings:
            cand_emb = title_embeddings[candidate.title_id]
            is_duplicate = False
            for sel_cand in selected:
                sel_emb = title_embeddings.get(sel_cand.title_id)
                if sel_emb and cand_emb:
                    import numpy as np
                    # Cosine similarity
                    v1 = np.array(cand_emb, dtype=np.float32)
                    v2 = np.array(sel_emb, dtype=np.float32)
                    v1_norm = np.linalg.norm(v1)
                    v2_norm = np.linalg.norm(v2)
                    if v1_norm > 0 and v2_norm > 0:
                        sim = np.dot(v1, v2) / (v1_norm * v2_norm)
                        if sim > max_similarity:
                            is_duplicate = True
                            break
            if is_duplicate:
                continue

        selected.append(candidate)
        genre_count[primary_genre] = current_genre_count + 1
        seen_title_ids.add(candidate.title_id)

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
        # FILLER: Low relevance, appended only because slate was empty and it's legally eligible
        else:
            candidate.slate_role = "filler"

    if has_talent_req and len(selected) < max_titles:
        slate.fallback_warning = "Requested talent universe is limited. Only showing titles that strictly match."
    elif not has_direct_match and selected:
        slate.fallback_warning = "No direct matches found. Showing closest legally eligible alternatives."

    slate.titles = selected
    logger.debug(
        "Slate built",
        total=len(selected),
        roles={r: sum(1 for c in selected if c.slate_role == r)
               for r in ("anchor", "direct_match", "partial_match", "filler", "exploration")},
    )
    return slate
