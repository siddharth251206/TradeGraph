import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
sys.stdout.reconfigure(encoding='utf-8')

from src.db.session import SessionLocal
from src.db.models import BuyerAccount, BuyerProfile, Title
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief

def run():
    db = SessionLocal()
    try:
        profiles = db.query(BuyerProfile).all()
        accounts = {a.id: a for a in db.query(BuyerAccount).all()}
        
        total_deals = sum(p.total_deals for p in profiles)
        print(f"Total historical deals mapped: {total_deals}")
        
        print("\n--- BUYER IDENTITIES & DEAL COUNTS ---")
        for p in profiles:
            acc = accounts[p.account_id]
            print(f"Buyer: {acc.name:<25} | Deals: {p.total_deals:<3} | Genres: {p.genre_preferences}")
            
        print("\n--- REAL DATA VALIDATION: BUYER FIT ---")
        # Run a query for a known buyer
        pipeline = RecommendationPipeline(db)
        # Let's find "Netflix"
        netflix_acc = next((a for a in accounts.values() if "Netflix" in a.name), None)
        if not netflix_acc:
            print("Netflix not found, using first profile")
            netflix_acc = accounts[profiles[0].account_id]
            
        brief = StructuredBrief(brief_text="Action movies", genres=["Action"], budget_max=10000000, territory="IN")
        result = pipeline.run(
            brief=brief,
            buyer_account_id=netflix_acc.id
        )
        slate = result.slate
        
        print(f"\nEvaluating recommendations for Buyer: {netflix_acc.name}")
        for t in slate.titles[:3]: # Top 3
            print(f"\nCandidate: {t.title_name} (ID: {t.title_id})")
            print(f"Candidate Genres: {t.genres}")
            print(f"buyer_fit score: {t.buyer_fit:.2f}")
            print(f"buyer_fit_is_fallback: {t.buyer_fit_is_fallback}")
            print(f"budget_fit score: {t.budget_fit:.2f}")
            print(f"budget_fit_is_fallback: {t.budget_fit_is_fallback}")
            if t.price:
                print(f"Current Price: {t.price}")
            
            # Print explainer lines
            for e in t.explanations:
                print(f"  - {e}")

        print("\n==================================================")
        print("Final Signal Status Table:")
        print("Signal          | Status | Real Source          | Derived From        | Fallback")
        print("star_power      | DEAD   | None                 | None                | 0.5 (neutral)")
        print("asset_readiness | DEAD   | None                 | None                | 0.3 (unverified)")
        print("budget_fit      | DEAD   | Historical prices    | X Rights Registry   | 0.5 (neutral), historical price shown as provenance")
        print("buyer_fit       | ACTIVE | Deal History dataset | Historical purchases| 0.5 (cold start)")

    finally:
        db.close()

if __name__ == "__main__":
    run()
