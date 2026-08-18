"""
Post-ingestion validation script.

Verifies all authoritative counts from the audit document are met.
Reports:
  EXPECTED FROM AUDIT | ACTUAL IN SOURCE FILE | ACTUAL INGESTED | DISCREPANCY

Exits with code 0 on success, 1 on any discrepancy.
"""

from __future__ import annotations
import csv
import os
import sys
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from sqlalchemy import text
from src.db.session import SessionLocal, CRMSessionLocal
from src.db.models import (
    Title, TitleSourceMap, RightsRecord, DemandFeature, DemandSignal,
)
from src.db.crm_models import CRMContract, CRMDeal

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger("validate_ingestion")

DATA_DIR = os.path.join(os.path.dirname(__file__), "../../data")
DEMAND_NA_IDS = {"T08", "T20"}


def count_source_rows(filepath: str, header_row: int) -> int:
    """Count data rows in a CSV, skipping preamble and blank lines."""
    with open(filepath, encoding="utf-8-sig", errors="replace") as f:
        lines = f.readlines()
    data_lines = lines[header_row:]
    count = 0
    for line in data_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith(",,,"):
            count += 1
    return count


def main():
    db = SessionLocal()
    crm_db = CRMSessionLocal()
    errors = []
    warnings = []

    log.info("=" * 60)
    log.info("INGESTION VALIDATION REPORT")
    log.info("=" * 60)

    def check(label, expected, actual, source_count=None):
        source_str = f"  source={source_count}" if source_count is not None else ""
        discrepancy = expected != actual
        status = "FAIL" if discrepancy else "OK  "
        msg = f"[{status}] {label}: expected={expected}, ingested={actual}{source_str}"
        log.info(msg)
        if discrepancy:
            errors.append(f"{label}: expected {expected}, got {actual}")

    # ------------------------------------------------------------------
    # 1. Titles
    # ------------------------------------------------------------------
    title_count = db.query(Title).count()
    title_map_count = db.query(TitleSourceMap).filter(
        TitleSourceMap.source == "dataset_title_id"
    ).count()
    embedding_count = db.query(Title).filter(
        Title.embedding_json.isnot(None)
    ).count()
    check("Titles", 30, title_count)
    check("Title source maps (T01-T30)", 30, title_map_count)
    check("Embeddings (embedding_json != NULL)", 30, embedding_count)

    # ------------------------------------------------------------------
    # 2. Content Performance (stored in source_metadata)
    # ------------------------------------------------------------------
    perf_count = db.execute(
        text("SELECT COUNT(*) FROM titles WHERE source_metadata->>'content_performance' IS NOT NULL")
    ).scalar()
    check("Content Performance (in source_metadata)", 30, perf_count)

    # ------------------------------------------------------------------
    # 3. Content Analysis (stored in source_metadata)
    # ------------------------------------------------------------------
    analysis_count = db.execute(
        text("SELECT COUNT(*) FROM titles WHERE source_metadata->>'content_analysis' IS NOT NULL")
    ).scalar()
    check("Content Analysis (in source_metadata)", 30, analysis_count)

    # ------------------------------------------------------------------
    # 4. CRM Contracts (Rights)
    # ------------------------------------------------------------------
    source_rights = count_source_rows(
        os.path.join(DATA_DIR, "Movie pricing and recommendation data sample.xlsx - 2. X Rights Registry.csv"),
        5  # header at row 6, data starts row 7 → skip 5 lines
    )
    contract_count = crm_db.query(CRMContract).count()
    check("CRM Contracts", 258, contract_count, source_rights)

    # ------------------------------------------------------------------
    # 5. Rights Records (engine DB)
    # ------------------------------------------------------------------
    rights_count = db.query(RightsRecord).count()
    log.info(f"[INFO] Rights records in engine DB: {rights_count}")
    log.info(f"       (Expected >258 due to multi-territory expansion from region names)")
    if rights_count == 0:
        errors.append("Rights records: 0 ingested — no rights data available to engine!")
    elif rights_count < 258:
        warnings.append(f"Rights records: {rights_count} < 258 — fewer records than contracts (may indicate territory/platform mapping gaps)")
    else:
        log.info(f"[OK  ] Rights records: {rights_count} (multi-territory expansion from 258 contracts)")

    # ------------------------------------------------------------------
    # 6. CRM Deals
    # ------------------------------------------------------------------
    source_deals = count_source_rows(
        os.path.join(DATA_DIR, "Movie pricing and recommendation data sample.xlsx - 3. X Deal History .csv"),
        5
    )
    deal_count = crm_db.query(CRMDeal).count()
    check("CRM Deals", 382, deal_count, source_deals)

    # ------------------------------------------------------------------
    # 7. Demand Features (GLOBAL territory)
    # ------------------------------------------------------------------
    demand_count = db.query(DemandFeature).filter(
        DemandFeature.territory_code == "GLOBAL"
    ).count()
    check("Demand Features (GLOBAL)", 28, demand_count)
    log.info(f"       (T08={', T20='.join([''])}T20 = N/A per audit — skipped deliberately)")

    # ------------------------------------------------------------------
    # 8. Orphan check — all TitleSourceMap T-IDs must resolve to a title
    # ------------------------------------------------------------------
    orphan_maps = db.execute(
        text(
            "SELECT tsm.external_id FROM titles_source_map tsm "
            "LEFT JOIN titles t ON t.id = tsm.title_id "
            "WHERE tsm.source = 'dataset_title_id' AND t.id IS NULL"
        )
    ).fetchall()
    orphan_count = len(orphan_maps)
    if orphan_count == 0:
        log.info("[OK  ] Orphan Title IDs: 0")
    else:
        errors.append(f"Orphan Title IDs: {orphan_count} ({[r[0] for r in orphan_maps]})")
        log.error(f"[FAIL] Orphan Title IDs: {orphan_count} — {[r[0] for r in orphan_maps]}")

    # ------------------------------------------------------------------
    # 9. Rights records all reference valid titles
    # ------------------------------------------------------------------
    orphan_rights = db.execute(
        text(
            "SELECT rr.crm_contract_no FROM rights_records rr "
            "LEFT JOIN titles t ON t.id = rr.title_id "
            "WHERE t.id IS NULL"
        )
    ).fetchall()
    if len(orphan_rights) == 0:
        log.info("[OK  ] Rights records: zero orphan title references")
    else:
        errors.append(f"Orphan rights_records: {len(orphan_rights)} have invalid title_id")

    # ------------------------------------------------------------------
    # 10. Demand for T08 and T20 explicitly absent
    # ------------------------------------------------------------------
    t08_map = db.query(TitleSourceMap).filter(
        TitleSourceMap.source == "dataset_title_id",
        TitleSourceMap.external_id == "T08"
    ).first()
    t20_map = db.query(TitleSourceMap).filter(
        TitleSourceMap.source == "dataset_title_id",
        TitleSourceMap.external_id == "T20"
    ).first()

    for tid, tmap in [("T08", t08_map), ("T20", t20_map)]:
        if tmap:
            demand_for = db.query(DemandFeature).filter(
                DemandFeature.title_id == tmap.title_id
            ).count()
            if demand_for == 0:
                log.info(f"[OK  ] {tid}: No demand record (N/A per audit) ✓")
            else:
                errors.append(f"{tid}: Has {demand_for} demand records but should have 0 (N/A per audit)")
        else:
            warnings.append(f"{tid}: Not found in title_source_map")

    # ------------------------------------------------------------------
    # 11. Temporal clearance caveat present on all rights records
    # ------------------------------------------------------------------
    unverified_count = db.execute(
        text("SELECT COUNT(*) FROM rights_records WHERE resolution_reason ILIKE '%UNVERIFIED%'")
    ).scalar()
    total_rr = db.query(RightsRecord).count()
    if total_rr > 0 and unverified_count == total_rr:
        log.info(f"[OK  ] All {total_rr} rights records carry temporal-clearance caveat")
    elif total_rr > 0:
        warnings.append(
            f"Temporal caveat: {unverified_count}/{total_rr} rights records have UNVERIFIED in resolution_reason"
        )
        log.warning(f"[WARN] {unverified_count}/{total_rr} rights records have temporal-clearance caveat")

    # ------------------------------------------------------------------
    # 12. No demand records stored under territory-specific codes
    # ------------------------------------------------------------------
    bad_demand = db.execute(
        text("SELECT territory_code, COUNT(*) FROM demand_features WHERE territory_code != 'GLOBAL' GROUP BY territory_code")
    ).fetchall()
    if not bad_demand:
        log.info("[OK  ] All demand features stored under GLOBAL territory (no fabricated territory demand)")
    else:
        warnings.append(f"Demand features found under non-GLOBAL territory codes: {bad_demand}")
        log.warning(f"[WARN] Non-GLOBAL demand territory codes: {bad_demand}")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    log.info("")
    log.info("=" * 60)
    log.info("VALIDATION SUMMARY")
    log.info(f"  ERRORS:   {len(errors)}")
    log.info(f"  WARNINGS: {len(warnings)}")
    for e in errors:
        log.error(f"  ERROR: {e}")
    for w in warnings:
        log.warning(f"  WARN:  {w}")
    log.info("=" * 60)

    db.close()
    crm_db.close()

    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
