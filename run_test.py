import asyncio
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief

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

print('Budget Type:', brief.budget_type)
print('Budget Max:', brief.budget_max)
if result.slate.bundle:
    print('Bundle Mode:', result.slate.bundle_selection_mode)
    print('Total Price:', result.slate.bundle.total_price)
    print('Titles Selected:', len(result.slate.titles))
    for c in result.slate.titles:
        print(f' - {c.title_name}: {getattr(c, "price", None)}')
