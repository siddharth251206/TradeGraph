"""
Rights Intelligence Service (Stage 2).

This module is responsible for:
  1. CRM Contract Sync — reading contracts from CRM and materializing rights_records
  2. Rights Resolution — deterministic evaluation of each title against a brief
  3. Eligible Universe — the set of title_ids that can legally be licensed

CORRECTNESS RULES:
  - Unknown or ambiguous rights FAIL CLOSED (title excluded, reason recorded)
  - Absence of a rights record = unavailable
  - Expired rights = unavailable
  - Future rights = unavailable (unless brief window overlaps)
  - SOLD = unavailable
  - HELD = unavailable (conservative)
  - Cancelled/inactive contracts = unavailable
  - If CRM has no record for (territory, platform) = unavailable

TRACEABILITY:
  - Every exclusion reason is recorded in RightsEvaluationLog
  - Source CRM contract is traceable from every rights_record
"""

from __future__ import annotations

import json
import time
import uuid as uuid_module
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional

import structlog

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Resolution states
# ---------------------------------------------------------------------------

class ResolutionState(str, Enum):
    AVAILABLE = "AVAILABLE"        # Can be licensed per brief requirements
    ALREADY_OWNED = "ALREADY_OWNED"    # Already owned/booked by the current buyer
    SOLD = "SOLD"                  # Already licensed to another party
    HELD = "HELD"                  # On hold — conservative exclusion
    EXPIRED = "EXPIRED"            # Rights window has passed
    FUTURE = "FUTURE"              # Rights window hasn't started yet
    WRONG_TERRITORY = "WRONG_TERRITORY"
    WRONG_PLATFORM = "WRONG_PLATFORM"
    WRONG_RIGHTS_TYPE = "WRONG_RIGHTS_TYPE"
    WINDOW_MISMATCH = "WINDOW_MISMATCH"
    EXCLUSIVE_CONFLICT = "EXCLUSIVE_CONFLICT"
    INACTIVE_CONTRACT = "INACTIVE_CONTRACT"
    EPISODE_MISMATCH = "EPISODE_MISMATCH"
    RESTRICTED = "RESTRICTED"
    NO_RIGHTS = "NO_RIGHTS"        # No CRM contract exists at all
    AMBIGUOUS = "AMBIGUOUS"        # Multiple contradictory records — fail closed
    UNVERIFIED_DISCOVERY = "UNVERIFIED_DISCOVERY" # Discovery mode, territory/platform omitted


# ---------------------------------------------------------------------------
# Rights evaluation result
# ---------------------------------------------------------------------------

@dataclass
class RightsEvaluation:
    """Result of evaluating one title against a buyer brief."""
    title_id: int
    title_name: str
    resolution_state: ResolutionState
    resolution_reason: str
    crm_contract_no: Optional[str] = None
    rights_record_id: Optional[int] = None
    rights_data_version: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    rights_timing_status: Optional[str] = None
    rights_display_status: Optional[str] = None
    rights_display_detail: Optional[str] = None
    exclusivity: Optional[str] = None
    data_type: Optional[str] = None
    is_eligible_with_future: bool = False
    rights_expiry_date: Optional[object] = None  # Using object for date
    rights_available_from: Optional[object] = None
    days_until_expiry: Optional[int] = None
    days_until_available: Optional[int] = None
    buyer_licensee: Optional[str] = None
    source_rights_id: Optional[str] = None
    holdback_days: Optional[int] = None
    rights_language: Optional[str] = None  # Language of the resolved rights unit
    rights_availability_id: Optional[int] = None  # RightsAvailability PK for the resolved record

    # Iteration 3: Rights availability window from RightsAvailability table
    avail_window_start: Optional[date] = None  # RightsAvailability.available_from
    avail_window_end: Optional[date] = None  # RightsAvailability.available_until

    @property
    def is_eligible(self) -> bool:
        return self.resolution_state in (ResolutionState.AVAILABLE, ResolutionState.UNVERIFIED_DISCOVERY) or \
               (self.resolution_state == ResolutionState.FUTURE and self.is_eligible_with_future)


# ---------------------------------------------------------------------------
# Eligible Universe result
# ---------------------------------------------------------------------------

@dataclass
class EligibleUniverse:
    """Output of the Rights Intelligence stage."""
    eligible_title_ids: list[int]
    evaluations: list[RightsEvaluation]
    rights_data_version: Optional[str]
    territory: str
    platform: Optional[str]
    eval_time: datetime = field(default_factory=datetime.utcnow)

    @property
    def total_evaluated(self) -> int:
        return len(self.evaluations)

    @property
    def total_eligible(self) -> int:
        return len(self.eligible_title_ids)

    @property
    def total_excluded(self) -> int:
        return self.total_evaluated - self.total_eligible

    def exclusion_summary(self) -> dict[str, int]:
        summary: dict[str, int] = {}
        for ev in self.evaluations:
            if not ev.is_eligible:
                key = ev.resolution_state.value
                summary[key] = summary.get(key, 0) + 1
        return summary


# ---------------------------------------------------------------------------
# Rights Resolution Rules (deterministic)
# ---------------------------------------------------------------------------

def _get_unit_window_start(r) -> Optional[date]:
    val = getattr(r, 'unit_window_start', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'valid_from', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'window_start', None)
    return val if isinstance(val, date) else None


def _get_unit_window_end(r) -> Optional[date]:
    val = getattr(r, 'unit_window_end', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'valid_to', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'window_end', None)
    return val if isinstance(val, date) else None


def _get_avail_window_start(r) -> Optional[date]:
    val = getattr(r, 'avail_window_start', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'available_from', None)
    return val if isinstance(val, date) else None


def _get_avail_window_end(r) -> Optional[date]:
    val = getattr(r, 'avail_window_end', None)
    if val is None or not isinstance(val, date):
        val = getattr(r, 'available_until', None)
    return val if isinstance(val, date) else None


def _resolve_rights_inner(
    title_id: int,
    title_name: str,
    territory: str,
    platform: Optional[str],
    rights_type_requested: Optional[str],
    window_start_requested: Optional[date],
    window_end_requested: Optional[date],
    episode_from_requested: Optional[int],
    episode_to_requested: Optional[int],
    rights_records: list,  # list of RightsRecord ORM objects
    rights_data_version: Optional[str],
    eval_date: Optional[date] = None,
    future_availability_ok: bool = False,
    expiry_soon_days: int = 0,
    buyer_name_requested: Optional[str] = None,
) -> RightsEvaluation:
    """
    Deterministically resolve rights for a title against brief requirements.

    Rules applied in this order:
    1. No records → NO_RIGHTS
    2. All records are inactive/cancelled → INACTIVE_CONTRACT
    3. Multiple active records with contradictory states → AMBIGUOUS
    4. Territory mismatch (should not happen if queried correctly, defensive)
    5. Platform/rights type mismatch
    6. Window checks: expired, future, mismatch
    7. Episode range checks
    8. Contract status: SOLD, HELD
    9. Exclusivity conflict
    10. Restriction check
    11. AVAILABLE
    """
    today = eval_date or date.today()

    # Rule 1: No rights records at all
    if not rights_records:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.NO_RIGHTS,
            resolution_reason="No CRM contract found for this title in the requested territory/platform",
            rights_data_version=rights_data_version,
        )

    # Rule 2: All records inactive/cancelled
    inactive_statuses = {"expired", "cancelled", "inactive", "terminated"}
    active_records = [r for r in rights_records if r.status not in inactive_statuses]

    if not active_records:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.INACTIVE_CONTRACT,
            resolution_reason=(
                f"All {len(rights_records)} CRM contract(s) for this title are inactive/expired "
                f"(statuses: {set(r.status for r in rights_records)})"
            ),
            crm_contract_no=rights_records[0].crm_contract_no if rights_records else None,
            rights_data_version=rights_data_version,
        )

    # Rule 3: If multiple active records AND they have contradictory states → AMBIGUOUS
    active_statuses = {r.status for r in active_records}
    if "available" in active_statuses and "sold" in active_statuses:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.AMBIGUOUS,
            resolution_reason=(
                f"Contradictory rights states found: {active_statuses}. "
                "Failing closed until CRM is reconciled."
            ),
            crm_contract_no=active_records[0].crm_contract_no,
            rights_data_version=rights_data_version,
        )

    # Work with best candidate (prefer 'available', then by window)
    # Sort: available first, then widest window
    def record_sort_key(r):
        status_order = {"available": 0, "held": 1, "sold": 2, "expired": 3}
        dt = getattr(r, 'data_type', '')
        dt_order = 0 if dt == "Confirmed - Public" else (2 if dt == "Mock/Development" else 1)
        u_start = _get_unit_window_start(r)
        u_end = _get_unit_window_end(r)
        days = (u_end - u_start).days if u_start and u_end else 0
        return (
            status_order.get(r.status, 99),
            # Prefer wider windows (unit window)
            -days,
            # Data type precedence (real > unknown > mock)
            dt_order
        )

    active_records_sorted = sorted(active_records, key=record_sort_key)
    best = active_records_sorted[0]

    # Compute effective availability window combining RightsUnit + RightsAvailability
    # Both windows must be satisfied: effective_start is max(), effective_end is min()
    unit_start = _get_unit_window_start(best)
    unit_end = _get_unit_window_end(best)
    avail_start = _get_avail_window_start(best)
    avail_end = _get_avail_window_end(best)

    effective_start = unit_start
    if avail_start:
        if effective_start is None or avail_start > effective_start:
            effective_start = avail_start

    effective_end = unit_end
    if avail_end:
        if effective_end is None or avail_end < effective_end:
            effective_end = avail_end

    from src.engine.rights_domain import compute_rights_timing, RightsTimingStatus
    timing_res = compute_rights_timing(
        title_id=title_id,
        title_name=title_name,
        record_status=best.status,
        window_start=effective_start,
        window_end=effective_end,
        reference_date=today,
        expiry_soon_days=expiry_soon_days,
        rights_record_id=best.id,
    )

    # Rule 5: SOLD
    if best.status == "sold":
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.SOLD,
            resolution_reason=f"Rights are SOLD per contract {best.crm_contract_no}",
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
            rights_data_version=rights_data_version,
        )

    # Rule 6: HELD
    if best.status in ("held", "on_hold", "blocked", "reserved", "booked"):
        is_owned_by_current = False
        desc_deal = None
        if buyer_name_requested:
            bn = buyer_name_requested.replace(" ", "").upper()
            if hasattr(best, 'reserved_for_deal_id') and best.reserved_for_deal_id and bn in best.reserved_for_deal_id:
                is_owned_by_current = True
                desc_deal = best.reserved_for_deal_id
            elif hasattr(best, 'booked_for_deal_id') and best.booked_for_deal_id and bn in best.booked_for_deal_id:
                is_owned_by_current = True
                desc_deal = best.booked_for_deal_id
            elif hasattr(best, 'buyer_licensee') and best.buyer_licensee and buyer_name_requested.lower() in best.buyer_licensee.lower():
                is_owned_by_current = True
                desc_deal = best.buyer_licensee

        if is_owned_by_current:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.ALREADY_OWNED,
                resolution_reason=f"Rights are already {best.status.upper()} for YOU (Deal: {desc_deal})",
                crm_contract_no=best.crm_contract_no,
                price=getattr(best, 'price', None),
                currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
                rights_availability_id=getattr(best, 'avail_id', None),
                exclusivity=getattr(best, 'exclusivity', None),
                rights_display_status="ALREADY_OWNED",
                rights_display_detail=f"Reserved for {buyer_name_requested}",
                rights_data_version=rights_data_version,
            )

        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.HELD,
            resolution_reason=f"Rights are {best.status.upper()} per contract {best.crm_contract_no}",
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
            rights_data_version=rights_data_version,
        )

    # Check if rights are expiring soon (while still active)
    if effective_end and effective_end >= today and expiry_soon_days > 0:
        if (effective_end - today).days <= expiry_soon_days:
            # Note: There's no EXPIRING_SOON ResolutionState right now, it returns AVAILABLE
            # but we could augment the reason. We just leave it as AVAILABLE for now as requested
            pass

    if effective_end and effective_end < today:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.EXPIRED,
            resolution_reason=(
                f"Rights window expired on {effective_end} "
                f"(contract {best.crm_contract_no})"
            ),
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
            rights_data_version=rights_data_version,
        )

    if effective_start and effective_start > today:
        # Future rights — check if brief window overlaps
        if window_start_requested is None or window_start_requested < effective_start:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.FUTURE,
                resolution_reason=(
                    f"Rights don't start until {effective_start} "
                    f"(requested from {window_start_requested}, contract {best.crm_contract_no})"
                ),
                crm_contract_no=best.crm_contract_no,
                price=getattr(best, 'price', None),
                currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
                rights_data_version=rights_data_version,
                is_eligible_with_future=future_availability_ok,
                data_type=getattr(best, 'data_type', None),
            )

    # Window overlap check if both sides have full windows
    if window_start_requested and window_end_requested and effective_start and effective_end:
        # Brief window must be fully within (or equal to) rights window
        if window_start_requested < effective_start or window_end_requested > effective_end:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.WINDOW_MISMATCH,
                resolution_reason=(
                    f"Requested window {window_start_requested}–{window_end_requested} "
                    f"is not covered by rights window {effective_start}–{effective_end} "
                    f"(contract {best.crm_contract_no})"
                ),
                crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
                rights_data_version=rights_data_version,
            )

    # Rule 8: Episode range check (for series)
    if episode_from_requested is not None and episode_to_requested is not None:
        if best.from_episode is not None and best.to_episode is not None:
            if (episode_from_requested < best.from_episode
                    or episode_to_requested > best.to_episode):
                return RightsEvaluation(
                    title_id=title_id,
                    title_name=title_name,
                    resolution_state=ResolutionState.EPISODE_MISMATCH,
                    resolution_reason=(
                        f"Requested episodes {episode_from_requested}–{episode_to_requested} "
                        f"not covered by contract {best.crm_contract_no} "
                        f"(episodes {best.from_episode}–{best.to_episode})"
                    ),
                    crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
                    rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
                    rights_data_version=rights_data_version,
                )

    # Rule 9: Restriction check
    if best.restriction and best.restriction.strip():
        # Log restriction but don't fail closed — restrictions are informational
        # unless they explicitly say "not available" or "prohibited"
        restriction_lower = best.restriction.lower()
        blocking_keywords = ["not available", "prohibited", "blocked", "not permitted", "restricted"]
        if any(kw in restriction_lower for kw in blocking_keywords):
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.RESTRICTED,
                resolution_reason=(
                    f"Restriction on contract {best.crm_contract_no}: {best.restriction}"
                ),
                crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
            exclusivity=getattr(best, 'exclusivity', None),
            rights_display_status=timing_res.display_status,
            rights_display_detail=timing_res.display_detail,
                rights_data_version=rights_data_version,
            )


    # Compute timing status (enum values are the single source of truth; consumers
    # in pipeline.py/explainer.py compare against RightsTimingStatus.*.value)
    timing_status = RightsTimingStatus.UNKNOWN.value
    if effective_end:
        timing_status = RightsTimingStatus.AVAILABLE_NOW.value
        if expiry_soon_days > 0 and effective_end >= today and (effective_end - today).days <= expiry_soon_days:
            timing_status = RightsTimingStatus.EXPIRING_SOON.value
    elif effective_start and effective_start <= today:
        timing_status = RightsTimingStatus.AVAILABLE_NOW.value
    # All checks passed → AVAILABLE
    return RightsEvaluation(
        title_id=title_id,
        title_name=title_name,
        resolution_state=ResolutionState.AVAILABLE,
        resolution_reason=(
            f"Rights confirmed via contract {best.crm_contract_no} "
            f"(window: {effective_start}–{effective_end}, "
            f"exclusivity: {best.exclusivity or 'not specified'})"
        ),
        crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
        rights_record_id=best.id,
            rights_availability_id=getattr(best, 'avail_id', None),
        exclusivity=getattr(best, 'exclusivity', None),
        rights_display_status=timing_res.display_status,
        rights_display_detail=timing_res.display_detail,
        rights_data_version=rights_data_version,
        data_type=getattr(best, 'data_type', None),
        rights_timing_status=timing_status,
    )


# ---------------------------------------------------------------------------
# Rights Intelligence Service
# ---------------------------------------------------------------------------


def resolve_rights(
    title_id: int,
    title_name: str,
    territory: str,
    platform: Optional[str],
    rights_type_requested: Optional[str],
    window_start_requested: Optional[date],
    window_end_requested: Optional[date],
    episode_from_requested: Optional[int],
    episode_to_requested: Optional[int],
    rights_records: list,
    rights_data_version: Optional[str],
    eval_date: Optional[date] = None,
    future_availability_ok: bool = False,
    expiry_soon_days: int = 0,
    buyer_name_requested: Optional[str] = None,
) -> RightsEvaluation:
    ev = _resolve_rights_inner(
        title_id=title_id,
        title_name=title_name,
        territory=territory,
        platform=platform,
        rights_type_requested=rights_type_requested,
        window_start_requested=window_start_requested,
        window_end_requested=window_end_requested,
        episode_from_requested=episode_from_requested,
        episode_to_requested=episode_to_requested,
        rights_records=rights_records,
        rights_data_version=rights_data_version,
        eval_date=eval_date,
        future_availability_ok=future_availability_ok,
        expiry_soon_days=expiry_soon_days,
        buyer_name_requested=buyer_name_requested,
    )
    
    # Try to find the best record matching the returned contract number if possible, or just look through records
    best = None
    for r in rights_records:
        if ev.rights_record_id and r.id == ev.rights_record_id:
            best = r
            break
            
    if best:
        ev.buyer_licensee = getattr(best, 'buyer_licensee', None)
        ev.source_rights_id = getattr(best, 'source_rights_id', None)
        ev.data_type = getattr(best, 'data_type', None)
        ev.holdback_days = getattr(best, 'holdback_days', None)
        ev.rights_language = getattr(best, 'language', None)
        unit_start = _get_unit_window_start(best)
        unit_end = _get_unit_window_end(best)
        avail_start = _get_avail_window_start(best)
        avail_end = _get_avail_window_end(best)

        effective_start = unit_start
        if avail_start:
            if effective_start is None or avail_start > effective_start:
                effective_start = avail_start

        effective_end = unit_end
        if avail_end:
            if effective_end is None or avail_end < effective_end:
                effective_end = avail_end

        ev.rights_expiry_date = effective_end
        ev.rights_available_from = effective_start

        # Iteration 3: Rights availability window from RightsAvailability
        ev.avail_window_start = avail_start
        ev.avail_window_end = avail_end

        today = eval_date or date.today()
        if effective_end and effective_end >= today:
            ev.days_until_expiry = (effective_end - today).days
        if effective_start and effective_start > today:
            ev.days_until_available = (effective_start - today).days

    if not ev.rights_timing_status:
        ev.rights_timing_status = ev.resolution_state.value


    return ev

class RightsIntelligenceService:

    """
    Stage 2: Rights Intelligence.

    Evaluates every title in the catalog against a StructuredBrief
    and returns only the legally eligible title IDs.

    Uses the engine's rights_records table (synced from CRM) as source of truth.
    Does NOT use Redis bitmaps for the correctness path — bitmaps are
    performance optimization only. If Redis is unavailable, this service
    still evaluates correctly using PostgreSQL.
    """

    def __init__(self, engine_session, rights_data_version: Optional[str] = None, expiry_soon_days: int = 0):
        self._db = engine_session
        self._version = rights_data_version
        self._expiry_soon_days = expiry_soon_days

    def evaluate(self, brief, all_title_ids: list[int]) -> EligibleUniverse:
        """
        Evaluate all titles against the brief and return the eligible universe.

        Args:
            brief: StructuredBrief instance
            all_title_ids: All title IDs in the catalog to evaluate

        Returns:
            EligibleUniverse with eligible IDs and full audit trail
        """
        from src.db.models import RightsUnit, RightsAvailability, Title, Territory, RightsTypeLookup

        # Resolve territory
        territory = brief.territory.upper() if brief.territory else None
        platform_code = brief.platform.upper() if brief.platform else None
        exclusivity_req = getattr(brief, 'exclusivity', None)

        # Load all titles metadata (for names)
        from src.db.models import Title
        # Optimize extraction: only fetch required fields, not the heavy embedding_json
        titles_by_id: dict[int, dict] = {
            row.id: {"crm_title_name": row.crm_title_name, "title": row.title}
            for row in self._db.query(Title.id, Title.crm_title_name, Title.title).filter(Title.id.in_(all_title_ids)).all()
        }

        if not territory:
            logger.info("Missing territory in brief, entering discovery mode")
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid]["crm_title_name"] if tid in titles_by_id and titles_by_id[tid]["crm_title_name"] else "",
                    resolution_state=ResolutionState.UNVERIFIED_DISCOVERY,
                    resolution_reason="UNVERIFIED: Discovery mode (no territory provided).",
                    rights_data_version=self._version,
                )
                for tid in all_title_ids
            ]
            return EligibleUniverse(
                eligible_title_ids=all_title_ids,
                evaluations=evaluations,
                rights_data_version=self._version,
                territory="UNKNOWN",
                platform=platform_code,
            )

        terr_obj = self._db.query(Territory).filter(Territory.code == territory).first()
        if not terr_obj:
            logger.warning("Unknown territory in brief", territory=territory)
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid]["crm_title_name"] if tid in titles_by_id and titles_by_id[tid]["crm_title_name"] else "",
                    resolution_state=ResolutionState.WRONG_TERRITORY,
                    resolution_reason=f"Territory '{territory}' not found in our territory catalog",
                    rights_data_version=self._version,
                )
                for tid in all_title_ids
            ]
            return EligibleUniverse(
                eligible_title_ids=[],
                evaluations=evaluations,
                rights_data_version=self._version,
                territory=territory,
                platform=platform_code,
            )

        rights_type_obj = None
        if platform_code and platform_code != "ALL":
            rights_type_obj = self._db.query(RightsTypeLookup).filter(RightsTypeLookup.code == platform_code).first()
            if not rights_type_obj:
                logger.warning("Unknown rights type in brief", platform=platform_code)
                evaluations = [
                    RightsEvaluation(
                        title_id=tid,
                        title_name=titles_by_id[tid]["crm_title_name"] if tid in titles_by_id and titles_by_id[tid]["crm_title_name"] else "",
                        resolution_state=ResolutionState.WRONG_PLATFORM,
                        resolution_reason=f"Rights type '{platform_code}' not found in our catalog",
                        rights_data_version=self._version,
                    )
                    for tid in all_title_ids
                ]
                return EligibleUniverse(
                    eligible_title_ids=[],
                    evaluations=evaluations,
                    rights_data_version=self._version,
                    territory=territory,
                    platform=platform_code,
                )

        # Load all rights units + availability

        query = self._db.query(RightsUnit, RightsAvailability).outerjoin(
            RightsAvailability, RightsUnit.id == RightsAvailability.rights_id
        ).filter(
            RightsUnit.title_id.in_(all_title_ids),
            RightsUnit.territory_id == terr_obj.id,
        )

        if rights_type_obj:
            query = query.filter(RightsUnit.rights_type_id == rights_type_obj.id)

        from src.engine.brief import ExclusivityType
        if exclusivity_req == ExclusivityType.EXCLUSIVE:
            query = query.filter(RightsUnit.exclusivity == True)

        all_records = query.all()

        # Group records by title_id
        class RightsProxy:
            def __init__(self, unit, avail):
                self.id = unit.id
                self.title_id = unit.title_id
                self.status = avail.availability_status if avail else "available"
                self.crm_contract_no = unit.contract_id
                # RightsUnit window = license grant from contract
                self.unit_window_start = unit.valid_from
                self.unit_window_end = unit.valid_to
                # RightsAvailability window = actual claim/availability claim
                self.avail_window_start = getattr(avail, 'available_from', None) if avail else None
                self.avail_window_end = getattr(avail, 'available_until', None) if avail else None
                self.from_episode = getattr(unit, 'from_episode', None)
                self.to_episode = getattr(unit, 'to_episode', None)
                self.restriction = getattr(avail, 'blocked_reason', None) if avail else None
                self.exclusivity = unit.exclusivity
                self.price = getattr(unit, 'price', None)
                self.total_amount = getattr(unit, 'price', None)
                self.currency = getattr(unit, 'currency', None)
                self.data_type = getattr(unit, 'data_type', None)
                self.buyer_licensee = getattr(unit, 'buyer_licensee', None)
                self.source_rights_id = getattr(unit, 'source_rights_id', None)
                self.holdback_days = getattr(unit, 'holdback_days', None)
                self.language = getattr(unit, 'language', None)
                self.avail_id = avail.id if avail else None  # RightsAvailability PK
                self.reserved_for_deal_id = getattr(avail, 'reserved_for_deal_id', None) if avail else None
                self.booked_for_deal_id = getattr(avail, 'booked_for_deal_id', None) if avail else None

        records_by_title: dict[int, list] = {}
        for unit, avail in all_records:
            records_by_title.setdefault(unit.title_id, []).append(RightsProxy(unit, avail))

        # Evaluate each title
        evaluations: list[RightsEvaluation] = []
        for title_id in all_title_ids:
            title_dict = titles_by_id.get(title_id)
            title_name = title_dict["title"] if title_dict and title_dict.get("title") else f"Title#{title_id}"
            title_records = records_by_title.get(title_id, [])

            evaluation = resolve_rights(
                title_id=title_id,
                title_name=title_name,
                territory=territory,
                platform=platform_code,
                rights_type_requested=brief.platform,
                window_start_requested=brief.rights_start,
                window_end_requested=brief.rights_end,
                episode_from_requested=getattr(brief, 'episode_from', None),
                episode_to_requested=getattr(brief, 'episode_to', None),
                rights_records=title_records,
                rights_data_version=self._version,
                future_availability_ok=getattr(brief, 'future_availability_ok', False),
                expiry_soon_days=self._expiry_soon_days,
                buyer_name_requested=getattr(brief, 'buyer_name', None),
            )
            evaluations.append(evaluation)

        eligible_ids = [ev.title_id for ev in evaluations if ev.is_eligible]

        logger.info(
            "Rights evaluation complete",
            territory=territory,
            platform=platform_code,
            total_evaluated=len(evaluations),
            total_eligible=len(eligible_ids),
            total_excluded=len(evaluations) - len(eligible_ids),
        )

        return EligibleUniverse(
            eligible_title_ids=eligible_ids,
            evaluations=evaluations,
            rights_data_version=self._version,
            territory=territory,
            platform=platform_code,
        )

    def write_audit_log(
        self,
        universe: EligibleUniverse,
        db_session,
        request_id=None,
    ) -> None:
        """Write the evaluation audit log to PostgreSQL."""
        from src.db.models import RightsEvaluationLog

        rows = []
        for ev in universe.evaluations:
            rows.append(RightsEvaluationLog(
                request_id=request_id,
                eval_time=universe.eval_time,
                territory_code=universe.territory,
                platform_code=universe.platform,
                title_id=ev.title_id,
                title_name=ev.title_name,
                crm_contract_no=ev.crm_contract_no,
                resolution_state=ev.resolution_state.value,
                resolution_reason=ev.resolution_reason,
                rights_data_version=ev.rights_data_version,
                rights_record_id=ev.rights_record_id,
            ))

        db_session.bulk_save_objects(rows)
        db_session.commit()
