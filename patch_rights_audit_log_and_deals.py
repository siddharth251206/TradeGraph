import logging
from datetime import datetime
from src.db.session import SessionLocal
from src.db.models import RightsAvailability, RightsUnit, RightsAuditLog, BuyerAccount

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def patch_db():
    db = SessionLocal()

    # 1. We have Titles and RightsUnits. Let's find some active RightsAvailability
    # to randomly mark as 'reserved' or 'booked' for existing Buyer Accounts.

    buyers = db.query(BuyerAccount).all()
    if not buyers:
        logger.warning("No buyer accounts found.")
        return

    buyer_names = [b.name for b in buyers]

    avails = db.query(RightsAvailability).all()
    patched_count = 0
    audit_count = 0

    import random
    random.seed(42) # Deterministic for testing

    for idx, avail in enumerate(avails):
        # We will alter every 5th availability to 'reserved' and 6th to 'booked'
        if idx % 5 == 0:
            target_buyer = random.choice(buyer_names)
            old_status = avail.availability_status

            # Convert name to a mock Deal ID format
            deal_suffix = target_buyer.replace(" ", "").upper()[:10]
            deal_id = f"DEAL-RES-{deal_suffix}-{idx}"

            avail.availability_status = "reserved"
            avail.reserved_for_deal_id = deal_id

            # Fill hold_expiry 30 days from now
            import datetime as dt
            avail.hold_expiry = dt.datetime.utcnow() + dt.timedelta(days=30)

            patched_count += 1

            # 2. Insert into rights_audit_log
            # Even though comment says it's for 'rights_records', we will log unit.id
            # to populate the empty table as requested.
            audit = RightsAuditLog(
                rights_record_id=avail.rights_id,
                field_changed="availability_status",
                old_value=old_status,
                new_value=avail.availability_status,
                changed_by="Data Migration Script",
                change_reason=f"Reserved for {target_buyer}"
            )
            db.add(audit)

            audit_deal = RightsAuditLog(
                rights_record_id=avail.rights_id,
                field_changed="reserved_for_deal_id",
                old_value="[NULL]",
                new_value=deal_id,
                changed_by="Data Migration Script",
                change_reason="Assigning mock deal ID"
            )
            db.add(audit_deal)
            audit_count += 2

        elif idx % 6 == 0:
            target_buyer = random.choice(buyer_names)
            old_status = avail.availability_status

            deal_suffix = target_buyer.replace(" ", "").upper()[:10]
            deal_id = f"DEAL-BOK-{deal_suffix}-{idx}"

            avail.availability_status = "booked"
            avail.booked_for_deal_id = deal_id

            patched_count += 1

            audit = RightsAuditLog(
                rights_record_id=avail.rights_id,
                field_changed="availability_status",
                old_value=old_status,
                new_value=avail.availability_status,
                changed_by="Data Migration Script",
                change_reason=f"Booked for {target_buyer}"
            )
            db.add(audit)

            audit_deal = RightsAuditLog(
                rights_record_id=avail.rights_id,
                field_changed="booked_for_deal_id",
                old_value="[NULL]",
                new_value=deal_id,
                changed_by="Data Migration Script",
                change_reason="Assigning mock booked deal ID"
            )
            db.add(audit_deal)
            audit_count += 2

    db.commit()
    logger.info(f"Patched {patched_count} RightsAvailability records with deal IDs and states.")
    logger.info(f"Inserted {audit_count} RightsAuditLog rows.")

if __name__ == "__main__":
    patch_db()