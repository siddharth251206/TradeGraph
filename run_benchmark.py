import json
import logging
from decimal import Decimal
from datetime import date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.rights_intelligence import RightsIntelligenceService
import src.engine.pipeline as pipeline_mod

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)

def build_report():
    session = Session()

    scenarios = [
        {"name": "1. Broad commercial request", "brief": StructuredBrief(territory="US", platform="SVOD", rights_type="SVOD", preferred_genres=["Action", "Drama", "Thriller"], max_titles=5)},
        {"name": "2. Highly constrained request", "brief": StructuredBrief(territory="UK", platform="LINEAR", rights_type="LINEAR", exclusivity="Exclusive", subtitles_required=["English"], negative_preferences=["Horror"], budget_max=50000.0, budget_currency="EUR", budget_type="hard_budget_cap", requested_talent=["Tom Cruise"])},
        {"name": "3. Exact talent-driven request", "brief": StructuredBrief(territory="DE", platform="PAY_TV", requested_talent=["Christopher Nolan", "Leonardo DiCaprio"], talent_match_type="ANY")},
        {"name": "4. Budget-constrained request", "brief": StructuredBrief(territory="US", platform="SVOD", budget_max=15000.0, budget_currency="USD", budget_type="hard_budget_cap", max_titles=3)},
        {"name": "5. Rights/urgency request", "brief": StructuredBrief(territory="US", platform="SVOD", window_start=date.today(), window_end=date.today() + timedelta(days=30))},
        {"name": "6. Demand-driven request", "brief": StructuredBrief(territory="IN", platform="SVOD")},
        {"name": "7. Semantic/content request", "brief": StructuredBrief(territory="US", platform="SVOD", semantic_intent="Action packed sci-fi adventure with space travel", content_preferences="Space, aliens, futuristic")},
        {"name": "8. Negative-preference request", "brief": StructuredBrief(territory="US", platform="LINEAR", negative_preferences=["Comedy", "Romance", "Documentary"])},
        {"name": "9. Strategic bundle request", "brief": StructuredBrief(territory="FR", platform="SVOD", bundle_intent=True, preferred_genres=["Drama", "Thriller"], budget_max=100000.0, budget_currency="EUR", budget_type="hard_budget_cap", max_titles=4)},
        {"name": "10. No/weak-match scenario", "brief": StructuredBrief(territory="US", platform="SVOD", release_year_min=2028, exclusivity="Exclusive", budget_max=100.0, budget_currency="USD", budget_type="hard_budget_cap")}
    ]

    md = ["# Recommendation Engine Benchmark (12-Point Comprehensive Telemetry)\n"]

    original_evaluate = RightsIntelligenceService.evaluate

    telemetry = {}

    def mock_evaluate(self, brief, all_title_ids):
        res = original_evaluate(self, brief, all_title_ids)
        telemetry['stage2_eligible'] = len(res.eligible_title_ids)
        return res

    RightsIntelligenceService.evaluate = mock_evaluate

    for s_idx, sc in enumerate(scenarios, 1):
        md.append(f"## Scenario {s_idx}: {sc['name']}\n")

        telemetry.clear()

        # Format Brief
        brief = sc["brief"]
        req_d = {k: str(v) for k, v in brief.model_dump(exclude_unset=True).items()}
        md.append(f"**Brief JSON**:\n```json\n{json.dumps(req_d, indent=2)}\n```\n")

        try:
            pline = RecommendationPipeline(db_session=session)
            res = pline.run(brief=brief)
            slate = res.slate

            rights_out = getattr(slate, "titles_after_rights", telemetry.get("stage2_eligible", "Unknown"))
            semantic_out = getattr(slate, "titles_after_semantic", getattr(slate, "stage4_scored_candidates", "Unknown"))

            md.append(f"**1. FULL FUNNEL**\n")
            md.append(f"- Stage 2 Eligible: {rights_out}\n")
            md.append(f"- Post-Semantic / Scored: {semantic_out}\n")
            md.append(f"- Final Slate Size: {len(slate.titles)}\n\n")

            md.append(f"**2. RIGHTS**\n")
            if slate.titles:
                for t in slate.titles:
                    md.append(f"- {t.title_name}: unit_id={t.rights_unit_id}, avail_id={t.rights_availability_id}, from={t.rights_available_from}, to={t.rights_expiry_date}, status={t.rights_timing_status}\n")
            else:
                md.append("- No titles to show rights for.\n")
            md.append("\n")

            md.append(f"**3. HARD GATES**\n")
            md.append(f"- Rejected in Stage 5: {len(getattr(slate, 'stage5_rejected_candidates', []))}\n")
            if getattr(slate, 'stage5_rejected_candidates', []):
                 for r in getattr(slate, 'stage5_rejected_candidates', [])[:5]:
                      md.append(f"  - Title {r.get('title_id')}: {r.get('reason')}\n")
            md.append("\n")

            md.append(f"**4. TALENT**\n")
            if slate.titles:
                for t in slate.titles:
                    md.append(f"- {t.title_name}: talent_match={t.talent_match} (eligible={t.talent_eligible}, matched={t.matched_talent})\n")
            else:
                md.append("- No talent matching details.\n")
            md.append("\n")

            md.append(f"**5. DEMAND**\n")
            if slate.titles:
                 for t in slate.titles:
                      d_score = getattr(t, 'demand_velocity', 0)
                      d_fallback = getattr(t, 'demand_is_fallback', False)
                      d_terr = getattr(t, 'demand_is_territory_specific', False)
                      md.append(f"- {t.title_name}: demand={d_score:.2f}, fallback={d_fallback}, territory_specific={d_terr}\n")
            md.append("\n")

            md.append(f"**6. SEMANTIC**\n")
            if slate.titles:
                 for t in slate.titles:
                      s_score = getattr(t, 'semantic_match', 0)
                      s_fallback = getattr(t, 'semantic_fallback', False)
                      md.append(f"- {t.title_name}: semantic_match={s_score:.2f}, fallback={s_fallback}\n")
            md.append("\n")

            md.append(f"**7. SCORING (Breakdown)**\n")
            if slate.titles:
                for t in slate.titles:
                    md.append(f"- {t.title_name}: final={t.final_score:.2f} (semantic={t.semantic_match:.2f}, demand={getattr(t, 'demand_velocity', 0):.2f}, budget={t.budget_fit:.2f}, buyer={t.buyer_fit:.2f})\n")
            md.append("\n")

            md.append(f"**8. RANKING**\n")
            if slate.titles:
                 for i, t in enumerate(slate.titles, 1):
                      md.append(f"{i}. {t.title_name} (role={t.slate_role})\n")
            md.append("\n")

            md.append(f"**9. BUDGET**\n")
            if brief.budget_type == "hard_budget_cap" and brief.budget_max:
                 agg = 0
                 for t in slate.titles:
                      if t.price is not None:
                           agg += t.price
                 md.append(f"- Hard Cap: {brief.budget_max} {brief.budget_currency}\n")
                 md.append(f"- Aggregate Cost: {agg} {brief.budget_currency}\n")
                 md.append(f"- Passed Verification: {'YES' if agg <= brief.budget_max else 'NO (OVERAGE EXCEPTION)'}\n")
            else:
                 md.append("- No hard budget cap specified.\n")
            md.append("\n")

            md.append(f"**10. STRATEGIC BUNDLE**\n")
            if slate.bundle_selection_mode:
                md.append(f"- Bundle Selection Mode: {slate.bundle_selection_mode}\n")
                if slate.bundle:
                    md.append(f"- Bundle Name: {slate.bundle.bundle_name}\n")
                    md.append(f"- Titles Contained: {len(slate.bundle.titles)}\n")
                    md.append(f"- Bundle Stop Reason: {getattr(slate, 'bundle_stop_reason', 'N/A')}\n")
            else:
                md.append("- No bundle generated.\n")
            md.append("\n")

            md.append(f"**11. SELLER EXPLAINABILITY**\n")
            if slate.explanations:
                 for exp in list(slate.explanations)[:3]:
                      md.append(f"- **{exp.title_name} Headline**: {exp.headline}\n")
                      if exp.sales_pitch:
                          md.append(f"  - Pitch: {list(exp.sales_pitch.values())[0] if isinstance(exp.sales_pitch, dict) and exp.sales_pitch else exp.sales_pitch}\n")
            else:
                 md.append("- No explanations.\n")
            md.append("\n")

            md.append(f"**12. NO-RESULT SCENARIO**\n")
            if not slate.titles:
                 md.append("- PROVED: Zero titles returned (fail-closed).\n")
                 md.append(f"- Fallback warning: {slate.fallback_warning}\n")
            else:
                 md.append("- N/A (titles were returned)\n")

            md.append("\n---\n")

        except Exception as e:
            md.append(f"**Status**: FAIL (Exception: {str(e)})\n")

    # Restore original methods
    RightsIntelligenceService.evaluate = original_evaluate

    with open("reports/recommendation_engine_benchmark.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print("Benchmark complete. Wrote to reports/recommendation_engine_benchmark.md")

if __name__ == '__main__':
    build_report()
