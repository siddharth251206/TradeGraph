"""
Seed script to generate realistic MOCK/DEVELOPMENT canonical rights data for catalog titles.

Rules:
1. Do not overwrite or delete existing Confirmed/Public rights.
2. Label explicit Mock provenance.
3. Ensure every active title has robust coverage (e.g. US, IN, AE, GB territories and SVOD, LINEAR platforms).
4. Supply price, currency, exclusivity, valid windows.
5. Create corresponding RightsAvailability rows.
"""

from datetime import date, timedelta
from src.db.session import SessionLocal
from src.db.models import Title, RightsUnit, RightsAvailability, Territory, RightsTypeLookup
from sqlalchemy import tuple_

def run_seed():
    db = SessionLocal()

    # Load existing lookups
    territories = {t.code: t for t in db.query(Territory).all()}
    rights_types = {r.code: r for r in db.query(RightsTypeLookup).all()}

    # Target specific territories and platforms
    target_geos = ["US", "IN", "AE", "GB", "ES", "FR"]  # ES, FR added for diversity
    target_platforms = ["SVOD", "LINEAR", "AVOD"]

    # Filter out missing geometries/platforms from our maps
    target_geos = [g for g in target_geos if g in territories]
    target_platforms = [p for p in target_platforms if p in rights_types]

    active_titles = db.query(Title).filter(Title.status == 'active').all()

    today = date.today()

    new_units = 0
    new_avail = 0

    # Ensure every active title has at least some mock rights seeded across target geos/platforms
    for idx, title in enumerate(active_titles):
        # We will create one SVOD exclusive, one LINEAR non-exclusive for each title in US/IN/AE
        for geo in target_geos:
            terr = territories[geo]
            for p_idx, plat in enumerate(target_platforms):
                r_type = rights_types[plat]

                # Distribute exclusivity and pricing based on title ID and platform
                is_exclusive = (p_idx % 2 == 0) # e.g. SVOD/AVOD exclusive, LINEAR non-exclusive

                # Prices are deterministic (pseudo-random based on title_id + platform)
                base_price = (title.id % 50) * 1000 + 5000.0
                price = base_price * (2.0 if is_exclusive else 1.0)

                # Distribute validity windows
                offset_days = (title.id + p_idx) % 90

                # Some are available now, some future, some expired
                window_class = (title.id + p_idx + territories[geo].id) % 3
                if window_class == 0:  # Available now, expiring
                    v_from = today - timedelta(days=180 + offset_days)
                    v_to = today + timedelta(days=30 + offset_days)
                elif window_class == 1: # Future
                    v_from = today + timedelta(days=15 + offset_days)
                    v_to = today + timedelta(days=365 + offset_days)
                else: # Expired
                    v_from = today - timedelta(days=365 + offset_days)
                    v_to = today - timedelta(days=15 + offset_days)

                contract_id = f"MOCK-CONT-{title.id}-{terr.id}-{r_type.id}"
                language = title.original_language or "en"
                window_type = "Mock Standard Window"

                # Check if this exact unit already exists (using dedup key)
                exists = db.query(RightsUnit).filter(
                    RightsUnit.title_id == title.id,
                    RightsUnit.territory_id == terr.id,
                    RightsUnit.rights_type_id == r_type.id,
                    RightsUnit.language == language,
                    RightsUnit.window_type == window_type,
                    RightsUnit.contract_id == contract_id
                ).first()

                if not exists:
                    unit = RightsUnit(
                        title_id=title.id,
                        contract_id=contract_id,
                        territory_id=terr.id,
                        rights_type_id=r_type.id,
                        window_type=window_type,
                        valid_from=v_from,
                        valid_to=v_to,
                        exclusivity=is_exclusive,
                        language=language,
                        price=price,
                        currency="USD",
                        data_type="Estimated - Mock/Development",
                        status="Active",
                        duration_years=(v_to.year - v_from.year) or 1,
                        holdback_days=30 if is_exclusive else 0,
                        licensee_type="Test Licensee",
                        licensee_company_id=f"COMP-{title.id}"
                    )

                    db.add(unit)
                    # We flush individually or in batches to get the unit.id
                    db.flush()
                    new_units += 1

                    # Add matching availability
                    # Match the unit window
                    avail = RightsAvailability(
                        rights_id=unit.id,
                        availability_status="available",
                        available_from=v_from,
                        available_until=v_to
                    )
                    db.add(avail)
                    new_avail += 1

    # Also: add missing availability records for the 2 existing RightsUnits that lacked them
    orphaned_units = db.query(RightsUnit).outerjoin(
        RightsAvailability, RightsUnit.id == RightsAvailability.rights_id
    ).filter(RightsAvailability.id == None).all()

    for unit in orphaned_units:
        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=unit.valid_from,
            available_until=unit.valid_to
        )
        db.add(avail)
        new_avail += 1

    db.commit()
    db.close()

    print(f"Generated {new_units} mock RightsUnit rows.")
    print(f"Generated {new_avail} mock RightsAvailability rows.")

if __name__ == "__main__":
    run_seed()
