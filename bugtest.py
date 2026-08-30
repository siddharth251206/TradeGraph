from src.db.session import SessionLocal
from src.db.models import RightsUnit
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline

db = SessionLocal()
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
p = RecommendationPipeline(db)
res = p.run(brief)

sum_api = sum(float(c.price) for c in res.slate.titles if c.price and c.currency == brief.budget_currency)
print('Total sum API style:', sum_api)
