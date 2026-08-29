import asyncio
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief, ExclusivityType
from src.engine.pipeline import RecommendationPipeline

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

brief = StructuredBrief(
    territory="GB",
    platform="SVOD",
    exclusivity=ExclusivityType.NON_EXCLUSIVE,
    rights_start=date(2026, 10, 1),
    rights_end=date(2028, 10, 1),
    budget_max=250000.0,
    budget_currency="USD"
)

pipeline = RecommendationPipeline(db)
res = asyncio.run(pipeline.run(brief))
print(f"Results slate size: {len(res.slate)}")
