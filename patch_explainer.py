import re

with open("src/engine/explainer.py", "r") as f:
    content = f.read()

# First replace generate_seller_pitch
old_seller_pitch = re.search(r"def generate_seller_pitch\(.*?\).*?return points\n", content, re.DOTALL)

new_seller_pitch = """def generate_seller_pitch(
    candidate: Candidate,
    profile, # ContentProfile
    demand,  # Optional[DemandFeatureRow]
    brief,   # StructuredBrief
    buyer_profile,
) -> dict:
    \"\"\"
    Generate concise, truthful structured talking points for a salesperson pitching this title.
    Returns: {
        'why_this_title': str,
        'selling_points': list[str],
        'caveats': list[str]
    }
    \"\"\"
    selling_points = []
    caveats = []

    buyer_name = getattr(buyer_profile, "account_name", "") if buyer_profile else ""
    buyer_str = f"{buyer_name}'s " if buyer_name else "the buyer's "

    territory = getattr(brief, "territory", None) or "this market"
    if hasattr(territory, "value"): territory = territory.value

    platform = getattr(brief, "platform", None) or "distribution"
    if hasattr(platform, "value"): platform = platform.value

    request_context = f"{territory} {platform}"

    matched_genres = []
    if profile.genres and getattr(brief, "genres", None):
        matched_genres = [g for g in profile.genres if any(
            g.lower() in req.lower() or req.lower() in g.lower()
            for req in brief.genres
        )]

    requested_talent = getattr(brief, "requested_talent", None) or []
    matched_talent = getattr(candidate, "matched_talent", []) or []
    unmatched_talent = getattr(candidate, "unmatched_talent", []) or []

    # 1. WHY THIS TITLE
    why_parts = []
    if matched_genres:
        why_parts.append(" + ".join(matched_genres))
    if getattr(brief, "language", None) and candidate.language_match > 0:
        why_parts.append(getattr(brief, "language"))

    matches_str = " matches " + " and ".join(why_parts) if why_parts else " aligns with the request"

    features_str = f" and features {', '.join(matched_talent[:2])}" if matched_talent else ""

    if not getattr(candidate, "semantic_fallback", False) and candidate.semantic_match >= SEMANTIC_GOOD:
        fit_level = "Strong thematic fit" if candidate.semantic_match >= SEMANTIC_STRONG else "Good structural fit"
    else:
        fit_level = "Eligible recommendation"

    why_this_title = f"{fit_level} for {buyer_str}{request_context} request because it{matches_str}{features_str}."

    # 2. SELLING POINTS
    if matched_talent:
        # Match type detail
        match_type = getattr(brief, "talent_match_type", "ALL")
        if hasattr(match_type, "value"): match_type = match_type.value
        match_type = str(match_type).upper()

        if match_type == "ANY":
            selling_points.append(f"Requested talent match satisfy ANY: features {', '.join(matched_talent)}.")
        else:
            selling_points.append(f"Requested talent match: {', '.join(matched_talent)}")

    buyer_fit = getattr(candidate, "buyer_fit", 0.0)
    if buyer_fit >= BUYER_FIT_STRONG and not getattr(candidate, "buyer_fit_is_fallback", True):
        selling_points.append(f"Aligns tightly with {buyer_name or 'the buyer'}'s historical acquisition profile.")

    # Demand
    dem = candidate.demand_velocity
    _demand_is_fallback = getattr(candidate, "demand_is_fallback", False)
    _demand_missing = demand is None or getattr(demand, "is_missing", False)

    if not _demand_is_fallback and not _demand_missing and dem >= DEMAND_MODERATE:
        if getattr(demand, "is_territory_specific", True):
            level = "High" if dem >= 0.75 else "Solid"
            selling_points.append(f"{level} current commercial demand specifically in {territory}.")
        else:
            level = "High" if dem >= 0.75 else "Solid"
            selling_points.append(f"{level} global commercial demand.")

    # Rights
    from src.engine.rights_domain import RightsTimingStatus
    rights_timing = getattr(candidate, "rights_timing_status", "") or ""
    days_to_expiry = getattr(candidate, "days_until_expiry", None)

    if rights_timing == RightsTimingStatus.EXPIRING_SOON.value and days_to_expiry is not None:
        selling_points.append(f"Rights expire in {days_to_expiry} days, creating near-term commercial urgency.")
    elif rights_timing == RightsTimingStatus.AVAILABLE_NOW.value or rights_timing == "AVAILABLE_NOW":
        selling_points.append(f"Clear {territory} {platform} rights available immediately.")

    # Price
    if candidate.price and hasattr(brief, "budget_max") and brief.budget_max:
        budget_max = float(brief.budget_max)
        currency = getattr(candidate, "currency", "USD") or "USD"
        remaining = max(0.0, budget_max - candidate.price)
        formatted_price = f"{int(candidate.price):,}" if candidate.price >= 1000 else f"{candidate.price:.2f}"
        if remaining > 0:
            formatted_remaining = f"{int(remaining):,}" if remaining >= 1000 else f"{remaining:.2f}"
            selling_points.append(f"Priced at {formatted_price} {currency} against the buyer's {int(budget_max):,} {currency} budget cap (leaves {formatted_remaining} {currency}).")
        elif remaining == 0:
            selling_points.append(f"Priced at exactly the {int(budget_max):,} {currency} budget ceiling.")
    elif candidate.price:
        currency = getattr(candidate, "currency", "USD") or "USD"
        formatted_price = f"{int(candidate.price):,}" if candidate.price >= 1000 else f"{candidate.price:.2f}"
        selling_points.append(f"Priced at {formatted_price} {currency}.")

    # 3. CAVEATS
    if getattr(candidate, "semantic_fallback", False):
        caveats.append("Low confidence: Recommendation relies on fallback data (semantic search unavailable).")

    if not _demand_is_fallback and not _demand_missing and not getattr(demand, "is_territory_specific", True):
        caveats.append(f"Demand signal is GLOBAL, not {territory}-specific.")

    rights_data_type = getattr(candidate, "rights_data_type", "") or ""
    if "Mock" in rights_data_type or "Development" in rights_data_type:
        caveats.append("Rights are MOCK/DEVELOPMENT and require commercial confirmation.")

    if unmatched_talent:
        caveats.append(f"Does not feature requested talent: {', '.join(unmatched_talent)} (offered as alternative).")

    return {
        "why_this_title": why_this_title,
        "selling_points": selling_points,
        "caveats": caveats
    }
"""

if old_seller_pitch:
    content = content.replace(old_seller_pitch.group(0), new_seller_pitch)

old_bundle_pitch = re.search(r"def generate_bundle_pitch\(.*?\).*?return points\n", content, re.DOTALL)

new_bundle_pitch = """def generate_bundle_pitch(
    brief,  # StructuredBrief
    bundle_candidates: list[Candidate],
    total_price: float
) -> dict:
    \"\"\"
    Generate concise, truthful talking points for a salesperson pitching an entire bundle.
    Returns: {
        'why_sell_this_package': str,
        'anchor_analysis': str,
        'volume_analysis': str,
        'economics': str,
        'positioning_points': list[str]
    }
    \"\"\"
    if not bundle_candidates:
        return {}

    budget_max = getattr(brief, "budget_max", None)
    currency = getattr(brief, "budget_currency", "USD") or "USD"

    # Economics
    economics_str = ""
    if budget_max and bundle_candidates and any(c.price for c in bundle_candidates):
        budget_max = float(budget_max)
        remaining = max(0.0, budget_max - total_price)
        formatted_total = f"{int(total_price):,}" if total_price >= 1000 else f"{total_price:.2f}"
        if remaining > 0:
            formatted_remaining = f"{int(remaining):,}" if remaining >= 1000 else f"{remaining:.2f}"
            economics_str = f"Strategic {len(bundle_candidates)}-title package priced at {formatted_total} {currency}, leaving {formatted_remaining} {currency} unused under the budget cap."
        else:
            economics_str = f"Strategic {len(bundle_candidates)}-title package aggressively maximizing your {formatted_total} {currency} budget cap."

    # Anchor & Volume analysis based on slate_role
    anchors = [c for c in bundle_candidates if getattr(c, "slate_role", "") == "ANCHOR"]
    fillers = [c for c in bundle_candidates if getattr(c, "slate_role", "") == "VOLUME_FILLER"]
    balance = [c for c in bundle_candidates if getattr(c, "slate_role", "") == "CORE_BALANCE"]

    anchor_analysis = ""
    if anchors:
        anchor = anchors[0]
        dem_note = "strong commercial demand" if anchor.demand_velocity >= DEMAND_MODERATE and not getattr(anchor, "demand_is_fallback", False) else "strong thematic fit"
        anchor_analysis = f"Anchored by '{anchor.title_name}', which drives the package with {dem_note} and serves as the primary hook for this request."

    volume_analysis = ""
    if fillers or balance:
        count = len(fillers) + len(balance)
        volume_analysis = f"Complemented by {count} volume titles that round out genre diversity and keep unit economics efficient across the package."

    # High-level positioning points
    positioning_points = []

    # Demand overview
    high_demand_count = sum(1 for c in bundle_candidates if c.demand_velocity >= DEMAND_MODERATE and not getattr(c, "demand_is_fallback", False))
    if high_demand_count >= 2:
        positioning_points.append(f"Provides immediate traction with {high_demand_count} titles proving high current commercial demand.")

    # Expiring rights
    from src.engine.rights_domain import RightsTimingStatus
    expiring_count = sum(1 for c in bundle_candidates if getattr(c, "rights_timing_status", "") == RightsTimingStatus.EXPIRING_SOON.value)
    if expiring_count > 0:
        positioning_points.append(f"Drives near-term urgency: contains {expiring_count} title(s) with closing availability windows.")

    # Talent overview
    talent_matches = sum(1 for c in bundle_candidates if getattr(c, "matched_talent", []))
    if talent_matches > 0:
        positioning_points.append(f"Delivers requested talent across {talent_matches} titles in the package.")

    territory = getattr(brief, 'territory', 'market')
    if hasattr(territory, 'value'): territory = territory.value
    why_sell_this = f"This {len(bundle_candidates)}-title bundle optimally fills the {territory} request by balancing marquee value with efficient volume."

    return {
        "why_sell_this_package": why_sell_this,
        "anchor_analysis": anchor_analysis,
        "volume_analysis": volume_analysis,
        "economics": economics_str,
        "positioning_points": positioning_points
    }
"""

if old_bundle_pitch:
    content = content.replace(old_bundle_pitch.group(0), new_bundle_pitch)
else:
    print("WARNING: bundle pitch regex not matched")

with open("src/engine/explainer.py", "w") as f:
    f.write(content)
