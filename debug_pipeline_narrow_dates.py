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
    budget_max=250000.0,
    budget_currency="USD",
    rights_start=date(2026, 8, 25),
    rights_end=date(2026, 9, 25),
    genres=["Action", "Thriller", "Crime"],
)

pipeline = RecommendationPipeline(db)
res = pipeline.run(brief)
print(f"Results slate size: {len(res.slate.titles)}")
