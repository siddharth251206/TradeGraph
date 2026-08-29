from src.db.session import SessionLocal
from src.db.models import RightsUnit, RightsAvailability, BuyerAccount, BuyerProfile
from sqlalchemy import text

def clean_and_seed():
    db = SessionLocal()
    
    # 1. Clean existing mock rights
    print("Deleting existing mock RightsAvailability...")
    db.execute(text("""
        DELETE FROM rights_availability 
        WHERE rights_id IN (
            SELECT id FROM rights_units WHERE data_type = 'Estimated - Mock/Development'
        )
    """))
    
    print("Deleting existing mock RightsUnits...")
    db.execute(text("""
        DELETE FROM rights_units 
        WHERE data_type = 'Estimated - Mock/Development'
    """))
    
    db.commit()
    print("Mock rights cleaned.\n")
    db.close()

if __name__ == "__main__":
    clean_and_seed()
