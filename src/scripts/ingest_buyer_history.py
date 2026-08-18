"""
Ingest real buyer history from '3. X Deal History .csv' into the database.
Populates: buyer_accounts, buyer_profiles.

Reads:
  - 3. X Deal History .csv
  - titles table (to join Title ID -> genres)
"""

import sys
import os
import csv
from datetime import datetime
from collections import defaultdict
import structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from src.db.session import SessionLocal
from src.db.models import BuyerAccount, BuyerProfile, Title

logger = structlog.get_logger()

DATA_DIR = os.path.join(os.path.dirname(__file__), "../../data")
FILE_DEAL_HISTORY = os.path.join(DATA_DIR, "Movie pricing and recommendation data sample.xlsx - 3. X Deal History .csv")

def run():
    db = SessionLocal()
    try:
        # Clear existing
        db.query(BuyerProfile).delete()
        db.query(BuyerAccount).delete()
        db.commit()

        # Build Title ID -> Title mapping to get genres
        titles = db.query(Title).all()
        title_genres = {}
        for t in titles:
            try:
                # Find Title ID from source_metadata
                meta = t.source_metadata or {}
                tid = meta.get("title_id")
                if tid and t.genres:
                    title_genres[tid] = t.genres
            except:
                pass

        if not os.path.exists(FILE_DEAL_HISTORY):
            logger.error(f"File not found: {FILE_DEAL_HISTORY}")
            return

        with open(FILE_DEAL_HISTORY, newline='', encoding='utf-8-sig') as fh:
            reader = csv.reader(fh)
            rows = list(reader)

        if len(rows) < 5:
            logger.error("Deal history CSV format unexpected")
            return

        header = rows[5]
        
        deals_by_buyer = defaultdict(list)
        
        for row in rows[6:]:
            if not any(v.strip() for v in row):
                continue
            
            padded = row + [''] * (len(header) - len(row))
            d = dict(zip(header, padded[:len(header)]))
            
            buyer = d.get('Buyer / Platform', '').strip()
            tid = d.get('Title ID', '').strip()
            
            if buyer and tid:
                deals_by_buyer[buyer].append(d)

        # Populate DB
        for buyer_name, deals in deals_by_buyer.items():
            # Create BuyerAccount
            acc = BuyerAccount(
                name=buyer_name,
                account_type="platform",
                primary_territories=list(set(d.get('Territory', '') for d in deals if d.get('Territory'))),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(acc)
            db.flush()

            # Derive genres and prices
            genre_counts = defaultdict(int)
            total_genres = 0
            prices = []
            
            for d in deals:
                tid = d.get('Title ID', '').strip()
                genres = title_genres.get(tid, [])
                for g in genres:
                    genre_counts[g] += 1
                    total_genres += 1
                
                price_str = d.get('Price (₹ Cr)', '').strip()
                try:
                    prices.append(float(price_str))
                except ValueError:
                    pass
            
            # Normalize genre preferences to 0-1 (e.g. if 5 action movies out of 10 total -> 0.5)
            # Actually, the profile expects a score (0.0 to 1.0). Let's just use raw proportion.
            genre_preferences = {}
            if total_genres > 0:
                for g, count in genre_counts.items():
                    genre_preferences[g] = round(count / total_genres, 2)
            
            avg_price = sum(prices) / len(prices) if prices else None

            profile = BuyerProfile(
                account_id=acc.id,
                genre_preferences=genre_preferences,
                avg_deal_price=avg_price,
                avg_deal_currency="INR Cr",
                total_deals=len(deals),
                computed_at=datetime.utcnow()
            )
            db.add(profile)
        
        # ----------------------------------------------------
        # Parse X Rights Registry for Historical Prices
        # ----------------------------------------------------
        FILE_RIGHTS = os.path.join(DATA_DIR, "Movie pricing and recommendation data sample.xlsx - 2. X Rights Registry.csv")
        if os.path.exists(FILE_RIGHTS):
            with open(FILE_RIGHTS, newline='', encoding='utf-8-sig') as fh:
                reader = csv.reader(fh)
                rights_rows = list(reader)
            
            rights_header = rights_rows[4]
            price_col = None
            for k in rights_header:
                if 'price' in k.lower():
                    price_col = k
                    break
                    
            if price_col:
                max_prices = {}
                for row in rights_rows[5:]:
                    if not any(v.strip() for v in row):
                        continue
                    padded = row + [''] * (len(rights_header) - len(row))
                    d = dict(zip(rights_header, padded[:len(rights_header)]))
                    tid = d.get('Title ID', '').strip()
                    dtype = d.get('Data Type', '').strip().lower()
                    price_str = d.get(price_col, '').strip()
                    
                    if tid and 'confirmed' in dtype and price_str:
                        try:
                            p = float(price_str)
                            if tid not in max_prices or p > max_prices[tid]:
                                max_prices[tid] = p
                        except ValueError:
                            pass
                
                # Update titles with historical_deal_price_cr
                from sqlalchemy.orm.attributes import flag_modified
                for t in titles:
                    tid = (t.source_metadata or {}).get("title_id")
                    if tid and tid in max_prices:
                        if not t.source_metadata:
                            t.source_metadata = {}
                        t.source_metadata["historical_deal_price_cr"] = max_prices[tid]
                        flag_modified(t, "source_metadata")
                
                logger.info(f"Updated {len(max_prices)} titles with historical_deal_price_cr")

        db.commit()
        logger.info(f"Ingested {len(deals_by_buyer)} real buyers into database")

    finally:
        db.close()

if __name__ == "__main__":
    run()
