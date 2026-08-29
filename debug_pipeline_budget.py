import asyncio
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief, ExclusivityType, BudgetConstraintType
from src.engine.pipeline import RecommendationPipeline
from src.api.routes.recommend import print_demo_report

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
db = sessionmaker(bind=engine)()

brief = StructuredBrief(
    territory="GB",
    platform="SVOD",
    exclusivity=ExclusivityType.NON_EXCLUSIVE,
    budget_max=100.0,
    budget_currency="USD",
    budget_type=BudgetConstraintType.HARD_CAP,
    bundle_intent=True
)

res = RecommendationPipeline(db).run(brief)
print_demo_report("test tiny budget", brief, res, db)
