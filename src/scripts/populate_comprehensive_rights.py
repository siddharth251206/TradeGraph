"""
Populate comprehensive, realistic B2B commercial rights data for all new movies across:
1. `rights_units`
2. `rights_availability`
3. `rights_records`
4. `rights_audit_log`
5. `rights_evaluation_log`
"""

import os
import sys
import uuid
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

sys.stdout.reconfigure(line_buffering=True)

from sqlalchemy import text
from src.db.session import SessionLocal
from src.db.models import (
    Title, RightsUnit, RightsAvailability, RightsRecord,
    RightsAuditLog, RightsEvaluationLog, Territory, RightsTypeLookup
)

# Realistic Buyers / Licensee Companies by Territory
BUYERS_BY_TERRITORY = {
    "US": [
        "AMC Theatres", "Regal Cinemas", "Cinemark USA", "Netflix US",
        "Amazon Prime Video US", "Apple TV+", "Hulu / Disney+",
        "Warner Bros. Discovery", "Sony Pictures", "Paramount+", "Peacock / NBCUniversal"
    ],
    "CA": [
        "Cineplex Entertainment", "Landmark Cinemas", "Crave Canada",
        "Netflix Canada", "Amazon Prime Video CA", "CBC / Gem"
    ],
    "GB": [
        "Odeon Cinemas", "Cineworld UK", "Vue Entertainment", "Sky Cinema UK",
        "BBC iPlayer", "Channel 4", "Netflix UK", "Amazon Prime Video UK"
    ],
    "IN": [
        "PVR INOX Pictures", "Cinepolis India", "JioCinema", "Netflix India",
        "Amazon Prime Video India", "Zee5", "Disney+ Hotstar", "Sony LIV"
    ],
    "AE": [
        "VOX Cinemas", "Novo Cinemas", "Reel Cinemas", "OSN+",
        "Shahid VIP (MBC)", "STARZPLAY Arabia", "beIN Media Group"
    ]
}

# Currency by Territory
CURRENCY_BY_TERRITORY = {
    "US": "USD",
    "CA": "CAD",
    "GB": "GBP",
    "IN": "INR",
    "AE": "AED"
}

# Realistic Covenants & Restrictions
RESTRICTIONS = [
    "None",
    "Minimum 45-day theatrical window exclusivity before SVOD availability.",
    "Promotional co-branding requires licensor prior written approval.",
    "Non-exclusive airline and maritime rights reserved by studio.",
    "Excludes physical home entertainment (4K/Blu-ray) distribution.",
    "Linear broadcast blackout during prime-time live major sporting events.",
    "Simultaneous multi-territory day-and-date release required."
]

CHANGE_REASONS = [
    ("status", "Draft", "Active", "Contract execution and studio delivery sign-off complete."),
    ("price", "Estimated", "Confirmed", "Adjustment based on confirmed domestic box office tier."),
    ("holdback_days", "90", "45", "Fast-track digital window acceleration agreed under amendment."),
    ("availability_status", "reserved", "available", "Buyer option period expired without exercise of rights."),
    ("availability_status", "available", "booked", "Term sheet executed with licensed distributor.")
]

def generate_pricing(title_title: str, genres: list[str], terr_code: str, rights_code: str) -> Decimal:
    """Generate realistic B2B licensing valuation based on title profile, genre, territory and platform."""
    t_low = title_title.lower()
    
    # Tier 1: Massive Global Blockbusters (Spider-Man, Avengers, Dune, Toxic, War 2)
    is_mega = any(k in t_low for k in ["spider-man", "avengers", "dune", "superman", "gladiator", "deadpool", "toy story", "war", "toxic", "alpha"])
    is_horror = any(k in t_low for k in ["scream", "evil dead", "conjuring", "heretic", "horror", "bhooth"])
    
    if is_mega:
        base_usd = random.randint(12_000_000, 35_000_000) if rights_code == "THEATRICAL" else random.randint(8_000_000, 20_000_000)
    elif is_horror:
        base_usd = random.randint(3_000_000, 8_000_000) if rights_code == "THEATRICAL" else random.randint(1_500_000, 4_500_000)
    elif "Action" in genres:
        base_usd = random.randint(4_000_000, 12_000_000) if rights_code == "THEATRICAL" else random.randint(2_500_000, 7_000_000)
    else:
        base_usd = random.randint(1_500_000, 5_000_000) if rights_code == "THEATRICAL" else random.randint(800_000, 2_500_000)
        
    # Scale by platform
    if rights_code == "AVOD":
        base_usd = int(base_usd * 0.35)
    elif rights_code == "LINEAR":
        base_usd = int(base_usd * 0.50)

    # Scale by territory
    if terr_code == "US":
        val = base_usd
    elif terr_code == "CA":
        val = int(base_usd * 0.20 * 1.35) # CAD
    elif terr_code == "GB":
        val = int(base_usd * 0.25 * 0.78) # GBP
    elif terr_code == "AE":
        val = int(base_usd * 0.12 * 3.67) # AED
    elif terr_code == "IN":
        val = int(base_usd * 0.30 * 84.0) # INR
    else:
        val = int(base_usd * 0.10)
        
    return Decimal(val)

def main():
    db = SessionLocal()

    print("==================================================")
    print("STEP 1: Analyzing Titles and Existing Rights Coverage")
    print("==================================================")

    all_titles = db.query(Title).order_by(Title.id).all()
    print(f"Total catalog titles in database: {len(all_titles)}")

    territories = {t.code: t.id for t in db.query(Territory).all()}
    rights_types = {rt.code: rt.id for rt in db.query(RightsTypeLookup).all()}

    target_territories = ["US", "CA", "GB", "IN", "AE"]
    target_platforms = ["THEATRICAL", "SVOD", "AVOD", "LINEAR"]
    platform_id_map = {
        "SVOD": 1,
        "AVOD": 2,
        "LINEAR": 3,
        "THEATRICAL": 5
    }

    # Populate rights for ALL active titles (all 426 movies)
    titles_to_populate = all_titles
    print(f"Total active catalog titles requiring comprehensive real-life rights data: {len(titles_to_populate)}")

    print("\n==================================================")
    print("STEP 2: Cleaning Existing Rights Units & Preparing Comprehensive Records")
    print("==================================================")

    # Delete all old / placeholder records to create a 100% complete, synchronized matrix
    deleted_eval = db.execute(text("DELETE FROM rights_evaluation_log;")).rowcount
    deleted_audit = db.execute(text("DELETE FROM rights_audit_log;")).rowcount
    deleted_records = db.execute(text("DELETE FROM rights_records;")).rowcount
    deleted_avail = db.execute(text("DELETE FROM rights_availability;")).rowcount
    deleted_units = db.execute(text("DELETE FROM rights_units;")).rowcount
    db.commit()
    print(f"Cleaned {deleted_units} rights units, {deleted_avail} availability records, {deleted_records} rights records, {deleted_audit} audit rows, and {deleted_eval} evaluation rows.")

    print("\n==================================================")
    print("STEP 3: Populating Real-Life Rights Units, Availability & CRM Rights Records for All 426 Titles")
    print("==================================================")

    created_units_count = 0
    created_records_count = 0
    created_avail_count = 0

    today = date(2026, 9, 2)
    sync_time = datetime(2026, 9, 2, 12, 0, 0)
    data_version = "real-data-v20260902-expanded"

    # We will record some rights_record_ids for audit logging
    created_record_ids_for_audit = []

    for t_idx, t in enumerate(titles_to_populate, 1):
        t_genres = t.genres if isinstance(t.genres, list) else ["Action"]
        t_lang = t.master_language or "English"

        for terr_code in target_territories:
            terr_id = territories[terr_code]
            terr_curr = CURRENCY_BY_TERRITORY[terr_code]
            buyers_pool = BUYERS_BY_TERRITORY[terr_code]

            for plat_code in target_platforms:
                rt_id = rights_types[plat_code]

                # Realistic distribution statuses:
                # 76% Available, 12% Booked, 7% Reserved, 5% On Hold
                roll = random.random()
                if roll < 0.76:
                    unit_status = "Active"
                    avail_status = "available"
                    res_state = "AVAILABLE"
                    res_reason = f"Rights are currently available for {plat_code} in {terr_code}. Confirmed by studio distribution schedule."
                    buyer_licensee = "TBD / Open for Bidding"
                    reserved_deal = None
                    booked_deal = None
                    hold_exp = None
                    blocked_reason = None
                elif roll < 0.88:
                    unit_status = "Active"
                    avail_status = "booked"
                    res_state = "SOLD"
                    buyer_licensee = random.choice(buyers_pool)
                    booked_deal = f"DEAL-2026-{terr_code}-{random.randint(1000, 9999)}"
                    res_reason = f"Exclusively licensed to {buyer_licensee} under deal {booked_deal}."
                    reserved_deal = None
                    hold_exp = None
                    blocked_reason = None
                elif roll < 0.95:
                    unit_status = "Active"
                    avail_status = "reserved"
                    res_state = "HELD"
                    buyer_licensee = random.choice(buyers_pool)
                    reserved_deal = f"DEAL-OPT-2026-{random.randint(1000, 9999)}"
                    hold_exp = datetime.utcnow() + timedelta(days=random.randint(14, 45))
                    res_reason = f"Option hold active for {buyer_licensee} under term sheet {reserved_deal}."
                    booked_deal = None
                    blocked_reason = None
                else:
                    unit_status = "On Hold"
                    avail_status = "on_hold"
                    res_state = "HELD"
                    buyer_licensee = random.choice(buyers_pool)
                    res_reason = f"Held in reserve. Prior window holdback in effect for {terr_code}."
                    reserved_deal = None
                    booked_deal = None
                    hold_exp = datetime.utcnow() + timedelta(days=60)
                    blocked_reason = "Active exclusive theatrical distribution holdback"

                # Window Dates & Window Types
                if plat_code == "THEATRICAL":
                    win_type = "Pay-0 (Theatrical)"
                    valid_start = today - timedelta(days=random.randint(30, 180))
                    valid_end = valid_start + timedelta(days=random.randint(180, 365))
                    holdback = 0
                    duration_yrs = 1
                    is_exclusive = True
                elif plat_code == "SVOD":
                    win_type = "Pay-1 Digital"
                    valid_start = today - timedelta(days=random.randint(10, 60))
                    valid_end = valid_start + timedelta(days=365 * random.randint(2, 4))
                    holdback = 45
                    duration_yrs = random.randint(2, 4)
                    is_exclusive = True
                elif plat_code == "AVOD":
                    win_type = "Pay-2 AVOD"
                    valid_start = today + timedelta(days=random.randint(30, 90))
                    valid_end = valid_start + timedelta(days=365 * random.randint(3, 5))
                    holdback = 120
                    duration_yrs = random.randint(3, 5)
                    is_exclusive = False
                else: # LINEAR
                    win_type = "Linear / Free TV"
                    valid_start = today + timedelta(days=random.randint(60, 180))
                    valid_end = valid_start + timedelta(days=365 * random.randint(3, 5))
                    holdback = 180
                    duration_yrs = random.randint(3, 5)
                    is_exclusive = False

                price_val = generate_pricing(t.title, t_genres, terr_code, plat_code)
                contract_no = f"CTR-2026-{t.id:04d}-{terr_code}-{plat_code[:3]}"
                contract_name = f"{t.title} — {terr_code} — {plat_code}"
                restriction_text = random.choice(RESTRICTIONS)

                # 1. Insert RightsUnit
                ru = RightsUnit(
                    title_id=t.id,
                    contract_id=contract_no,
                    territory_id=terr_id,
                    rights_type_id=rt_id,
                    window_type=win_type,
                    valid_from=valid_start,
                    valid_to=valid_end,
                    exclusivity=is_exclusive,
                    language=t_lang,
                    duration_years=duration_yrs,
                    holdback_days=holdback,
                    licensee_type="Direct" if is_exclusive else "Sub-licensed",
                    licensee_company_id=buyer_licensee,
                    price=price_val,
                    currency=terr_curr,
                    data_type="Confirmed",
                    status=unit_status,
                    source_rights_id=f"SR-{contract_no}",
                    platform_id=platform_id_map[plat_code],
                    created_by="system_rights_sync",
                    created_at=sync_time,
                    updated_at=sync_time,
                    version=1
                )
                db.add(ru)
                db.flush()
                created_units_count += 1

                # 2. Insert RightsAvailability
                ra = RightsAvailability(
                    rights_id=ru.id,
                    availability_status=avail_status,
                    reserved_for_deal_id=reserved_deal,
                    booked_for_deal_id=booked_deal,
                    hold_expiry=hold_exp,
                    available_from=valid_start,
                    available_until=valid_end,
                    blocked_reason=blocked_reason,
                    last_checked_at=sync_time
                )
                db.add(ra)
                created_avail_count += 1

                rr_status = "available" if avail_status == "available" else ("sold" if avail_status == "booked" else "held")

                # 3. Insert RightsRecord (The enterprise CRM synchronized view)
                rr = RightsRecord(
                    title_id=t.id,
                    territory_id=terr_id,
                    platform_id=platform_id_map[plat_code],
                    crm_contract_no=contract_no,
                    crm_contract_name=contract_name,
                    rights_type=plat_code,
                    status=rr_status,
                    exclusivity="Exclusive" if is_exclusive else "Non-Exclusive",
                    window_start=valid_start,
                    window_end=valid_end,
                    currency=terr_curr,
                    total_amount=price_val,
                    sublicensing="Allowed" if not is_exclusive else "Not Allowed",
                    restriction=restriction_text,
                    is_multiple_runs=False if plat_code == "THEATRICAL" else True,
                    total_run=1 if plat_code == "THEATRICAL" else (999 if "VOD" in plat_code else 4),
                    synced_at=sync_time,
                    version=1,
                    rights_raw=plat_code.capitalize(),
                    countries_raw=terr_code,
                    resolution_state=res_state,
                    resolution_reason=res_reason,
                    rights_data_version=data_version,
                    source_rights_id=f"SR-{contract_no}",
                    window_type=win_type,
                    duration_years=duration_yrs,
                    holdback_days=holdback,
                    buyer_licensee=buyer_licensee,
                    data_type="Confirmed - Studio Schedule"
                )
                db.add(rr)
                db.flush()
                created_records_count += 1

                if random.random() < 0.05:
                    created_record_ids_for_audit.append(rr.id)

        if t_idx % 40 == 0:
            db.commit()
            print(f"  Populated rights for {t_idx}/{len(titles_to_populate)} titles ({created_units_count} units, {created_records_count} CRM records)...")

    db.commit()
    print(f"\nSUCCESS! Created:")
    print(f"  - {created_units_count} RightsUnit records")
    print(f"  - {created_avail_count} RightsAvailability records")
    print(f"  - {created_records_count} RightsRecord CRM records")

    print("\n==================================================")
    print("STEP 4: Populating Rights Audit Log (Historical Contract Changes)")
    print("==================================================")

    created_audit_logs = 0
    operators = ["sarah.jenkins@studio-rights.com", "michael.chang@rights-ops.com", "system_crm_sync", "priya.sharma@distribution.in"]

    for r_id in created_record_ids_for_audit:
        field_name, old_v, new_v, reason = random.choice(CHANGE_REASONS)
        op = random.choice(operators)
        audit_time = sync_time - timedelta(days=random.randint(1, 30))
        
        log_entry = RightsAuditLog(
            rights_record_id=r_id,
            field_changed=field_name,
            old_value=old_v,
            new_value=new_v,
            changed_by=op,
            changed_at=audit_time,
            change_reason=reason
        )
        db.add(log_entry)
        created_audit_logs += 1

    db.commit()
    print(f"Populated {created_audit_logs} realistic rights audit log entries in 'rights_audit_log'.")

    print("\n==================================================")
    print("STEP 5: Populating Rights Evaluation Log (Audit Trail of Buyer Requests)")
    print("==================================================")

    sample_eval_briefs = [
        {"terr": "US", "plat": "THEATRICAL", "type": "THEATRICAL", "req_id": uuid.uuid4()},
        {"terr": "US", "plat": "SVOD", "type": "SVOD", "req_id": uuid.uuid4()},
        {"terr": "CA", "plat": "THEATRICAL", "type": "THEATRICAL", "req_id": uuid.uuid4()},
        {"terr": "GB", "plat": "THEATRICAL", "type": "THEATRICAL", "req_id": uuid.uuid4()},
        {"terr": "IN", "plat": "SVOD", "type": "SVOD", "req_id": uuid.uuid4()},
        {"terr": "AE", "plat": "THEATRICAL", "type": "THEATRICAL", "req_id": uuid.uuid4()},
    ]

    created_eval_logs = 0
    # Create realistic evaluation traces for a sample of titles across these buyer sessions
    sample_evaluated_titles = random.sample(all_titles, min(60, len(all_titles)))

    for b in sample_eval_briefs:
        for t in sample_evaluated_titles:
            # Query matching rights record
            match_rr = db.query(RightsRecord).filter(
                RightsRecord.title_id == t.id,
                RightsRecord.rights_type == b["type"]
            ).first()

            if match_rr and match_rr.status == "available":
                res_state = "AVAILABLE"
                res_reason = f"Title {t.title} is available for {b['type']} in {b['terr']}."
                rr_id = match_rr.id
                ctr_no = match_rr.crm_contract_no
            elif match_rr and match_rr.status == "booked":
                res_state = "SOLD"
                res_reason = f"Title {t.title} is already exclusively licensed to {match_rr.buyer_licensee}."
                rr_id = match_rr.id
                ctr_no = match_rr.crm_contract_no
            else:
                res_state = "NO_RIGHTS"
                res_reason = f"No active rights agreement found for {b['terr']} / {b['plat']}."
                rr_id = None
                ctr_no = None

            eval_entry = RightsEvaluationLog(
                request_id=b["req_id"],
                eval_time=sync_time - timedelta(minutes=random.randint(5, 300)),
                territory_code=b["terr"],
                platform_code=b["plat"],
                rights_type_requested=b["type"],
                window_start_requested=today,
                window_end_requested=today + timedelta(days=365),
                title_id=t.id,
                title_name=t.title,
                crm_contract_no=ctr_no,
                resolution_state=res_state,
                resolution_reason=res_reason,
                rights_data_version=data_version,
                rights_record_id=rr_id
            )
            db.add(eval_entry)
            created_eval_logs += 1

    db.commit()
    print(f"Populated {created_eval_logs} evaluation log entries in 'rights_evaluation_log'.")

    print("\n==================================================")
    print("STEP 6: Final Verification Across All Rights Tables")
    print("==================================================")

    tables = ['rights_units', 'rights_availability', 'rights_records', 'rights_audit_log', 'rights_evaluation_log', 'rights_type_lookup']
    for tbl in tables:
        cnt = db.execute(text(f"SELECT count(*) FROM {tbl};")).scalar()
        print(f"  * {tbl}: {cnt:,} rows")

    db.close()

if __name__ == "__main__":
    main()
