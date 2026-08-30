import asyncio
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
import logging
logging.basicConfig(level=logging.INFO)

brief = StructuredBrief(
  brief_text='Buyer wants a massive pan-India action blockbuster for Indian SVOD.',
  territory='IN',
  platform='SVOD',
  genres=['Action', 'Period Action', 'Pan-India'],
  audience_description='huge pan-India action movie something massive',
  requested_talent=['Prabhas', 'N.T. Rama Rao Jr.'],
  talent_match_type='ANY',
  negative_preferences=['Mythological', 'mythological stuff'],
  positive_preferences=['best options'],
  bundle_intent=True,
  budget_max=300000,
  budget_currency='USD',
  budget_type='hard_budget_cap',
  max_titles=5
)

db = SessionLocal()
pipeline = RecommendationPipeline(db)
result = pipeline.run(brief)

print('--- RESULTS ---')
print('Budget Type:', brief.budget_type)
print('Budget Max:', brief.budget_max)
if result.slate.bundle:
    print('Bundle Mode:', result.slate.bundle_selection_mode)
    print('Total Price:', result.slate.bundle.total_price)
    total_calc = 0.0
    for c in result.slate.titles:
        p = float(c.price) if c.price else 0.0
        print(f' - {c.title_name}: {p} (Currency: {c.currency})')
        total_calc += p
    print('Sum of titles:', total_calc)
    
    print('\nRejected candidates in Stage 5:')
    for rej in result.slate.bundle_rejected_candidates:
        print(f' - {rej.get("title_name")}: {rej.get("reason")}')
