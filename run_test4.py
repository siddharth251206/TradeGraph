import asyncio
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings
from src.config.settings import settings
import logging
logging.basicConfig(level=logging.INFO)

db = SessionLocal()

print('Loading embeddings...')
load_embedding_model(settings.embedding_model)
load_title_embeddings(db)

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

pipeline = RecommendationPipeline(db)
result = pipeline.run(brief)

print('\n\n--- RESULTS ---')
total_calc = 0.0
for c in result.slate.titles:
    p = float(c.price) if c.price else 0.0
    print(f' - {c.title_name}: {p} (Currency: {c.currency})')
    total_calc += p
print('Sum of titles:', total_calc)

