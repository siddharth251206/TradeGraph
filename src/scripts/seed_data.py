"""
Seed data — territories and platforms.

Run after `alembic upgrade head` to populate reference tables.
Usage: python -m src.scripts.seed_data
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from src.db.session import SessionLocal
from src.db.models import Territory, Platform


# 28 geographies (from architecture doc)
TERRITORIES = [
    # South Asia
    {"id": 1,  "code": "IN", "name": "India",               "region": "South Asia",   "tier": 1},
    {"id": 2,  "code": "PK", "name": "Pakistan",            "region": "South Asia",   "tier": 2},
    {"id": 3,  "code": "LK", "name": "Sri Lanka",           "region": "South Asia",   "tier": 3},
    {"id": 4,  "code": "BD", "name": "Bangladesh",          "region": "South Asia",   "tier": 3},
    # MENA
    {"id": 5,  "code": "AE", "name": "United Arab Emirates","region": "MENA",         "tier": 1},
    {"id": 6,  "code": "SA", "name": "Saudi Arabia",        "region": "MENA",         "tier": 1},
    {"id": 7,  "code": "KW", "name": "Kuwait",              "region": "MENA",         "tier": 2},
    {"id": 8,  "code": "BH", "name": "Bahrain",             "region": "MENA",         "tier": 2},
    {"id": 9,  "code": "QA", "name": "Qatar",               "region": "MENA",         "tier": 2},
    {"id": 10, "code": "OM", "name": "Oman",                "region": "MENA",         "tier": 2},
    {"id": 11, "code": "EG", "name": "Egypt",               "region": "MENA",         "tier": 2},
    {"id": 12, "code": "JO", "name": "Jordan",              "region": "MENA",         "tier": 3},
    {"id": 13, "code": "LB", "name": "Lebanon",             "region": "MENA",         "tier": 3},
    # Africa
    {"id": 14, "code": "NG", "name": "Nigeria",             "region": "Africa",       "tier": 2},
    {"id": 15, "code": "KE", "name": "Kenya",               "region": "Africa",       "tier": 2},
    {"id": 16, "code": "ZA", "name": "South Africa",        "region": "Africa",       "tier": 2},
    # North America
    {"id": 17, "code": "US", "name": "United States",       "region": "North America","tier": 1},
    {"id": 18, "code": "CA", "name": "Canada",              "region": "North America","tier": 1},
    # Europe
    {"id": 19, "code": "GB", "name": "United Kingdom",      "region": "Europe",       "tier": 1},
    {"id": 20, "code": "DE", "name": "Germany",             "region": "Europe",       "tier": 1},
    {"id": 21, "code": "FR", "name": "France",              "region": "Europe",       "tier": 1},
    # Southeast Asia
    {"id": 22, "code": "SG", "name": "Singapore",           "region": "Southeast Asia","tier": 1},
    {"id": 23, "code": "MY", "name": "Malaysia",            "region": "Southeast Asia","tier": 2},
    {"id": 24, "code": "ID", "name": "Indonesia",           "region": "Southeast Asia","tier": 2},
    {"id": 25, "code": "PH", "name": "Philippines",         "region": "Southeast Asia","tier": 2},
    {"id": 26, "code": "TH", "name": "Thailand",            "region": "Southeast Asia","tier": 2},
    # Pacific
    {"id": 27, "code": "AU", "name": "Australia",           "region": "Pacific",      "tier": 1},
    # East Asia
    {"id": 28, "code": "HK", "name": "Hong Kong",           "region": "East Asia",    "tier": 2},
]

PLATFORMS = [
    {"id": 1, "code": "SVOD",       "name": "Subscription Video on Demand"},
    {"id": 2, "code": "AVOD",       "name": "Ad-Supported Video on Demand"},
    {"id": 3, "code": "LINEAR",     "name": "Linear / Free-to-Air TV"},
    {"id": 4, "code": "PAY_TV",     "name": "Pay TV / Cable"},
    {"id": 5, "code": "THEATRICAL", "name": "Theatrical / Cinema"},
    {"id": 6, "code": "FAST",       "name": "Free Ad-Supported Streaming TV"},
]


def seed(db):
    print("Seeding territories...")
    for t in TERRITORIES:
        existing = db.query(Territory).filter(Territory.id == t["id"]).first()
        if not existing:
            db.add(Territory(**t))
    db.commit()
    print(f"  {len(TERRITORIES)} territories OK")

    print("Seeding platforms...")
    for p in PLATFORMS:
        existing = db.query(Platform).filter(Platform.id == p["id"]).first()
        if not existing:
            db.add(Platform(**p))
    db.commit()
    print(f"  {len(PLATFORMS)} platforms OK")

    print("Seed complete.")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
