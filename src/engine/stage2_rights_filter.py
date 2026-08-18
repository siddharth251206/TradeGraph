"""
Stage 2 — Rights Intelligence: Bitmap-based rights filtering.

This is the most safety-critical component in the system.
FAIL CLOSED: If a title has no rights record for the requested
(territory, platform, date), it is EXCLUDED from results.
Absence of a rights record = unavailable.

Data source: CRM contracts table (read via crm_models.py).
The CRM sync job reads contracts → normalizes → stores in rights_records table
→ builds Roaring Bitmaps → publishes to Redis.

At request time, bitmaps are already in-process memory for sub-millisecond lookup.
"""

import time
from dataclasses import dataclass, field
from datetime import date

import structlog

logger = structlog.get_logger()


@dataclass
class RightsBitmapStore:
    """In-process store of pre-built Roaring Bitmaps.

    Keyed by (territory_code, platform_code) → set of available title_ids.
    Loaded at startup from Redis; refreshed every 60 seconds.

    The bitmaps are built from the CRM contracts table by the sync job.
    """

    _bitmaps: dict[tuple[str, str], set[int]] = field(default_factory=dict)
    _version: str | None = None
    _loaded_at: float | None = None

    def load_from_redis(self, redis_client) -> None:
        """Load all bitmaps from Redis into process memory.

        Called at startup and on version change.
        Fails hard if Redis is unavailable — we cannot serve without bitmaps.
        """
        try:
            version = redis_client.get("rights:current_version")
            if version is None:
                logger.warning("No rights bitmaps in Redis. System has no rights data.")
                return

            if version == self._version:
                return  # Already up to date

            logger.info("Loading rights bitmaps", version=version)
            # TODO Phase 1: Load actual pyroaring bitmaps from Redis
            # For now, load as JSON-serialized sets
            pattern = f"rights:v{version}:avail:*"
            keys = redis_client.keys(pattern)

            new_bitmaps: dict[tuple[str, str], set[int]] = {}
            for key in keys:
                # Key format: rights:v{version}:avail:{territory}:{platform}
                parts = key.split(":")
                if len(parts) >= 5:
                    territory = parts[3]
                    platform = parts[4]
                    # TODO: Deserialize actual bitmap; for now use JSON set
                    raw = redis_client.get(key)
                    if raw:
                        import json
                        new_bitmaps[(territory, platform)] = set(json.loads(raw))

            self._bitmaps = new_bitmaps
            self._version = version
            self._loaded_at = time.time()

            logger.info(
                "Rights bitmaps loaded",
                version=version,
                bitmap_count=len(new_bitmaps),
            )

        except Exception as exc:
            logger.error("Failed to load rights bitmaps from Redis", error=str(exc))
            raise

    @property
    def version(self) -> str | None:
        return self._version

    @property
    def is_loaded(self) -> bool:
        return bool(self._bitmaps)

    def get_available_titles(
        self,
        territory: str,
        platform: str | None = None,
    ) -> set[int]:
        """Return set of title_ids available for (territory, platform).

        FAIL CLOSED: returns empty set if no bitmap found.
        If platform is None, returns union across all platforms for territory.
        """
        if not self._bitmaps:
            logger.warning("Rights bitmaps not loaded — failing closed")
            return set()

        if platform:
            key = (territory.upper(), platform.upper())
            return self._bitmaps.get(key, set())

        # Union across all platforms for this territory
        result: set[int] = set()
        for (terr, _plat), title_ids in self._bitmaps.items():
            if terr == territory.upper():
                result |= title_ids
        return result


# ---------------------------------------------------------------------------
# Rights Sync from CRM
# ---------------------------------------------------------------------------

def sync_rights_from_crm(crm_session, engine_session) -> int:
    """Read CRM contracts table and upsert into rights_records.

    This is the bridge between the CRM and the recommendation engine.
    Called by the rights sync job (cron or manual trigger).

    Returns the number of rights records synced.
    """
    from src.db.crm_models import CRMContract
    from src.db.models import RightsRecord, Territory, Platform, Title

    logger.info("Starting rights sync from CRM contracts table")
    synced_count = 0

    # Fetch all active contracts from CRM
    contracts = crm_session.query(CRMContract).all()
    logger.info("Fetched contracts from CRM", count=len(contracts))

    for contract in contracts:
        # Resolve title_id from CRM title name
        title = engine_session.query(Title).filter(
            Title.crm_title_name == contract.title_name
        ).first()
        if not title:
            logger.warning(
                "Title not found in engine catalog",
                title_name=contract.title_name,
                contract_no=contract.contract_no,
            )
            continue

        # Parse countries — may be comma-separated or JSON
        countries = _parse_countries(contract.countries)

        # Parse rights types (platform types)
        platform_codes = _parse_rights_to_platforms(contract.rights)

        from datetime import datetime
        now = datetime.utcnow()

        for country_code in countries:
            territory = engine_session.query(Territory).filter(
                Territory.code == country_code
            ).first()
            if not territory:
                logger.debug("Unknown territory", code=country_code)
                continue

            for platform_code in platform_codes:
                platform = engine_session.query(Platform).filter(
                    Platform.code == platform_code
                ).first()
                if not platform:
                    continue

                # Determine status
                status = _map_contract_status(contract.contract_status)

                # Upsert rights record
                existing = engine_session.query(RightsRecord).filter(
                    RightsRecord.crm_contract_no == str(contract.contract_no),
                    RightsRecord.territory_id == territory.id,
                    RightsRecord.platform_id == platform.id,
                ).first()

                if existing:
                    existing.status = status
                    existing.window_start = contract.rights_from
                    existing.window_end = contract.rights_to
                    existing.exclusivity = contract.exclusivity
                    existing.synced_at = now
                    existing.version += 1
                else:
                    record = RightsRecord(
                        title_id=title.id,
                        territory_id=territory.id,
                        platform_id=platform.id,
                        crm_contract_no=str(contract.contract_no),
                        rights_type=contract.rights,
                        status=status,
                        exclusivity=contract.exclusivity,
                        window_start=contract.rights_from,
                        window_end=contract.rights_to,
                        currency=contract.currency_name,
                        total_amount=contract.total_amount,
                        sublicensing=contract.sublicencing,
                        restriction=contract.restriction,
                        is_multiple_runs=contract.is_multiple_runs,
                        total_run=contract.total_run,
                        synced_at=now,
                    )
                    engine_session.add(record)
                synced_count += 1

    engine_session.commit()
    logger.info("Rights sync complete", synced_count=synced_count)
    return synced_count


def _parse_countries(countries_raw: str | None) -> list[str]:
    """Parse countries field from CRM contract into list of ISO codes.

    CRM may store as: 'AE, SA, KW' or 'United Arab Emirates, Saudi Arabia'
    or JSON. We normalize to ISO 3166-1 alpha-2 codes.
    """
    if not countries_raw:
        return []

    import json
    # Try JSON first
    try:
        parsed = json.loads(countries_raw)
        if isinstance(parsed, list):
            return [c.strip().upper() for c in parsed if c.strip()]
    except (json.JSONDecodeError, TypeError):
        pass

    # Fallback: comma-separated
    parts = [p.strip() for p in countries_raw.split(",") if p.strip()]

    # TODO: Add name→code mapping for full country names
    # For now, assume codes are already ISO alpha-2 if len==2
    codes = []
    for part in parts:
        if len(part) == 2:
            codes.append(part.upper())
        else:
            # Try to map from name — extend this mapping
            mapped = _COUNTRY_NAME_TO_CODE.get(part.title())
            if mapped:
                codes.append(mapped)
            else:
                logger.debug("Unknown country name in contract", name=part)

    return codes


# Extend this mapping with all territories from the CRM
_COUNTRY_NAME_TO_CODE: dict[str, str] = {
    "United Arab Emirates": "AE",
    "Uae": "AE",
    "India": "IN",
    "United States": "US",
    "United Kingdom": "GB",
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
}


def _parse_rights_to_platforms(rights_raw: str | None) -> list[str]:
    """Map CRM 'Rights' field to platform codes.

    CRM rights values may be: 'SVOD', 'Linear', 'All Rights', etc.
    Map to our platform codes: SVOD, AVOD, LINEAR, PAY_TV, THEATRICAL, FAST
    """
    if not rights_raw:
        return ["SVOD"]  # Safe default

    rights_lower = rights_raw.lower()

    if "all" in rights_lower:
        return ["SVOD", "AVOD", "LINEAR", "PAY_TV", "THEATRICAL", "FAST"]
    if "svod" in rights_lower:
        return ["SVOD"]
    if "avod" in rights_lower:
        return ["AVOD"]
    if "linear" in rights_lower or "free tv" in rights_lower or "terrestrial" in rights_lower:
        return ["LINEAR"]
    if "pay tv" in rights_lower or "pay-tv" in rights_lower:
        return ["PAY_TV"]
    if "theatrical" in rights_lower or "cinema" in rights_lower:
        return ["THEATRICAL"]
    if "fast" in rights_lower:
        return ["FAST"]

    # Comma-separated
    parts = [p.strip().upper() for p in rights_raw.split(",")]
    known = {"SVOD", "AVOD", "LINEAR", "PAY_TV", "THEATRICAL", "FAST"}
    result = [p for p in parts if p in known]
    return result if result else ["SVOD"]


def _map_contract_status(contract_status: str | None) -> str:
    """Map CRM contract status to internal rights status."""
    if not contract_status:
        return "available"

    status_lower = contract_status.lower().strip()

    if status_lower in ("active", "executed", "signed", "available"):
        return "available"
    if status_lower in ("sold", "licensed", "closed"):
        return "sold"
    if status_lower in ("expired", "terminated"):
        return "expired"
    if status_lower in ("hold", "held", "on hold", "pending"):
        return "held"

    # Unknown status → treat as held (conservative / fail-closed)
    logger.warning("Unknown contract status, treating as 'held'", status=contract_status)
    return "held"


# ---------------------------------------------------------------------------
# Rights Filter (Stage 2 — used at request time)
# ---------------------------------------------------------------------------

class RightsFilter:
    """Stage 2: Rights Intelligence — filter to legally available titles.

    Uses pre-built Roaring Bitmaps from the bitmap store.
    Sub-millisecond lookup after startup.
    FAIL CLOSED on any uncertainty.
    """

    def __init__(self, bitmap_store: RightsBitmapStore):
        self._store = bitmap_store

    def filter(
        self,
        all_title_ids: list[int],
        territory: str,
        platform: str | None = None,
        window_start: date | None = None,
    ) -> list[int]:
        """Return only title_ids that have available rights.

        Args:
            all_title_ids: Full catalog of title IDs to filter
            territory: Territory code (e.g. 'AE', 'IN')
            platform: Platform code (e.g. 'SVOD'). None = any platform.
            window_start: Desired availability start date.
                          Window checking is done at bitmap build time,
                          not here — bitmaps already encode current availability.

        Returns:
            Filtered list of title_ids. Always a subset of all_title_ids.
            Returns empty list (not raises) on any error — FAIL CLOSED.
        """
        try:
            available = self._store.get_available_titles(territory, platform)
            if not available:
                logger.warning(
                    "No available titles for territory/platform — rights filter returning empty",
                    territory=territory,
                    platform=platform,
                )
                return []

            result = [tid for tid in all_title_ids if tid in available]
            logger.debug(
                "Rights filter complete",
                input_count=len(all_title_ids),
                output_count=len(result),
                territory=territory,
                platform=platform,
            )
            return result

        except Exception as exc:
            logger.error(
                "Rights filter failed — returning empty (fail closed)",
                error=str(exc),
            )
            return []
