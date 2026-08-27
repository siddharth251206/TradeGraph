"""
Rights Domain Layer — deterministic rights status and timing calculations.

This module provides pure functions for rights state determination.
All functions accept an injectable reference_date for testability.

RULES:
  - No datetime.now() calls — all timing uses the injected reference_date
  - No fabricated dates or states
  - Unknown data → UNKNOWN state (never silently assumed available)
  - Every status determination is traceable to source data

States:
  AVAILABLE_NOW    — rights window covers reference_date, status is available
  EXPIRING_SOON    — AVAILABLE_NOW but window_end is within expiry_soon_days
  FUTURE           — rights window starts after reference_date
  EXPIRED          — rights window ended before reference_date
  UNAVAILABLE      — status is sold/held/terminated/reserved
  UNKNOWN          — insufficient data to determine (no dates, ambiguous status)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from typing import Optional


class RightsTimingStatus(str, Enum):
    """Deterministic rights timing states.

    These are the canonical states the rights domain layer produces.
    They map onto but are distinct from ResolutionState in rights_intelligence.py:
    - ResolutionState is the raw sync-time state from CRM data
    - RightsTimingStatus is the query-time state computed against a reference date
    """
    AVAILABLE_NOW = "AVAILABLE_NOW"
    EXPIRING_SOON = "EXPIRING_SOON"
    FUTURE = "FUTURE"
    EXPIRED = "EXPIRED"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


@dataclass
class RightsTimingResult:
    """Result of a rights timing query for one title.

    Contains the timing status plus the factual evidence that produced it.
    Every date field comes directly from the database — never fabricated.
    """
    title_id: int
    title_name: str
    status: RightsTimingStatus
    reason: str

    # Factual evidence from the rights record (NULL if not available in source)
    window_start: Optional[date] = None
    window_end: Optional[date] = None
    days_until_expiry: Optional[int] = None
    days_until_available: Optional[int] = None

    # Source provenance
    rights_record_id: Optional[int] = None
    source_rights_id: Optional[str] = None
    crm_contract_no: Optional[str] = None
    data_type: Optional[str] = None  # 'Confirmed - Public' / 'Estimated - Industry Benchmark'
    exclusivity: Optional[str] = None
    buyer_licensee: Optional[str] = None

    # Display strings for seller UI (factual, never fabricated)
    display_status: str = ""
    display_detail: str = ""

    @property
    def is_eligible(self) -> bool:
        """Whether this title should be included in the eligible universe."""
        return self.status in (
            RightsTimingStatus.AVAILABLE_NOW,
            RightsTimingStatus.EXPIRING_SOON,
        )

    @property
    def is_eligible_future(self) -> bool:
        """Whether this title is eligible when future_availability_ok=True."""
        return self.is_eligible or self.status == RightsTimingStatus.FUTURE

    @property
    def is_expiring_soon(self) -> bool:
        return self.status == RightsTimingStatus.EXPIRING_SOON


def compute_rights_timing(
    title_id: int,
    title_name: str,
    record_status: str,
    window_start: Optional[date],
    window_end: Optional[date],
    reference_date: date,
    expiry_soon_days: int = 90,
    # Source provenance fields
    rights_record_id: Optional[int] = None,
    source_rights_id: Optional[str] = None,
    crm_contract_no: Optional[str] = None,
    data_type: Optional[str] = None,
    exclusivity: Optional[str] = None,
    buyer_licensee: Optional[str] = None,
) -> RightsTimingResult:
    """
    Compute the rights timing status for a single title.

    This is a PURE FUNCTION with no side effects.
    All timing calculations use the injected reference_date.

    Args:
        title_id: Internal title ID
        title_name: Display title name
        record_status: Raw status from rights_records ('available', 'sold', etc.)
        window_start: Rights window start date (may be None)
        window_end: Rights window end date (may be None)
        reference_date: The date to evaluate against (injected, not datetime.now())
        expiry_soon_days: Threshold for "expiring soon" (configurable)
        Other args: Provenance fields passed through for traceability

    Returns:
        RightsTimingResult with deterministic status and factual evidence
    """
    base = dict(
        title_id=title_id,
        title_name=title_name,
        window_start=window_start,
        window_end=window_end,
        rights_record_id=rights_record_id,
        source_rights_id=source_rights_id,
        crm_contract_no=crm_contract_no,
        data_type=data_type,
        exclusivity=exclusivity,
        buyer_licensee=buyer_licensee,
    )

    # --- Check non-available statuses first ---
    unavailable_statuses = {"sold", "held", "terminated", "on_hold", "reserved", "booked", "blocked"}
    if record_status in unavailable_statuses:
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.UNAVAILABLE,
            reason=f"Rights status is '{record_status}'",
            display_status="Unavailable",
            display_detail=f"Rights are currently {record_status}.",
        )

    expired_statuses = {"expired"}
    if record_status in expired_statuses:
        detail = "Rights have expired."
        if window_end:
            detail = f"Rights expired on {window_end.isoformat()}."
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.EXPIRED,
            reason=f"Rights status is 'expired'",
            display_status="Expired",
            display_detail=detail,
        )

    # --- For 'available' status, check window dates ---
    if record_status != "available":
        # Unknown/unrecognized status → UNKNOWN
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.UNKNOWN,
            reason=f"Unrecognized rights status: '{record_status}'",
            display_status="Unknown",
            display_detail="Rights status could not be determined from the available data.",
        )

    # Status is 'available' — now check window dates
    # Case 1: No window dates at all → UNKNOWN timing, but grant is on record
    if window_start is None and window_end is None:
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.UNKNOWN,
            reason="Rights grant on record but no window dates in source data",
            display_status="Available (dates unverified)",
            display_detail="Rights grant on record. Temporal availability could not be verified — no start/end dates in source data.",
        )

    # Case 2: Has window_end but it's in the past → EXPIRED
    if window_end is not None and window_end < reference_date:
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.EXPIRED,
            reason=f"Rights window ended on {window_end.isoformat()}",
            days_until_expiry=0,
            display_status="Expired",
            display_detail=f"Rights expired on {window_end.isoformat()}.",
        )

    # Case 3: Has window_start in the future → FUTURE
    if window_start is not None and window_start > reference_date:
        days_until = (window_start - reference_date).days
        return RightsTimingResult(
            **base,
            status=RightsTimingStatus.FUTURE,
            reason=f"Rights window starts on {window_start.isoformat()} ({days_until} days from reference date)",
            days_until_available=days_until,
            display_status=f"Available from {window_start.isoformat()}",
            display_detail=f"Rights become available on {window_start.isoformat()} ({days_until} days).",
        )

    # Case 4: Window covers reference_date → AVAILABLE_NOW or EXPIRING_SOON
    days_until_expiry = None
    if window_end is not None:
        days_until_expiry = (window_end - reference_date).days

        if days_until_expiry <= expiry_soon_days:
            return RightsTimingResult(
                **base,
                status=RightsTimingStatus.EXPIRING_SOON,
                reason=f"Rights expire on {window_end.isoformat()} ({days_until_expiry} days, within {expiry_soon_days}-day threshold)",
                days_until_expiry=days_until_expiry,
                display_status=f"Expiring soon ({window_end.isoformat()})",
                display_detail=f"Rights expire in {days_until_expiry} days on {window_end.isoformat()}.",
            )

    # Available now (either no expiry date or expiry is beyond threshold)
    detail = "Rights are currently available."
    if window_end:
        detail = f"Rights available until {window_end.isoformat()} ({days_until_expiry} days remaining)."
    if window_start and window_end:
        detail = f"Rights available from {window_start.isoformat()} to {window_end.isoformat()}."
        if days_until_expiry is not None:
            detail += f" ({days_until_expiry} days remaining.)"

    return RightsTimingResult(
        **base,
        status=RightsTimingStatus.AVAILABLE_NOW,
        reason="Rights window covers reference date",
        days_until_expiry=days_until_expiry,
        display_status="Available now",
        display_detail=detail,
    )


def compute_rights_timing_no_record(
    title_id: int,
    title_name: str,
) -> RightsTimingResult:
    """Return UNKNOWN timing when no rights record exists for a title."""
    return RightsTimingResult(
        title_id=title_id,
        title_name=title_name,
        status=RightsTimingStatus.UNKNOWN,
        reason="No rights record found for this title in the requested territory/platform",
        display_status="No rights data",
        display_detail="No rights information available for this territory/platform combination.",
    )
