import sys
import os

# Add project root to PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.db.session import SessionLocal
from src.db.models import RightsRecord, RightsUnit, RightsAvailability, RightsTypeLookup

def migrate():
    db = SessionLocal()
    try:
        print("Starting data migration from rights_records to canonical schema...")
        
        # 1. Seed Rights Types
        rights_types_seed = [
            {"code": "SVOD", "category": "Streaming", "description": "Subscription Video on Demand"},
            {"code": "TVOD", "category": "Streaming", "description": "Transactional Video on Demand"},
            {"code": "AVOD", "category": "Streaming", "description": "Ad-Supported Video on Demand"},
            {"code": "FAST", "category": "Streaming", "description": "Free Ad-Supported Streaming TV"},
            {"code": "LINEAR", "category": "Broadcast", "description": "Linear / Free-to-Air TV"},
            {"code": "PAY_TV", "category": "Broadcast", "description": "Pay TV / Cable"},
            {"code": "THEATRICAL", "category": "Theatrical", "description": "Theatrical / Cinema"},
        ]
        
        type_map = {}
        for rt in rights_types_seed:
            lookup = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == rt["code"]).first()
            if not lookup:
                lookup = RightsTypeLookup(
                    code=rt["code"],
                    category=rt["category"],
                    description=rt["description"]
                )
                db.add(lookup)
                db.flush()
            type_map[rt["code"]] = lookup.id
        
        db.commit()
        print("Seeded rights_type_lookup.")

        # Helper to map rights_type string to lookup ID
        def map_rights_type(rt_str):
            if not rt_str:
                return type_map["SVOD"]  # Default or unknown
            rt_str = rt_str.upper()
            if "SVOD" in rt_str or "SUBSCRIPTION" in rt_str:
                return type_map["SVOD"]
            if "AVOD" in rt_str or "AD-SUPPORTED" in rt_str and "FREE" not in rt_str:
                return type_map["AVOD"]
            if "FAST" in rt_str or "FREE AD-SUPPORTED" in rt_str:
                return type_map["FAST"]
            if "LINEAR" in rt_str or "FREE-TO-AIR" in rt_str:
                return type_map["LINEAR"]
            if "PAY" in rt_str or "CABLE" in rt_str:
                return type_map["PAY_TV"]
            if "THEATRICAL" in rt_str or "CINEMA" in rt_str:
                return type_map["THEATRICAL"]
            return type_map["SVOD"]  # Default

        # 2. Migrate Rights Records
        old_records = db.query(RightsRecord).all()
        print(f"Found {len(old_records)} old RightsRecords to migrate.")

        for record in old_records:
            # Check if this specific unit exists
            rt_id = map_rights_type(record.rights_type)
            
            # Map status
            avail_status = "available"
            unit_status = "Active"
            
            rs = record.status.upper() if record.status else "AVAILABLE"
            if rs == "SOLD":
                avail_status = "blocked"
                unit_status = "Active"
            elif rs == "HELD":
                avail_status = "on_hold"
                unit_status = "On Hold"
            elif rs == "EXPIRED":
                avail_status = "expired"
                unit_status = "Expired"

            # Create or update RightsUnit
            unit = RightsUnit(
                title_id=record.title_id,
                contract_id=record.crm_contract_no,
                territory_id=record.territory_id,
                rights_type_id=rt_id,
                window_type=record.window_type or "Library",  # Fallback
                valid_from=record.window_start,
                valid_to=record.window_end,
                exclusivity=True if (record.exclusivity and "Exclusive" in record.exclusivity) else False,
                language="Multiple" if record.countries_raw else None,
                duration_years=record.duration_years,
                holdback_days=record.holdback_days,
                licensee_company_id=record.buyer_licensee,
                price=record.total_amount,
                currency=record.currency,
                data_type=record.data_type,
                status=unit_status,
                source_rights_id=record.source_rights_id,
                platform_id=record.platform_id
            )
            
            db.add(unit)
            db.flush()

            # Create RightsAvailability
            avail = RightsAvailability(
                rights_id=unit.id,
                availability_status=avail_status,
                available_from=record.window_start,
                available_until=record.window_end
            )
            db.add(avail)

        db.commit()
        print("Migration complete!")

    except Exception as e:
        db.rollback()
        print(f"Error during migration: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    migrate()
