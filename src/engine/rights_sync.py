"""
CRM Rights Sync — reads CRM contracts and materializes rights_records.

This is the bridge between the in-house CRM PostgreSQL database
and the recommendation engine's rights_records table.

Design:
  - Idempotent: safe to run multiple times (upserts, never blind inserts)
  - Full CRM field preservation: every field from the CRM contract is stored
  - Source traceability: every rights_record links back to its CRM contract_no
  - Version stamped: each sync run produces a rights_data_version
  - Handles updates: if a contract changes in CRM, the rights_record is updated
  - Handles deactivation: contracts no longer active in CRM are marked inactive

Do NOT add CRM-side business rules that the CRM schema doesn't support.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Optional

import structlog

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Country name → ISO alpha-2 code mapping
# ---------------------------------------------------------------------------
COUNTRY_NAME_TO_CODE: dict[str, str] = {
    "United Arab Emirates": "AE",
    "Uae": "AE",
    "U.A.E": "AE",
    "India": "IN",
    "United States": "US",
    "United States Of America": "US",
    "Usa": "US",
    "United Kingdom": "GB",
    "Uk": "GB",
    "Saudi Arabia": "SA",
    "Kuwait": "KW",
    "Bahrain": "BH",
    "Qatar": "QA",
    "Oman": "OM",
    "Nigeria": "NG",
    "Kenya": "KE",
    "South Africa": "ZA",
    "Pakistan": "PK",
    "Sri Lanka": "LK",
    "Bangladesh": "BD",
    "Australia": "AU",
    "Canada": "CA",
    "Germany": "DE",
    "France": "FR",
    "Singapore": "SG",
    "Malaysia": "MY",
    "Indonesia": "ID",
    "Philippines": "PH",
    "Thailand": "TH",
    "Egypt": "EG",
    "Jordan": "JO",
    "Lebanon": "LB",
    "Hong Kong": "HK",
}


def parse_countries(raw: Optional[str]) -> list[str]:
    """
    Parse the CRM 'Countries' field into a list of ISO alpha-2 codes.

    Handles:
    - Already ISO codes: 'AE, SA, US'
    - Full names: 'United Arab Emirates, Saudi Arabia'
    - JSON arrays: '["AE", "SA"]'
    - Mixed: 'AE, Saudi Arabia, US'
    """
    if not raw or not raw.strip():
        return []

    # Try JSON first
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            codes = []
            for item in parsed:
                item = str(item).strip()
                code = _resolve_country(item)
                if code:
                    codes.append(code)
            return codes
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    # Comma-separated
    codes = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        code = _resolve_country(part)
        if code:
            codes.append(code)
        else:
            logger.debug("Could not resolve country name to ISO code", raw_value=part)

    return codes


def _resolve_country(value: str) -> Optional[str]:
    """Resolve a country value to ISO alpha-2 code."""
    value = value.strip()
    if not value:
        return None

    # Already a 2-letter code
    if len(value) == 2 and value.isalpha():
        return value.upper()

    # Name lookup (case-insensitive)
    title_case = value.title()
    if title_case in COUNTRY_NAME_TO_CODE:
        return COUNTRY_NAME_TO_CODE[title_case]

    # Upper case lookup
    upper = value.upper()
    for name, code in COUNTRY_NAME_TO_CODE.items():
        if name.upper() == upper:
            return code

    return None


def parse_rights_to_platforms(raw: Optional[str]) -> list[str]:
    """
    Map the CRM 'Rights' field to canonical platform codes.

    CRM values may be: 'SVOD', 'Linear', 'All Rights', 'SVOD, AVOD', etc.
    Our platform codes: SVOD, AVOD, LINEAR, PAY_TV, THEATRICAL, FAST

    Returns empty list if value is None (caller should handle this).
    """
    if not raw or not raw.strip():
        return []

    rights_lower = raw.lower().strip()
    known_codes = {"SVOD", "AVOD", "LINEAR", "PAY_TV", "THEATRICAL", "FAST"}

    # All rights
    if "all" in rights_lower and "right" in rights_lower:
        return list(known_codes)

    # Parse comma-separated
    platforms = []
    for part in raw.split(","):
        part = part.strip()
        part_lower = part.lower()

        if "svod" in part_lower or "streaming" in part_lower or "subscription" in part_lower:
            platforms.append("SVOD")
        elif "avod" in part_lower or "ad-supported" in part_lower or "ad supported" in part_lower:
            platforms.append("AVOD")
        elif ("linear" in part_lower or "free tv" in part_lower
              or "terrestrial" in part_lower or "fta" in part_lower
              or "free-to-air" in part_lower):
            platforms.append("LINEAR")
        elif "pay tv" in part_lower or "pay-tv" in part_lower or "cable" in part_lower:
            platforms.append("PAY_TV")
        elif "theatrical" in part_lower or "cinema" in part_lower:
            platforms.append("THEATRICAL")
        elif "fast" in part_lower:
            platforms.append("FAST")
        elif part.upper() in known_codes:
            platforms.append(part.upper())
        else:
            logger.debug("Unrecognized rights type in CRM contract", raw_value=part)

    return list(set(platforms))  # Deduplicate


def map_contract_status(contract_status: Optional[str]) -> str:
    """
    Map CRM contract_status to internal rights status.

    Conservative mapping — unknown statuses go to 'held' (fail closed).
    """
    if not contract_status:
        logger.debug("Contract has no status — mapping to 'held' (fail closed)")
        return "held"

    status_lower = contract_status.lower().strip()

    if status_lower in ("active", "executed", "signed", "approved", "available"):
        return "available"
    if status_lower in ("sold", "licensed", "closed", "completed"):
        return "sold"
    if status_lower in ("expired", "terminated", "lapsed"):
        return "expired"
    if status_lower in ("hold", "held", "on hold", "pending", "under review", "draft"):
        return "held"

    # Unknown → fail closed
    logger.warning(
        "Unknown CRM contract status, mapping to 'held' (fail closed)",
        contract_status=contract_status,
    )
    return "held"


def determine_resolution_state(status: str, window_start: Optional[date],
                                window_end: Optional[date]) -> tuple[str, str]:
    """
    Determine the resolution_state and reason for a rights record.

    This is computed at sync time, not request time.
    At request time, we additionally check the brief's requested window.
    """
    today = date.today()

    if status == "sold":
        return "SOLD", "Contract status is SOLD"

    if status == "held":
        return "HELD", "Contract status is HELD/PENDING"

    if status == "expired":
        return "EXPIRED", "Contract status is EXPIRED"

    if status == "available":
        # Check window
        if window_end and window_end < today:
            return "EXPIRED", f"Rights window ended on {window_end}"
        if window_start and window_start > today:
            return "FUTURE", f"Rights window starts on {window_start}"
        return "AVAILABLE", "Rights are currently available"

    return "AMBIGUOUS", f"Cannot determine state from status={status!r}"


# ---------------------------------------------------------------------------
# Main sync function
# ---------------------------------------------------------------------------

def sync_rights_from_crm(
    crm_session,
    engine_session,
    version: str,
    published_by: str = "system",
) -> dict:
    """
    Read all contracts from the CRM and upsert into rights_records.

    Idempotency: uses (crm_contract_no, territory_id, platform_id) as the
    unique key for upsert. Re-running produces the same result.

    Returns a summary dict with counts.
    """
    from src.db.crm_models import CRMContract
    from src.db.models import RightsRecord, Territory, Platform, Title

    start_time = datetime.utcnow()
    logger.info("CRM rights sync starting", version=version)

    stats = {
        "contracts_read": 0,
        "titles_matched": 0,
        "titles_unmatched": 0,
        "records_inserted": 0,
        "records_updated": 0,
        "countries_skipped": 0,
        "platforms_skipped": 0,
        "errors": [],
    }

    # Pre-load lookup tables into memory (tiny catalogs)
    territories = {t.code: t for t in engine_session.query(Territory).all()}
    platforms = {p.code: p for p in engine_session.query(Platform).all()}
    titles_by_crm_name = {
        t.crm_title_name: t
        for t in engine_session.query(Title).all()
    }

    now = datetime.utcnow()
    contracts = crm_session.query(CRMContract).all()
    stats["contracts_read"] = len(contracts)
    logger.info("Fetched contracts from CRM", count=len(contracts))

    for contract in contracts:
        # Resolve internal title
        title = titles_by_crm_name.get(contract.title_name)
        if not title:
            logger.warning(
                "Title not found in engine catalog — skipping contract",
                title_name=contract.title_name,
                contract_no=contract.contract_no,
            )
            stats["titles_unmatched"] += 1
            continue

        stats["titles_matched"] += 1

        # Parse countries and platforms
        country_codes = parse_countries(contract.countries)
        platform_codes = parse_rights_to_platforms(contract.rights)

        if not country_codes:
            logger.debug(
                "Contract has no parseable countries — skipping",
                contract_no=contract.contract_no,
                raw_countries=contract.countries,
            )
            stats["countries_skipped"] += 1
            continue

        if not platform_codes:
            logger.debug(
                "Contract has no parseable rights/platforms — skipping",
                contract_no=contract.contract_no,
                raw_rights=contract.rights,
            )
            stats["platforms_skipped"] += 1
            continue

        # Determine base status
        base_status = map_contract_status(contract.contract_status)
        resolution_state, resolution_reason = determine_resolution_state(
            base_status,
            contract.rights_from,
            contract.rights_to,
        )

        # Create one rights_record per (country, platform) combination
        for country_code in country_codes:
            territory = territories.get(country_code.upper())
            if not territory:
                logger.debug("Territory not in our catalog — skipping", code=country_code)
                stats["countries_skipped"] += 1
                continue

            for platform_code in platform_codes:
                platform = platforms.get(platform_code.upper())
                if not platform:
                    logger.debug("Platform not in our catalog — skipping", code=platform_code)
                    stats["platforms_skipped"] += 1
                    continue

                # Upsert: check if record exists for this (contract, territory, platform)
                existing = engine_session.query(RightsRecord).filter(
                    RightsRecord.crm_contract_no == str(contract.contract_no),
                    RightsRecord.territory_id == territory.id,
                    RightsRecord.platform_id == platform.id,
                ).first()

                if existing:
                    # Update existing record
                    existing.crm_contract_name = contract.contract_name
                    existing.crm_wbs_code = contract.wbs_code
                    existing.crm_reference_key = contract.reference_key
                    existing.crm_ipr = contract.ipr
                    existing.rights_raw = contract.rights
                    existing.countries_raw = contract.countries
                    existing.subtitles_raw = contract.subtitles
                    existing.dubbing_raw = contract.dubbing
                    existing.rights_type = platform_code
                    existing.status = base_status
                    existing.exclusivity = contract.exclusivity
                    existing.window_start = contract.rights_from
                    existing.window_end = contract.rights_to
                    existing.currency = contract.currency_name
                    existing.total_amount = contract.total_amount
                    existing.sublicensing = contract.sublicencing
                    existing.restriction = contract.restriction
                    existing.is_multiple_runs = contract.is_multiple_runs
                    existing.total_run = contract.total_run
                    existing.from_episode = contract.from_episode
                    existing.to_episode = contract.to_episode
                    existing.resolution_state = resolution_state
                    existing.resolution_reason = resolution_reason
                    existing.rights_data_version = version
                    existing.synced_at = now
                    existing.version += 1
                    stats["records_updated"] += 1
                else:
                    # Insert new record
                    record = RightsRecord(
                        title_id=title.id,
                        territory_id=territory.id,
                        platform_id=platform.id,
                        crm_contract_no=str(contract.contract_no),
                        crm_contract_name=contract.contract_name,
                        crm_wbs_code=contract.wbs_code,
                        crm_reference_key=contract.reference_key,
                        crm_ipr=contract.ipr,
                        rights_raw=contract.rights,
                        countries_raw=contract.countries,
                        subtitles_raw=contract.subtitles,
                        dubbing_raw=contract.dubbing,
                        rights_type=platform_code,
                        status=base_status,
                        exclusivity=contract.exclusivity,
                        window_start=contract.rights_from,
                        window_end=contract.rights_to,
                        currency=contract.currency_name,
                        total_amount=contract.total_amount,
                        sublicensing=contract.sublicencing,
                        restriction=contract.restriction,
                        is_multiple_runs=contract.is_multiple_runs,
                        total_run=contract.total_run,
                        from_episode=contract.from_episode,
                        to_episode=contract.to_episode,
                        resolution_state=resolution_state,
                        resolution_reason=resolution_reason,
                        rights_data_version=version,
                        synced_at=now,
                    )
                    engine_session.add(record)
                    stats["records_inserted"] += 1

    engine_session.commit()

    duration = (datetime.utcnow() - start_time).total_seconds()
    stats["duration_seconds"] = duration
    stats["version"] = version

    logger.info("CRM rights sync complete", **stats)
    return stats
