import re

with open("local_ui.py", "r") as f:
    content = f.read()

# Add bundle stuff
bundle_patch = """
        bundle_info = None
        if brief.budget_type == "hard_budget_cap" and brief.budget_max:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode or "greedy_top_n",
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": brief.budget_max
            }
        elif s.bundle_selection_mode:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode,
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": None
            }

        if bundle_info is not None:
            bundle_info["rejected_candidates"] = s.bundle_rejected_candidates
            bundle_info["stop_reason"] = s.bundle_stop_reason

        all_candidates_scores = [(c.title_id, c.final_score) for c in s.titles]
        all_candidates_scores.extend([(r["title_id"], r["final_score"]) for r in getattr(s, "bundle_rejected_candidates", [])])
        all_candidates_scores.sort(key=lambda x: x[1], reverse=True)

        nearest_scores = {}
        for i, (tid, score) in enumerate(all_candidates_scores):
            if i + 1 < len(all_candidates_scores):
                nearest_scores[tid] = all_candidates_scores[i+1][1]
            else:
                nearest_scores[tid] = None
                
        # Now update titles loop
"""

# Update inside the loop...
content = content.replace("titles = []\n        total_price = 0.0", bundle_patch + "\n        titles = []\n        total_price = 0.0")

title_data_replace = """
            title_data = {
                "title_id": c.title_id,
                "title_name": c.title_name,
                "final_score": c.final_score,
                "slate_role": c.slate_role,
                "price": float(c.price) if c.price else None,
                "currency": c.currency,
                "demand_velocity": c.demand_velocity,
                "rights_timing_status": c.rights_timing_status,
                "rights_data_type": c.rights_data_type,
                "headline": c.headline,
                "explanations": c.explanations,
                "semantic_fallback": c.semantic_fallback,
                "demand_is_fallback": c.demand_is_fallback,
                "buyer_fit_is_fallback": c.buyer_fit_is_fallback,
                "budget_fit_is_fallback": c.budget_fit_is_fallback,
                "rights_language": c.rights_language,
                "rights_exclusivity": c.rights_exclusivity,
                "rights_source_id": c.rights_source_id,
                "matched_talent": c.matched_talent,
                "talent_requested": getattr(brief, "requested_talent", []),
                "territory": brief.territory,
                "platform": brief.platform,
                "demand_is_territory_specific": is_territory_specific,
                "semantic_match": c.semantic_match,
                "genre_match": c.genre_match,
                "talent_match": c.talent_match,
                "language_match": c.language_match,
                "budget_fit": c.budget_fit,
                "buyer_fit": c.buyer_fit,
                "star_power": c.star_power,
                "asset_readiness": c.asset_readiness,
                "rights_passed": True,
                "territory_passed": True,
                "platform_passed": True,
                "exclusivity_passed": True,
                "language_passed": True,
                "budget_passed": True,
                "negative_prefs_passed": True,
                "talent_passed": True,
                "bundle_value": c.bundle_value,
                "nearest_competitor_score": nearest_scores.get(c.title_id),
                "rank": next((idx+1 for idx, (tid, _) in enumerate(all_candidates_scores) if tid == c.title_id), None)
            }
"""

content = re.sub(r'title_data = \{[^\}]+?\}', title_data_replace.strip(), content, count=1, flags=re.DOTALL)

# Let's remove the redundant bundle_info logic at the bottom now that we moved it up.
redundant_bundle = """bundle_info = None
        if brief.budget_type == "hard_budget_cap" and brief.budget_max:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode or "greedy_top_n",
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": brief.budget_max
            }
        elif s.bundle_selection_mode:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode,
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": None
            }"""

content = content.replace(redundant_bundle, "")

with open("local_ui.py", "w") as f:
    f.write(content)

print("local_ui.py patched")
