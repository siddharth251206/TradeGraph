from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
import sys

def run_scenario(bundle_intent, budget_type, expected_max):
    print(f"\n--- Testing bundle_intent={bundle_intent}, budget_type={budget_type} ---")
    db = SessionLocal()
    pipeline = RecommendationPipeline(db)

    brief_data = {
      'territory': 'AE',
      'platform': 'SVOD',
      'budget_max': 80000.0,
      'budget_currency': 'USD',
      'budget_type': budget_type,
      'max_titles': 10,
      'bundle_intent': bundle_intent
    }

    brief = StructuredBrief(**brief_data)
    res = pipeline.recommend_now(brief)

    total_price = 0.0
    valid = True
    for c in res.slate.titles:
        if c.price: 
           total_price += float(c.price)

    print(f"Total price: {total_price}, Expected <= {expected_max}")
    if total_price > expected_max:
        print("FAIL!")
        sys.exit(1)
    else:
        print("PASS")

run_scenario(False, 'hard_budget_cap', 80000.0)
