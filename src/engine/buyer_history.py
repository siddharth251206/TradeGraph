"""
Buyer History Data Access Layer — reads from real CRM deals table.

The CRM deals table is the source of truth for historical buyer behavior.
This module derives historical signals from real deal data:

  - Previously purchased genres
  - Languages
  - Territories / channels
  - Price / budget patterns
  - Purchase frequency and recency

IMPORTANT:
  - Historical preferences INFORM ranking but do NOT modify StructuredBrief.
  - Current brief always wins. (Enforced by pivot detection in buyer_intelligence.py)
  - If buyer has no history → cold start, neutral scoring.
  - We read from CRM deals (crm_db) only, not from the engine's own tables.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

import structlog

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Buyer history snapshot
# ---------------------------------------------------------------------------

@dataclass
class DealSummary:
    """A single deal from the CRM for buyer history."""
    deal_no: str
    deal_date: Optional[date]
    title: str
    territory: str
    channel: Optional[str]
    rights: Optional[str]
    language: Optional[str]
    total_amount: Optional[float]
    currency: Optional[str]
    rights_from: Optional[date]
    rights_to: Optional[date]
    exclusivity: Optional[str]


@dataclass
class BuyerHistory:
    """
    Derived historical signals from CRM deal data.

    Used by Stage 1 (Buyer Intelligence) for pivot detection
    and passed to Stage 5 (Recommendation Engine) for buyer_fit scoring.

    Does NOT modify StructuredBrief. Never overrides current intent.
    """
    buyer_name: str
    total_deals: int
    recent_deals: int               # deals in last 12 months
    first_deal_date: Optional[date]
    last_deal_date: Optional[date]

    # Content preferences derived from deal history
    preferred_genres: dict[str, float]          # genre → normalized frequency (0-1)
    preferred_languages: list[str]              # ordered by frequency
    preferred_territories: list[str]            # ISO codes, ordered by frequency
    preferred_channels: list[str]               # ordered by frequency
    preferred_rights_types: list[str]           # SVOD, LINEAR, etc.

    # Budget patterns
    avg_deal_amount_usd: Optional[float]
    min_deal_amount_usd: Optional[float]
    max_deal_amount_usd: Optional[float]
    typical_currency: Optional[str]

    # Titles previously purchased (for "similar buyer liked" signals)
    purchased_title_names: list[str] = field(default_factory=list)

    # Raw deals for full traceability
    deals: list[DealSummary] = field(default_factory=list)

    @property
    def is_cold_start(self) -> bool:
        return self.total_deals == 0

    @property
    def recency_weight(self) -> float:
        """0-1: how recently the buyer has been active (1 = very recent)."""
        if not self.last_deal_date:
            return 0.0
        days_since = (date.today() - self.last_deal_date).days
        if days_since <= 90:
            return 1.0
        if days_since <= 365:
            return 0.7
        if days_since <= 730:
            return 0.4
        return 0.2

    def to_scoring_dict(self) -> dict:
        """Convert to the dict format expected by Stage 5 buyer_fit scoring."""
        return {
            "preference_vector": None,  # Vector built separately if profile exists
            "genre_preferences": self.preferred_genres,
            "preferred_languages": self.preferred_languages,
            "preferred_territories": self.preferred_territories,
            "avg_deal_price": self.avg_deal_amount_usd,
        }


# ---------------------------------------------------------------------------
# CRM deal reader
# ---------------------------------------------------------------------------

# Currency to USD conversion (rough approximate — production would use live rates)
_CURRENCY_TO_USD = {
    "USD": 1.0,
    "AED": 0.27,
    "INR": 0.012,
    "GBP": 1.27,
    "EUR": 1.09,
    "SAR": 0.27,
    "QAR": 0.27,
    "KWD": 3.25,
    "BHD": 2.65,
    "EGP": 0.033,
    "NGN": 0.00064,
    "KES": 0.0077,
}

def _to_usd(amount: Optional[float], currency: Optional[str]) -> Optional[float]:
    if amount is None or currency is None:
        return None
    rate = _CURRENCY_TO_USD.get(str(currency).upper().strip(), None)
    if rate is None:
        return None
    return round(amount * rate, 2)


def load_buyer_history_from_crm(
    client_name: str,
    crm_db_session,
    lookback_months: int = 36,
    max_deals: int = 200,
) -> BuyerHistory:
    """
    Load buyer history from the real CRM deals table.

    Args:
        client_name: The client name as it appears in CRM 'Client' field.
        crm_db_session: SQLAlchemy session for the CRM database.
        lookback_months: How far back to look (default 3 years).
        max_deals: Maximum deals to load (cap for performance).

    Returns:
        BuyerHistory with derived signals. Returns cold_start if no deals found.

    CRM fields used:
        Deal No, Deal Date, Territory Name, Client, Channel Name,
        Title, Language Name, Total Amount, Currency,
        Rights From, Rights To, Rights, Exclusivity
    """
    from src.db.crm_models import CRMDeal  # noqa: F401 — imported here to avoid circular

    cutoff = date.today() - timedelta(days=lookback_months * 30)

    try:
        deals_raw = (
            crm_db_session.query(CRMDeal)
            .filter(
                CRMDeal.client.ilike(f"%{client_name}%"),
                CRMDeal.deal_date >= cutoff,
            )
            .order_by(CRMDeal.deal_date.desc())
            .limit(max_deals)
            .all()
        )
    except Exception as exc:
        logger.warning(
            "CRM deal query failed",
            client=client_name,
            error=str(exc),
        )
        deals_raw = []

    if not deals_raw:
        return BuyerHistory(
            buyer_name=client_name,
            total_deals=0,
            recent_deals=0,
            first_deal_date=None,
            last_deal_date=None,
            preferred_genres={},
            preferred_languages=[],
            preferred_territories=[],
            preferred_channels=[],
            preferred_rights_types=[],
            avg_deal_amount_usd=None,
            min_deal_amount_usd=None,
            max_deal_amount_usd=None,
            typical_currency=None,
        )

    deals: list[DealSummary] = []
    one_year_ago = date.today() - timedelta(days=365)

    for row in deals_raw:
        deals.append(DealSummary(
            deal_no=str(row.deal_no or ""),
            deal_date=row.deal_date,
            title=str(row.title or ""),
            territory=str(row.territory_name or ""),
            channel=str(row.channel_name or "") or None,
            rights=str(row.rights or "") or None,
            language=str(row.language_name or "") or None,
            total_amount=float(row.total_amount) if row.total_amount else None,
            currency=str(row.currency or "") or None,
            rights_from=row.rights_from,
            rights_to=row.rights_to,
            exclusivity=str(row.exclusivity or "") or None,
        ))

    # Derive signals
    one_year_ago = date.today() - timedelta(days=365)
    recent_deals = sum(1 for d in deals if d.deal_date and d.deal_date >= one_year_ago)

    # Territory frequency
    territory_counts: dict[str, int] = {}
    for d in deals:
        if d.territory:
            territory_counts[d.territory] = territory_counts.get(d.territory, 0) + 1

    # Channel/platform frequency
    channel_counts: dict[str, int] = {}
    for d in deals:
        if d.channel:
            channel_counts[d.channel] = channel_counts.get(d.channel, 0) + 1

    # Language frequency
    lang_counts: dict[str, int] = {}
    for d in deals:
        if d.language:
            lang_counts[d.language] = lang_counts.get(d.language, 0) + 1

    # Rights types
    rights_counts: dict[str, int] = {}
    for d in deals:
        if d.rights:
            # Rights field may contain comma-separated types
            for r in d.rights.split(","):
                r = r.strip().upper()
                if r:
                    rights_counts[r] = rights_counts.get(r, 0) + 1

    # Budget analysis (normalized to USD)
    usd_amounts = [
        _to_usd(d.total_amount, d.currency)
        for d in deals
        if d.total_amount is not None
    ]
    usd_amounts = [a for a in usd_amounts if a is not None]

    avg_amount = sum(usd_amounts) / len(usd_amounts) if usd_amounts else None
    min_amount = min(usd_amounts) if usd_amounts else None
    max_amount = max(usd_amounts) if usd_amounts else None

    currency_counts: dict[str, int] = {}
    for d in deals:
        if d.currency:
            currency_counts[d.currency] = currency_counts.get(d.currency, 0) + 1
    typical_currency = max(currency_counts, key=currency_counts.get) if currency_counts else None

    # Preferred genres: derived from title metadata lookups (rough keyword matching here)
    # In production, this would join with the titles table for actual genre data.
    # For now, we surface an empty dict with a note — do not invent genre data.
    preferred_genres: dict[str, float] = {}

    purchased_titles = list(dict.fromkeys(d.title for d in deals if d.title))[:50]

    dates = [d.deal_date for d in deals if d.deal_date]

    return BuyerHistory(
        buyer_name=client_name,
        total_deals=len(deals),
        recent_deals=recent_deals,
        first_deal_date=min(dates) if dates else None,
        last_deal_date=max(dates) if dates else None,
        preferred_genres=preferred_genres,
        preferred_languages=sorted(lang_counts, key=lang_counts.get, reverse=True)[:5],
        preferred_territories=sorted(territory_counts, key=territory_counts.get, reverse=True)[:10],
        preferred_channels=sorted(channel_counts, key=channel_counts.get, reverse=True)[:5],
        preferred_rights_types=sorted(rights_counts, key=rights_counts.get, reverse=True)[:5],
        avg_deal_amount_usd=avg_amount,
        min_deal_amount_usd=min_amount,
        max_deal_amount_usd=max_amount,
        typical_currency=typical_currency,
        purchased_title_names=purchased_titles,
        deals=deals,
    )


def load_buyer_history_from_engine_db(
    buyer_account_id: int,
    db_session,
) -> Optional[BuyerHistory]:
    """
    Load buyer history from the engine's own buyer_accounts + buyer_profiles tables.

    Used as fast-path when buyer profile has already been materialized.
    Returns None if no profile exists.
    """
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
        return BuyerHistory(
            buyer_name=account.name,
            total_deals=0,
            recent_deals=0,
            first_deal_date=None,
            last_deal_date=profile.last_deal_date if profile else None,
            preferred_genres={},
            preferred_languages=[],
            preferred_territories=list(account.primary_territories or []),
            preferred_channels=list(account.primary_platforms or []),
            preferred_rights_types=[],
            avg_deal_amount_usd=float(profile.avg_deal_price) if profile and profile.avg_deal_price else None,
            min_deal_amount_usd=None,
            max_deal_amount_usd=None,
            typical_currency=profile.avg_deal_currency if profile else None,
        )

    return BuyerHistory(
        buyer_name=account.name,
        total_deals=profile.total_deals or 0,
        recent_deals=0,
        first_deal_date=None,
        last_deal_date=profile.last_deal_date,
        preferred_genres=profile.genre_preferences or {},
        preferred_languages=[],
        preferred_territories=list(account.primary_territories or []),
        preferred_channels=list(account.primary_platforms or []),
        preferred_rights_types=[],
        avg_deal_amount_usd=float(profile.avg_deal_price) if profile.avg_deal_price else None,
        min_deal_amount_usd=None,
        max_deal_amount_usd=None,
        typical_currency=profile.avg_deal_currency,
    )
