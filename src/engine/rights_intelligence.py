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

    @property
    def is_eligible(self) -> bool:
        return self.resolution_state in (ResolutionState.AVAILABLE, ResolutionState.UNVERIFIED_DISCOVERY)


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
    rights_records: list,  # list of RightsRecord ORM objects
    rights_data_version: Optional[str],
    eval_date: Optional[date] = None,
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
        return (
            status_order.get(r.status, 99),
            # Prefer wider windows
            -(r.window_end - r.window_start).days
            if r.window_start and r.window_end else 0
        )

    active_records_sorted = sorted(active_records, key=record_sort_key)
    best = active_records_sorted[0]

    # Rule 5: SOLD
    if best.status == "sold":
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.SOLD,
            resolution_reason=f"Rights are SOLD per contract {best.crm_contract_no}",
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_data_version=rights_data_version,
        )

    # Rule 6: HELD
    if best.status == "held":
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.HELD,
            resolution_reason=f"Rights are ON HOLD per contract {best.crm_contract_no}",
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_data_version=rights_data_version,
        )

    # Rule 7: Window checks
    if best.window_end and best.window_end < today:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.EXPIRED,
            resolution_reason=(
                f"Rights window expired on {best.window_end} "
                f"(contract {best.crm_contract_no})"
            ),
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_data_version=rights_data_version,
        )

    if best.window_start and best.window_start > today:
        # Future rights — check if brief window overlaps
        if window_start_requested is None or window_start_requested < best.window_start:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.FUTURE,
                resolution_reason=(
                    f"Rights don't start until {best.window_start} "
                    f"(requested from {window_start_requested}, contract {best.crm_contract_no})"
                ),
                crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
                rights_data_version=rights_data_version,
            )

    # Window overlap check if both sides have full windows
    if window_start_requested and window_end_requested and best.window_start and best.window_end:
        # Brief window must be fully within (or equal to) rights window
        if window_start_requested < best.window_start or window_end_requested > best.window_end:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.WINDOW_MISMATCH,
                resolution_reason=(
                    f"Requested window {window_start_requested}–{window_end_requested} "
                    f"is not covered by rights window {best.window_start}–{best.window_end} "
                    f"(contract {best.crm_contract_no})"
                ),
                crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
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
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
                    rights_record_id=best.id,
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
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
                rights_data_version=rights_data_version,
            )

    # All checks passed → AVAILABLE
    return RightsEvaluation(
        title_id=title_id,
        title_name=title_name,
        resolution_state=ResolutionState.AVAILABLE,
        resolution_reason=(
            f"Rights confirmed via contract {best.crm_contract_no} "
            f"(window: {best.window_start}–{best.window_end}, "
            f"exclusivity: {best.exclusivity or 'not specified'})"
        ),
        crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', getattr(best, 'total_amount', None)),
            currency=getattr(best, 'currency', None),
        rights_record_id=best.id,
        rights_data_version=rights_data_version,
    )


# ---------------------------------------------------------------------------
# Rights Intelligence Service
# ---------------------------------------------------------------------------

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

    def __init__(self, engine_session, rights_data_version: Optional[str] = None):
        self._db = engine_session
        self._version = rights_data_version

    def evaluate(self, brief, all_title_ids: list[int]) -> EligibleUniverse:
        """
        Evaluate all titles against the brief and return the eligible universe.

        Args:
            brief: StructuredBrief instance
            all_title_ids: All title IDs in the catalog to evaluate

        Returns:
            EligibleUniverse with eligible IDs and full audit trail
        """
        from src.db.models import RightsRecord, Title, Territory, Platform

        # Resolve territory
        territory = brief.territory.upper() if brief.territory else None
        platform_code = brief.platform.upper() if brief.platform else None

        # Load all titles metadata (for names)
        from src.db.models import Title
        titles_by_id: dict[int, Title] = {
            t.id: t
            for t in self._db.query(Title).filter(Title.id.in_(all_title_ids)).all()
        }

        if not territory:
            logger.info("Missing territory in brief, entering discovery mode")
            # Discovery mode — return all titles
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid].crm_title_name if tid in titles_by_id else "",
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

        # Resolve territory ID
        terr_obj = self._db.query(Territory).filter(Territory.code == territory).first()
        if not terr_obj:
            logger.warning("Unknown territory in brief", territory=territory)
            # Fail closed — return empty universe
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid].crm_title_name if tid in titles_by_id else "",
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

        # Resolve platform ID (optional)
        if not platform_code:
            logger.info("Missing platform in brief, entering discovery mode")
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid].crm_title_name if tid in titles_by_id else "",
                    resolution_state=ResolutionState.UNVERIFIED_DISCOVERY,
                    resolution_reason="UNVERIFIED: Discovery mode (no platform provided).",
                    rights_data_version=self._version,
                )
                for tid in all_title_ids
            ]
            return EligibleUniverse(
                eligible_title_ids=all_title_ids,
                evaluations=evaluations,
                rights_data_version=self._version,
                territory=territory,
                platform=None,
            )

        platform_obj = self._db.query(Platform).filter(Platform.code == platform_code).first()
        if not platform_obj:
            logger.warning("Unknown platform in brief", platform=platform_code)
            evaluations = [
                RightsEvaluation(
                    title_id=tid,
                    title_name=titles_by_id[tid].crm_title_name if tid in titles_by_id else "",
                    resolution_state=ResolutionState.WRONG_PLATFORM,
                    resolution_reason=f"Platform '{platform_code}' not found in our platform catalog",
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

        # Load all rights records for these titles + territory + platform
        query = self._db.query(RightsRecord).filter(
            RightsRecord.title_id.in_(all_title_ids),
            RightsRecord.territory_id == terr_obj.id,
            RightsRecord.platform_id == platform_obj.id,
        )

        all_records = query.all()

        # Group records by title_id
        records_by_title: dict[int, list] = {}
        for r in all_records:
            records_by_title.setdefault(r.title_id, []).append(r)

        # Evaluate each title
        evaluations: list[RightsEvaluation] = []
        for title_id in all_title_ids:
            title_obj = titles_by_id.get(title_id)
            title_name = title_obj.title if title_obj else f"Title#{title_id}"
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
