import re

with open("src/engine/pipeline.py", "r", encoding="utf-8") as f:
    text = f.read()

# Add import if needed
if "generate_seller_pitch" not in text:
    text = text.replace(
        "from src.engine.explainer import (",
        "from src.engine.explainer import (\n    generate_seller_pitch,\n    generate_bundle_pitch,"
    )

    # Insert candidate pitch
    replace_from = """                candidate.headline = generate_headline(
                    candidate=candidate,
                    profile=profile,
                    demand=demand,
                    brief=brief,
                    buyer_profile=buyer_profile,
                )"""
                
    replace_to = replace_from + """
                candidate.seller_pitch = generate_seller_pitch(
                    candidate=candidate,
                    profile=profile,
                    demand=demand,
                    brief=brief,
                    buyer_profile=buyer_profile,
                )"""
    text = text.replace(replace_from, replace_to)
    
    # Insert slate pitch
    replace_from_2 = """        # Sort slate strictly by final score for stability"""
    replace_to_2 = """        # Generate bundle pitch if there's > 1 title
        if slate.bundle_selection_mode:
            # calculate total bundle price safely
            total_price = sum((c.price for c in slate.titles), 0.0) if all(getattr(c, 'price', None) is not None for c in slate.titles) else 0.0
            slate.bundle_pitch = generate_bundle_pitch(brief=brief, bundle_candidates=slate.titles, total_price=total_price)
            
        # Sort slate strictly by final score for stability"""
        
    text = text.replace(replace_from_2, replace_to_2)

with open("src/engine/pipeline.py", "w", encoding="utf-8") as f:
    f.write(text)
