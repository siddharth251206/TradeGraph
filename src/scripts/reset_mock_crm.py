"""
Reset the mock CRM with a richer dataset that exercises all rights scenarios.

Scenarios covered:
  1. Available title (valid window, AE, SVOD)
  2. SOLD title (contract_status = 'Sold')
  3. HELD/Pending title
  4. Expired rights window
  5. Future rights (window starts next month)
  6. Wrong territory (only India, not AE)
  7. Blocked restriction
  8. Exclusive rights
  9. Non-exclusive rights
  10. Series with episode range

Run: python -m src.scripts.reset_mock_crm
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

import psycopg2
from datetime import date, timedelta

TODAY = date.today()
PAST = TODAY - timedelta(days=30)
FAR_PAST = TODAY - timedelta(days=400)
FUTURE_START = TODAY + timedelta(days=60)
FUTURE_END = TODAY + timedelta(days=730)
FAR_FUTURE = TODAY + timedelta(days=1095)  # 3 years

CRM_URL = "postgresql://rec_user:changeme@localhost:5432/crm_db"

CONTRACTS = [
    # 1. Fully AVAILABLE — AE, SVOD, exclusive, valid window
    {
        "contract_no": "CTR-2026-001",
        "contract_name": "Jawan SVOD MENA",
        "contract_status": "Active",
        "title_name": "Jawan",           # matches crm_title_name in titles table
        "title_type": "Movie",
        "genre": "Action, Thriller",
        "rights": "SVOD",
        "countries": "AE, SA, KW",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Exclusive",
        "currency_name": "USD",
        "total_amount": 500000.00,
    },
    # 2. SOLD — URI in AE/SVOD
    {
        "contract_no": "CTR-2026-002",
        "contract_name": "URI SVOD MENA",
        "contract_status": "Sold",
        "title_name": "Uri",             # matches crm_title_name
        "title_type": "Movie",
        "genre": "Action",
        "rights": "SVOD, AVOD",
        "countries": "AE, SA",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Exclusive",
        "currency_name": "USD",
        "total_amount": 200000.00,
    },
    # 3. HELD — DDLJ pending approval
    {
        "contract_no": "CTR-2026-003",
        "contract_name": "DDLJ AE SVOD",
        "contract_status": "On Hold",
        "title_name": "DDLJ",           # matches crm_title_name
        "title_type": "Movie",
        "genre": "Romance",
        "rights": "SVOD",
        "countries": "AE",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 100000.00,
    },
    # 4. EXPIRED — Border rights ended last month
    {
        "contract_no": "CTR-2026-004",
        "contract_name": "Border MENA Expired",
        "contract_status": "Active",
        "title_name": "Border",         # matches crm_title_name
        "title_type": "Movie",
        "genre": "Action, War",
        "rights": "SVOD",
        "countries": "AE",
        "rights_from": str(FAR_PAST),
        "rights_to": str(PAST),         # ended in the past
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 50000.00,
    },
    # 5. FUTURE — Pathaan rights don't start for 60 days
    {
        "contract_no": "CTR-2026-005",
        "contract_name": "Pathaan AE Future",
        "contract_status": "Active",
        "title_name": "Pathaan",        # matches crm_title_name
        "title_type": "Movie",
        "genre": "Action, Spy",
        "rights": "SVOD",
        "countries": "AE",
        "rights_from": str(FUTURE_START),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Exclusive",
        "currency_name": "USD",
        "total_amount": 300000.00,
    },
    # 6. WRONG TERRITORY — 3_Idiots only has India rights, not AE
    {
        "contract_no": "CTR-2026-006",
        "contract_name": "3 Idiots India SVOD",
        "contract_status": "Active",
        "title_name": "3_Idiots",       # matches crm_title_name
        "title_type": "Movie",
        "genre": "Comedy, Drama",
        "rights": "SVOD",
        "countries": "IN",              # India only, not AE
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Exclusive",
        "currency_name": "INR",
        "total_amount": 5000000.00,
    },
    # 7. BLOCKED RESTRICTION — Brahmastra
    {
        "contract_no": "CTR-2026-007",
        "contract_name": "Brahmastra AE Restricted",
        "contract_status": "Active",
        "title_name": "Brahmastra",     # matches crm_title_name
        "title_type": "Movie",
        "genre": "Fantasy, Action",
        "rights": "SVOD",
        "countries": "AE",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "restriction": "Not available for platforms without CBFC certification",
        "currency_name": "USD",
        "total_amount": 150000.00,
    },
    # 8. AVAILABLE — Hera_Pheri, Non-Exclusive, multi-territory
    {
        "contract_no": "CTR-2026-008",
        "contract_name": "Hera Pheri Global",
        "contract_status": "Active",
        "title_name": "Hera_Pheri",     # matches crm_title_name
        "title_type": "Movie",
        "genre": "Comedy",
        "rights": "SVOD, AVOD",
        "countries": "AE, GB, US",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 80000.00,
    },
    # 9. AVAILABLE on LINEAR only — Koi_Mil_Gaya
    {
        "contract_no": "CTR-2026-009",
        "contract_name": "Koi Mil Gaya AE Linear",
        "contract_status": "Active",
        "title_name": "Koi_Mil_Gaya",   # matches crm_title_name
        "title_type": "Movie",
        "genre": "Sci-Fi, Family",
        "rights": "Linear",
        "countries": "AE",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 60000.00,
    },
    # 10. AVAILABLE — K3G, SVOD, multi-territory
    {
        "contract_no": "CTR-2026-010",
        "contract_name": "K3G AE SVOD",
        "contract_status": "Active",
        "title_name": "K3G",            # matches crm_title_name
        "title_type": "Movie",
        "genre": "Romance, Family",
        "rights": "SVOD",
        "countries": "AE, SA, QA",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Exclusive",
        "currency_name": "USD",
        "total_amount": 250000.00,
    },
    # --- EXPANDED COVERAGE: wider territories + platforms ---
    # 11. Hera_Pheri — India SVOD
    {
        "contract_no": "CTR-2026-011",
        "contract_name": "Hera Pheri India SVOD",
        "contract_status": "Active",
        "title_name": "Hera_Pheri",
        "title_type": "Movie",
        "genre": "Comedy",
        "rights": "SVOD",
        "countries": "IN",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 50000.00,
    },
    # 12. K3G — India + UK SVOD
    {
        "contract_no": "CTR-2026-012",
        "contract_name": "K3G India UK SVOD",
        "contract_status": "Active",
        "title_name": "K3G",
        "title_type": "Movie",
        "genre": "Romance, Family",
        "rights": "SVOD, AVOD",
        "countries": "IN, GB",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 80000.00,
    },
    # 13. Koi_Mil_Gaya — India + UK SVOD
    {
        "contract_no": "CTR-2026-013",
        "contract_name": "Koi Mil Gaya India UK SVOD",
        "contract_status": "Active",
        "title_name": "Koi_Mil_Gaya",
        "title_type": "Movie",
        "genre": "Sci-Fi, Family",
        "rights": "SVOD, AVOD",
        "countries": "IN, GB",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 40000.00,
    },
    # 14. Brahmastra — India SVOD (domestic rights)
    {
        "contract_no": "CTR-2026-014",
        "contract_name": "Brahmastra India SVOD",
        "contract_status": "Active",
        "title_name": "Brahmastra",
        "title_type": "Movie",
        "genre": "Fantasy, Action",
        "rights": "SVOD",
        "countries": "IN",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "INR",
        "total_amount": 8000000.00,
    },
    # 15. DDLJ — AE + IN SVOD (once hold resolved)
    {
        "contract_no": "CTR-2026-015",
        "contract_name": "DDLJ India SVOD",
        "contract_status": "Active",
        "title_name": "DDLJ",
        "title_type": "Movie",
        "genre": "Romance",
        "rights": "SVOD",
        "countries": "IN, GB",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 60000.00,
    },
    # 16. 3_Idiots — UK SVOD (separate GB deal)
    {
        "contract_no": "CTR-2026-016",
        "contract_name": "3 Idiots UK SVOD",
        "contract_status": "Active",
        "title_name": "3_Idiots",
        "title_type": "Movie",
        "genre": "Comedy, Drama",
        "rights": "SVOD",
        "countries": "GB",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "GBP",
        "total_amount": 40000.00,
    },
    # 17. Hera_Pheri — AVOD Nigeria
    {
        "contract_no": "CTR-2026-017",
        "contract_name": "Hera Pheri Nigeria AVOD",
        "contract_status": "Active",
        "title_name": "Hera_Pheri",
        "title_type": "Movie",
        "genre": "Comedy",
        "rights": "AVOD",
        "countries": "NG, KE",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 15000.00,
    },
    # 18. K3G — Nigeria AVOD
    {
        "contract_no": "CTR-2026-018",
        "contract_name": "K3G Nigeria AVOD",
        "contract_status": "Active",
        "title_name": "K3G",
        "title_type": "Movie",
        "genre": "Romance, Family",
        "rights": "AVOD",
        "countries": "NG, KE",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 10000.00,
    },
    # 19. Jawan — SA PAY_TV
    {
        "contract_no": "CTR-2026-019",
        "contract_name": "Jawan SA PayTV",
        "contract_status": "Active",
        "title_name": "Jawan",
        "title_type": "Movie",
        "genre": "Action, Thriller",
        "rights": "PAY_TV",
        "countries": "SA, KW, QA, BH",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 180000.00,
    },
    # 20. K3G — SA PAY_TV
    {
        "contract_no": "CTR-2026-020",
        "contract_name": "K3G SA PayTV",
        "contract_status": "Active",
        "title_name": "K3G",
        "title_type": "Movie",
        "genre": "Romance, Family",
        "rights": "PAY_TV",
        "countries": "SA, KW",
        "rights_from": str(PAST),
        "rights_to": str(FAR_FUTURE),
        "exclusivity": "Non-Exclusive",
        "currency_name": "USD",
        "total_amount": 90000.00,
    },
]


def reset_mock_crm():
    print("Resetting mock CRM with full rights scenario dataset...")
    conn = psycopg2.connect(CRM_URL)
    cur = conn.cursor()

    cur.execute("TRUNCATE TABLE contracts CASCADE")
    cur.execute("TRUNCATE TABLE deals CASCADE")

    for c in CONTRACTS:
        cur.execute("""
            INSERT INTO contracts (
                contract_no, contract_name, contract_status,
                title_name, title_type, genre,
                rights, countries, rights_from, rights_to,
                exclusivity, restriction, currency_name, total_amount
            ) VALUES (
                %(contract_no)s, %(contract_name)s, %(contract_status)s,
                %(title_name)s, %(title_type)s, %(genre)s,
                %(rights)s, %(countries)s, %(rights_from)s, %(rights_to)s,
                %(exclusivity)s, %(restriction)s, %(currency_name)s, %(total_amount)s
            )
        """, {
            "contract_no": c["contract_no"],
            "contract_name": c["contract_name"],
            "contract_status": c["contract_status"],
            "title_name": c["title_name"],
            "title_type": c["title_type"],
            "genre": c["genre"],
            "rights": c["rights"],
            "countries": c["countries"],
            "rights_from": c["rights_from"],
            "rights_to": c["rights_to"],
            "exclusivity": c["exclusivity"],
            "restriction": c.get("restriction"),
            "currency_name": c["currency_name"],
            "total_amount": c["total_amount"],
        })

    conn.commit()
    cur.close()
    conn.close()
    print(f"  Inserted {len(CONTRACTS)} contracts covering all rights scenarios.")
    print("Done.")


if __name__ == "__main__":
    reset_mock_crm()
