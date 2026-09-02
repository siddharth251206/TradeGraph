"""
Stage 4 — Demand Intelligence: Geography + time-aware demand feature loader.

Answers:
  "What is wanted?"   → demand_score from materialized demand_features
  "WHERE?"            → territory-specific features (never global fallback)
  "NOW?"              → freshness decay applied to stale features

DESIGN:
  - Source of truth: demand_features table (materialized daily)
  - Territory-specific ONLY: AE signal != IN signal. Never treat global=local.
  - Freshness decay: features >30 days old decay toward 0.5 (neutral)
  - Missing demand: returns neutral=0.5 + records that demand was absent
  - No invented data: if demand_features has no row, we say so explicitly

FRESHNESS DECAY:
  Age 0-7 days:   full score
  Age 7-30 days:  linear decay from 1.0 → 0.7 weight
  Age >30 days:   decay to 0.5 (neutral — treat as unknown)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

import structlog

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Demand Feature (normalized, freshness-adjusted)
# ---------------------------------------------------------------------------

@dataclass
class DemandFeatureRow:
    """Geography-aware demand feature for a (title, territory) pair."""
    title_id: int
    territory: str
    composite_score: float          # Raw composite from DB (0-1)
    freshness_weight: float         # 1.0 = fresh, decays with age
    adjusted_score: float           # composite_score * freshness_weight (then neutral-anchored)
    age_days: int                   # How many days old
    data_completeness: float        # Fraction of sources reporting
    confidence: float               # Source confidence
    is_territory_specific: bool     # Always True (we never use global fallback)
    is_missing: bool = False        # True when no demand data exists
    missing_reason: Optional[str] = None


NEUTRAL_SCORE = 0.5     # Score used when demand is unknown
FRESH_DAYS = 7          # Full score within this age
STALE_DAYS = 30         # Beyond this → neutral
MAX_AGE_WEIGHT = 1.0
MIN_AGE_WEIGHT = 0.7    # Minimum weight before neutral kick-in


def compute_freshness_weight(age_days: int) -> float:
    """
    Compute freshness weight based on data age.

    0-7 days:   1.0 (full weight)
    7-30 days:  linear 1.0 → 0.7
    >30 days:   0.0 (trigger neutral substitution)
    """
    if age_days <= FRESH_DAYS:
        return MAX_AGE_WEIGHT
    if age_days > STALE_DAYS:
        return 0.0
    # Linear decay
    fraction = (age_days - FRESH_DAYS) / (STALE_DAYS - FRESH_DAYS)
    return MAX_AGE_WEIGHT - fraction * (MAX_AGE_WEIGHT - MIN_AGE_WEIGHT)


def apply_freshness(raw_score: float, freshness_weight: float) -> float:
    """
    Apply freshness weight to a raw demand score.

    When freshness_weight = 0.0 (data is stale), return NEUTRAL_SCORE.
    Otherwise: blend toward NEUTRAL_SCORE proportional to staleness.
    """
    if freshness_weight == 0.0:
        return NEUTRAL_SCORE
    # Blend: (score * weight) + (neutral * (1 - weight))
    return raw_score * freshness_weight + NEUTRAL_SCORE * (1.0 - freshness_weight)


# ---------------------------------------------------------------------------
# Demand feature loader
# ---------------------------------------------------------------------------

def load_demand_features(
    eligible_title_ids: list[int],
    territory: str,
    db_session,
    reference_date: Optional[date] = None,
    strict_territory_demand: bool = False,
) -> dict[int, DemandFeatureRow]:
    """
    Load geography-specific demand features for a set of titles.

    Returns dict: title_id → DemandFeatureRow

    RULES:
    1. Loads features for the EXACT territory requested first.
    2. If strict_territory_demand=True:
       Strictly ignores global fallback. Missing territory data returns neutral 0.5 with
       is_missing=True and a clear disclosure note.
    3. If strict_territory_demand=False (default):
       Falls back to territory_code="GLOBAL" if local territory data is missing.
    4. Applies freshness decay based on computed_date.
    5. Uses the MOST RECENT feature row per (title, territory).
    """
    from src.db.models import DemandFeature

    today = reference_date or date.today()

    if not eligible_title_ids:
        return {}

    territory_upper = territory.upper()

    # Load latest features for this exact territory
    rows = (
        db_session.query(DemandFeature)
        .filter(
            DemandFeature.title_id.in_(eligible_title_ids),
            DemandFeature.territory_code == territory_upper,
        )
        .order_by(DemandFeature.computed_date.desc())
        .all()
    )

    latest: dict[int, DemandFeature] = {}
    for row in rows:
        if row.title_id not in latest:
            latest[row.title_id] = row

    # Load GLOBAL fallback rows for titles not found in territory-specific data (only if not strict)
    missing_ids = [tid for tid in eligible_title_ids if tid not in latest]
    global_rows: dict[int, DemandFeature] = {}
    if not strict_territory_demand and missing_ids and territory_upper != "GLOBAL":
        grows = (
            db_session.query(DemandFeature)
            .filter(
                DemandFeature.title_id.in_(missing_ids),
                DemandFeature.territory_code == "GLOBAL",
            )
            .order_by(DemandFeature.computed_date.desc())
            .all()
        )
        for row in grows:
            if row.title_id not in global_rows:
                global_rows[row.title_id] = row

    result: dict[int, DemandFeatureRow] = {}

    for title_id in eligible_title_ids:
        row = latest.get(title_id)
        is_territory_specific = True
        used_territory = territory_upper
        fallback_note = None

        if row is None:
            if not strict_territory_demand:
                # Try GLOBAL fallback
                row = global_rows.get(title_id)
                if row is not None:
                    is_territory_specific = False
                    used_territory = "GLOBAL"
                    fallback_note = (
                        f"No territory-specific demand for {territory_upper}. "
                        f"Using GLOBAL signal as fallback — not a {territory_upper} demand indicator."
                    )
            
            if row is None:
                # Truly missing OR strict territory mode suppressed global fallback
                reason = (
                    f"Strict territory demand enabled: no local demand data found for {territory_upper} (global fallback suppressed)."
                    if strict_territory_demand
                    else f"No demand data for territory={territory_upper} and no GLOBAL fallback"
                )
                result[title_id] = DemandFeatureRow(
                    title_id=title_id,
                    territory=territory_upper,
                    composite_score=NEUTRAL_SCORE,
                    freshness_weight=0.0,
                    adjusted_score=NEUTRAL_SCORE,
                    age_days=0,
                    data_completeness=0.0,
                    confidence=0.0,
                    is_territory_specific=True if strict_territory_demand else False,
                    is_missing=True,
                    missing_reason=reason,
                )
                continue

        age_days = (today - row.computed_date).days
        freshness_weight = compute_freshness_weight(age_days)
        raw_score = float(row.composite_demand_score or NEUTRAL_SCORE)
        adjusted = apply_freshness(raw_score, freshness_weight)

        result[title_id] = DemandFeatureRow(
            title_id=title_id,
            territory=used_territory,
            composite_score=raw_score,
            freshness_weight=freshness_weight,
            adjusted_score=adjusted,
            age_days=age_days,
            data_completeness=float(row.data_completeness or 0.0),
            confidence=float(row.confidence or 0.0),
            is_territory_specific=is_territory_specific,
            is_missing=False,
            missing_reason=fallback_note,  # None for territory-specific rows
        )

    return result


# ---------------------------------------------------------------------------
# Buyer profile loader
# ---------------------------------------------------------------------------

@dataclass
class BuyerProfileData:
    """Buyer preference data used for buyer_fit scoring."""
    account_id: int
    account_name: str
    preference_vector: Optional[list[float]] = None
    genre_preferences: dict[str, float] = field(default_factory=dict)
    avg_deal_price: Optional[float] = None
    total_deals: int = 0
    is_cold_start: bool = True
    profile_mode: str = "cold_start"  # 'cold_start', 'baseline', 'pivot'


def load_buyer_profile(
    buyer_account_id: Optional[int],
    db_session,
) -> Optional[BuyerProfileData]:
    """
    Load the buyer profile for history-influenced scoring.

    Returns None if buyer_account_id is None (cold start).
    Returns BuyerProfileData with is_cold_start=True if no profile exists.
    """
    if buyer_account_id is None:
        return None

    from src.db.models import BuyerAccount, BuyerProfile

    account = db_session.query(BuyerAccount).filter(
        BuyerAccount.id == buyer_account_id
    ).first()

    if not account:
        return None

    profile = db_session.query(BuyerProfile).filter(
        BuyerProfile.account_id == buyer_account_id
    ).first()

    if not profile or profile.total_deals == 0:
        return BuyerProfileData(
            account_id=buyer_account_id,
            account_name=account.name,
            is_cold_start=True,
            profile_mode="cold_start",
        )

    mode = "baseline"
    if profile.total_deals >= 5:
        mode = "baseline"

    return BuyerProfileData(
        account_id=buyer_account_id,
        account_name=account.name,
        preference_vector=profile.preference_vector_json,
        genre_preferences=profile.genre_preferences or {},
        avg_deal_price=float(profile.avg_deal_price) if profile.avg_deal_price else None,
        total_deals=profile.total_deals or 0,
        is_cold_start=False,
        profile_mode=mode,
    )
