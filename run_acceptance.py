from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief, RightsType, BudgetConstraintType, ExclusivityType

db = SessionLocal()
pipeline = RecommendationPipeline(db)

briefs = [
    ("Scenario 1 (Commercial Exact Fit)", StructuredBrief(
        territory='US', platform=RightsType.SVOD, genres=['Action', 'Period Action'],
        budget_max=100000.0, budget_currency='USD', budget_type=BudgetConstraintType.SOFT_TARGET, max_titles=5
    )),
    ("Scenario 2 (Constrained)", StructuredBrief(
        territory='IN', platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE, language='Hindi',
        genres=['Action'], requested_talent=['Allu Arjun'], negative_preferences=['Horror'],
        budget_max=70000.0, budget_currency='USD', budget_type=BudgetConstraintType.HARD_CAP, max_titles=4, bundle_intent=False
    )),
    ("Scenario 3 (Strategic Bundle HARD_CAP)", StructuredBrief(
        territory='AE', platform=RightsType.SVOD, genres=['Action', 'Comedy'],
        bundle_intent=True, budget_max=120000.0, budget_currency='USD', budget_type=BudgetConstraintType.HARD_CAP, max_titles=5
    ))
]

for name, brief in briefs:
    print(f"=== {name} ===")
    res = pipeline.recommend_now(brief)
    s = res.slate
    total_price = 0.0
    for i, c in enumerate(s.titles):
        price = float(c.price) if c.price else 0
        total_price += price
        print(f" {i+1}. {c.title_name} | {c.final_score:.3f} | {c.slate_role} | {price} {c.currency} | {c.rights_timing_status} ({c.rights_data_type}) | Demand: {c.demand_velocity} (fb={c.demand_is_fallback}) | TalentMatch: {c.talent_match}")
        print(f"    Headline: {c.headline}")
        print(f"    Explanations: {c.explanations}")
    print(f" Bundle Mode: {s.bundle_selection_mode} | Agg Cost: {total_price} vs {brief.budget_max} | Funnel: {res.total_catalog} -> {s.titles_after_rights} -> {len(s.titles)}\n")

db.close()
