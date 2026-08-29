import asyncio
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief, ExclusivityType
from src.engine.pipeline import RecommendationPipeline
from src.api.routes.recommend import print_demo_report

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

brief = StructuredBrief(
    territory="GB",
    platform="SVOD",
    exclusivity=ExclusivityType.NON_EXCLUSIVE,
    budget_max=250000.0,
    budget_currency="USD",
    genres=["Action", "Thriller", "Crime"],
    max_titles=1
)

pipeline = RecommendationPipeline(db)
res = pipeline.run(brief)

print_demo_report("test query", brief, res, db)
print(f"Results slate size: {len(res.slate.titles)}")
