import csv
import logging
import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from src.db.session import SessionLocal
from src.db.models import DemandSignal, DemandFeature, TitleSourceMap

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

DEMAND_FILE = "data/Movie pricing and recommendation data sample.xlsx - 7. Demand Signals.csv"

# ---------------------------------------------------------------------------
# Canonical categorical -> numeric mappings (F7 source contract)
# ---------------------------------------------------------------------------
SOCIAL_BUZZ_MAP = {
    "very high": 0.90,
    "high": 0.70,
    "medium-high": 0.65,
    "medium": 0.50,
    "moderate": 0.45,
    "low": 0.30,
    "n/a": None,
}
OTT_PULL_MAP = {
    "very high": 0.90,
    "high": 0.70,
    "medium-high": 0.65,
    "medium": 0.50,
    "moderate": 0.45,
    "low": 0.30,
    "n/a": None,
}


def _to_float(val):
    if not val or val.lower() == "n/a":
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _normalize_ott_pull(raw):
    """Normalize OTT / Streaming Pull categorical value.

    The CEO source contains rich descriptions like:
      "High (major streaming deal, Part 2 anticipation keeps it trending)"
    We extract the leading categorical token for map lookup.
    """
    if not raw or raw.lower() in ("n/a", ""):
        return None
    # Strip parenthetical notes - take only the leading categorical token
    leading = raw.split("(")[0].strip().lower()
    for ch in (" ", ",", ";"):
        leading = leading.rstrip(ch)
    return OTT_PULL_MAP.get(leading)


# ---------------------------------------------------------------------------
# Core ingestion function - importable for both CLI and tests
# ---------------------------------------------------------------------------

def ingest_ceo_demand(db_session, demand_file=None, today=None):
    """
    Ingest the CEO Demand Signals CSV into DemandSignal + DemandFeature rows.

    Entity resolution: Title.source_metadata["title_id"] == "T01"-"T30"
    Territory: GLOBAL (source has no territory breakdown)
    Provenance: metadata_extra.is_territory_specific = False

    Returns a metrics dict for reporting.
    """
    from src.db.models import Title

    if demand_file is None:
        demand_file = DEMAND_FILE
    if today is None:
        today = date.today()

    signal_time = datetime(today.year, today.month, today.day, 0, 0, 0)

    # Build title source map: "T01" -> integer title_id
    title_map = {}
    for title in db_session.query(Title).all():
        if title.source_metadata and "title_id" in title.source_metadata:
            title_map[title.source_metadata["title_id"]] = title.id

    # Read CSV - skip 3 preamble rows, then read header
    with open(demand_file, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for _ in range(3):
            next(reader)
        header = next(reader)
        rows = [dict(zip(header, row)) for row in reader]

    metrics = {
        "rows_read": len(rows),
        "rows_accepted": 0,
        "rows_rejected": 0,
        "titles_matched": 0,
        "titles_unmatched": 0,
        "titles_skipped_no_score": 0,
        "duplicate_source_ids": 0,
        "geographies_found": {"GLOBAL"},
    }

    seen = set()

    for row in rows:
        tid = row.get("Title ID", "").strip()
        if not tid or not tid.startswith("T"):
            metrics["rows_rejected"] += 1
            continue

        if tid in seen:
            metrics["duplicate_source_ids"] += 1
            metrics["rows_rejected"] += 1
            log.warning("Duplicate source Title ID %s - discarded", tid)
            continue
        seen.add(tid)

        if tid not in title_map:
            log.warning(
                "Source Title ID %s has no match in catalog "
                "(Title.source_metadata['title_id'] not found). Discarding row.", tid
            )
            metrics["titles_unmatched"] += 1
            metrics["rows_rejected"] += 1
            continue

        metrics["titles_matched"] += 1
        db_id = title_map[tid]

        buzz_raw = row.get("Pre-Release Buzz / Search Interest (0-100)", "").strip()
        social_raw = row.get("Social Media Buzz Intensity", "").strip().lower()
        ott_raw = row.get("OTT / Streaming Pull", "").strip()
        score_raw = row.get("Demand Signal Score (0-100)", "").strip()

        buzz_score = _to_float(buzz_raw)
        composite_score = _to_float(score_raw)

        if composite_score is None:
            # Unreleased title (e.g. T08 Dhurandhar 2, T20) - skip, do not fabricate
            log.info(
                "Source Title ID %s has no Demand Signal Score (unreleased?). Skipping.", tid
            )
            metrics["titles_skipped_no_score"] += 1
            metrics["rows_rejected"] += 1
            continue

        metrics["rows_accepted"] += 1

        cn = composite_score / 100.0
        bn = buzz_score / 100.0 if buzz_score is not None else None
        sv = SOCIAL_BUZZ_MAP.get(social_raw)
        ov = _normalize_ott_pull(ott_raw)

        # Fraction of sub-signal fields available (completeness)
        avail = sum(1 for v in [bn, sv, ov] if v is not None)
        dc = (avail + 1) / 4.0   # +1 for composite score itself
        confidence = 0.80          # CEO dataset is confirmed-public

        provenance_meta = {
            "provenance": "F7: 7. Demand Signals.csv",
            "source_title_id": tid,
            "is_territory_specific": False,
            "territory_note": "GLOBAL signal - no territory breakdown in CEO source data",
        }

        def upsert_signal(src, met, val, _id=db_id, _meta=provenance_meta):
            if val is None:
                return
            db_session.query(DemandSignal).filter(
                DemandSignal.title_id == _id,
                DemandSignal.territory_code == "GLOBAL",
                DemandSignal.source == src,
                DemandSignal.time == signal_time,
            ).delete()
            db_session.add(DemandSignal(
                time=signal_time,
                title_id=_id,
                territory_code="GLOBAL",
                source=src,
                metric=met,
                value=val,
                unit="index_0_1",
                metadata_extra=_meta,
            ))

        upsert_signal("pre_release_buzz", "search_interest", bn)
        upsert_signal("social_media", "social_buzz", sv)
        upsert_signal("ott_pull", "streaming_pull", ov)
        upsert_signal("ceo_demand_composite", "demand_score", cn)

        # Upsert DemandFeature
        existing_feat = db_session.query(DemandFeature).filter(
            DemandFeature.title_id == db_id,
            DemandFeature.territory_code == "GLOBAL",
            DemandFeature.computed_date == today,
        ).first()

        feat_kwargs = dict(
            composite_demand_score=cn,
            search_velocity_7d=bn,
            data_completeness=dc,
            confidence=confidence,
        )

        if existing_feat:
            for k, v in feat_kwargs.items():
                setattr(existing_feat, k, v)
        else:
            db_session.add(DemandFeature(
                title_id=db_id,
                territory_code="GLOBAL",
                computed_date=today,
                **feat_kwargs,
            ))

    db_session.commit()
    return metrics


# ---------------------------------------------------------------------------
# CLI entry point (unchanged interface)
# ---------------------------------------------------------------------------

def main():
    log.info("=== Starting CEO Demand Ingestion ===")
    if not os.path.exists(DEMAND_FILE):
        log.error("Missing file: %s", DEMAND_FILE)
        sys.exit(1)

    db = SessionLocal()
    try:
        metrics = ingest_ceo_demand(db)
    finally:
        db.close()

    print("\n" + "=" * 50)
    print("CEO DEMAND INGESTION SUMMARY")
    print("=" * 50)
    for k, v in metrics.items():
        print(f"  {k}: {v}")
    print("=" * 50)


if __name__ == "__main__":
    main()
