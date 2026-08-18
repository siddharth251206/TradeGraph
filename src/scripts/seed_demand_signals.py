"""
Seed demand signals for the 10 demo titles across territories.

We have no live external API adapters yet, so we seed realistic
demand data directly. Each signal is time-stamped and geography-specific
so the freshness and territory logic in Stage 4 can be properly exercised.

Run: python -m src.scripts.seed_demand_signals
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from datetime import datetime, timedelta
from src.db.session import SessionLocal
from src.db.models import Title, DemandSignal, DemandFeature

import random

NOW = datetime.utcnow()

# Demand profiles: (title_crm_name, territory, signals)
# search_interest: Google Trends-style 0-100
# youtube_views: relative popularity 0-1
# imdb_rating: 0-10
# composite_score: pre-computed 0-1

DEMAND_DATA = [
    # Jawan — huge in AE and SA, moderate IN
    ("Jawan",        "AE", 88, 0.90, 8.2, 0.87),
    ("Jawan",        "SA", 80, 0.85, 8.2, 0.82),
    ("Jawan",        "IN", 95, 0.95, 8.2, 0.93),
    ("Jawan",        "GB", 50, 0.55, 8.2, 0.52),

    # Uri — very popular in IN, good in AE
    ("Uri",          "AE", 65, 0.70, 8.4, 0.70),
    ("Uri",          "IN", 90, 0.92, 8.4, 0.91),

    # DDLJ — nostalgia-driven, strong everywhere
    ("DDLJ",         "AE", 72, 0.75, 8.1, 0.73),
    ("DDLJ",         "IN", 80, 0.80, 8.1, 0.79),
    ("DDLJ",         "GB", 60, 0.65, 8.1, 0.62),

    # Border — moderate, old film
    ("Border",       "AE", 45, 0.40, 7.5, 0.42),
    ("Border",       "IN", 70, 0.65, 7.5, 0.67),

    # Pathaan — very high demand
    ("Pathaan",      "AE", 85, 0.88, 7.5, 0.84),
    ("Pathaan",      "SA", 80, 0.82, 7.5, 0.80),
    ("Pathaan",      "IN", 92, 0.93, 7.5, 0.91),

    # 3_Idiots — evergreen, strong in IN, decent global
    ("3_Idiots",     "IN", 75, 0.72, 8.4, 0.73),
    ("3_Idiots",     "AE", 55, 0.55, 8.4, 0.55),
    ("3_Idiots",     "GB", 60, 0.62, 8.4, 0.61),

    # Brahmastra — polarized, high AE fantasy audience
    ("Brahmastra",   "AE", 60, 0.65, 6.0, 0.60),
    ("Brahmastra",   "IN", 65, 0.60, 6.0, 0.61),

    # Hera_Pheri — cult comedy, great globally
    ("Hera_Pheri",   "AE", 70, 0.72, 8.2, 0.70),
    ("Hera_Pheri",   "IN", 78, 0.75, 8.2, 0.76),
    ("Hera_Pheri",   "GB", 65, 0.68, 8.2, 0.66),

    # Koi_Mil_Gaya — family sci-fi, solid
    ("Koi_Mil_Gaya", "AE", 48, 0.50, 7.1, 0.48),
    ("Koi_Mil_Gaya", "IN", 58, 0.55, 7.1, 0.56),

    # K3G — family drama, strong diaspora
    ("K3G",          "AE", 68, 0.70, 7.5, 0.68),
    ("K3G",          "GB", 72, 0.75, 7.5, 0.72),
    ("K3G",          "IN", 65, 0.63, 7.5, 0.64),
]


def seed_demand():
    db = SessionLocal()
    try:
        # Load title lookup
        titles = {t.crm_title_name: t for t in db.query(Title).all()}

        # Clear old signals
        db.query(DemandSignal).delete()
        db.query(DemandFeature).delete()
        db.commit()

        signals_added = 0
        features_added = 0

        for crm_name, territory, search_int, yt_views, imdb, composite in DEMAND_DATA:
            title = titles.get(crm_name)
            if not title:
                print(f"  WARN: Title not found for {crm_name!r}")
                continue

            # Insert raw signals at different timestamps to test freshness
            for days_ago in [0, 7, 14, 30]:
                ts = NOW - timedelta(days=days_ago)
                # Add slight variation to historic values
                variation = 1.0 - (days_ago * 0.01)  # older = slightly lower

                db.add(DemandSignal(
                    time=ts,
                    title_id=title.id,
                    territory_code=territory,
                    source="google_trends",
                    metric="search_interest",
                    value=round(search_int * variation, 1),
                    unit="index_0_100",
                ))
                db.add(DemandSignal(
                    time=ts,
                    title_id=title.id,
                    territory_code=territory,
                    source="youtube",
                    metric="view_velocity",
                    value=round(yt_views * variation, 3),
                    unit="relative_0_1",
                ))
                signals_added += 2

            # Insert latest demand feature (materialized)
            feature_date = NOW.date()
            db.add(DemandFeature(
                title_id=title.id,
                territory_code=territory,
                computed_date=feature_date,
                search_velocity_7d=search_int / 100.0,
                youtube_velocity_7d=yt_views,
                rating_imdb=imdb,
                composite_demand_score=composite,
                data_completeness=0.9 if days_ago == 0 else 0.6,
                confidence=0.85,
            ))
            features_added += 1

        db.commit()
        print(f"Seeded {signals_added} demand signals and {features_added} demand features.")

    finally:
        db.close()


if __name__ == "__main__":
    print("Seeding demand signals...")
    seed_demand()
    print("Done.")
