"""
Seed buyer accounts and profiles for local testing.

Creates:
  - 5 buyer accounts (representative broadcasters / OTT platforms)
  - Buyer profiles with genre preferences and deal history for each
  - One cold-start buyer with no profile (exercises cold-start path)

Run: python -m src.scripts.seed_buyer_accounts
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from datetime import date, datetime
from src.db.session import SessionLocal
from src.db.models import BuyerAccount, BuyerProfile

BUYER_ACCOUNTS = [
    {
        "name": "MBC Group",
        "account_type": "broadcaster",
        "primary_territories": ["AE", "SA", "KW", "BH", "QA"],
        "primary_platforms": ["LINEAR", "SVOD"],
        "typical_budget_low": 100_000.0,
        "typical_budget_high": 500_000.0,
        "notes": "MENA broadcaster. Prefers action, drama, family titles. High star-power focus.",
    },
    {
        "name": "ZEE5",
        "account_type": "ott_platform",
        "primary_territories": ["IN", "AE", "GB"],
        "primary_platforms": ["SVOD"],
        "typical_budget_low": 50_000.0,
        "typical_budget_high": 300_000.0,
        "notes": "OTT platform. Strong Bollywood / Hindi content preference.",
    },
    {
        "name": "Prime Africa",
        "account_type": "ott_platform",
        "primary_territories": ["NG", "KE", "ZA"],
        "primary_platforms": ["AVOD", "SVOD"],
        "typical_budget_low": 10_000.0,
        "typical_budget_high": 80_000.0,
        "notes": "African OTT. Romance and family content. Budget-conscious.",
    },
    {
        "name": "OSN",
        "account_type": "broadcaster",
        "primary_territories": ["AE", "SA", "EG"],
        "primary_platforms": ["PAY_TV", "SVOD"],
        "typical_budget_low": 200_000.0,
        "typical_budget_high": 1_000_000.0,
        "notes": "Premium pay-TV. High-value deals. Prefers exclusive, premium action content.",
    },
    # Cold-start buyer — no profile, no deal history
    {
        "name": "New Buyer Corp",
        "account_type": "distributor",
        "primary_territories": ["SG", "MY"],
        "primary_platforms": ["SVOD"],
        "typical_budget_low": None,
        "typical_budget_high": None,
        "notes": "First-time buyer. No deal history (cold-start scenario).",
    },
]

# Genre preferences for buyers that have deal history
# Keys must match genre strings used in the catalog
BUYER_PROFILES = {
    "MBC Group": {
        "genre_preferences": {"Action": 0.85, "Drama": 0.70, "Thriller": 0.60, "Family": 0.40},
        "avg_deal_price": 250_000.0,
        "total_deals": 12,
        "last_deal_date": date(2026, 6, 15),
    },
    "ZEE5": {
        "genre_preferences": {"Drama": 0.90, "Romance": 0.75, "Action": 0.50, "Comedy": 0.65},
        "avg_deal_price": 120_000.0,
        "total_deals": 8,
        "last_deal_date": date(2026, 7, 1),
    },
    "Prime Africa": {
        "genre_preferences": {"Romance": 0.80, "Family": 0.75, "Comedy": 0.60, "Drama": 0.55},
        "avg_deal_price": 35_000.0,
        "total_deals": 5,
        "last_deal_date": date(2026, 5, 20),
    },
    "OSN": {
        "genre_preferences": {"Action": 0.90, "Thriller": 0.80, "Drama": 0.55, "War": 0.40},
        "avg_deal_price": 450_000.0,
        "total_deals": 20,
        "last_deal_date": date(2026, 8, 1),
    },
    # "New Buyer Corp" has no profile — cold-start
}


def seed_buyers():
    db = SessionLocal()
    try:
        # Clear existing buyers and profiles
        db.query(BuyerProfile).delete()
        db.query(BuyerAccount).delete()
        db.commit()

        account_map = {}
        for acc_data in BUYER_ACCOUNTS:
            acc = BuyerAccount(**acc_data)
            db.add(acc)
            db.flush()
            account_map[acc_data["name"]] = acc.id
            print(f"  Created buyer: {acc_data['name']} (id={acc.id})")

        db.commit()

        # Seed profiles for buyers with deal history
        for name, profile_data in BUYER_PROFILES.items():
            account_id = account_map.get(name)
            if not account_id:
                print(f"  WARN: No account found for {name!r}")
                continue

            profile = BuyerProfile(
                account_id=account_id,
                genre_preferences=profile_data["genre_preferences"],
                avg_deal_price=profile_data["avg_deal_price"],
                avg_deal_currency="USD",
                total_deals=profile_data["total_deals"],
                last_deal_date=profile_data["last_deal_date"],
                profile_version=1,
                computed_at=datetime.utcnow(),
            )
            db.add(profile)
            print(f"  Created profile for: {name}")

        db.commit()
        print(f"\nDone. {len(BUYER_ACCOUNTS)} buyer accounts, {len(BUYER_PROFILES)} buyer profiles seeded.")
        print(f"Cold-start buyer: 'New Buyer Corp' (no profile)")

    finally:
        db.close()


if __name__ == "__main__":
    print("Seeding buyer accounts and profiles...")
    seed_buyers()
