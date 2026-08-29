with open("src/engine/pipeline.py", "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace(
    "from src.engine.explainer import generate_explanations, generate_rejection_reason, generate_headline",
    "from src.engine.explainer import generate_explanations, generate_rejection_reason, generate_headline, generate_seller_pitch, generate_bundle_pitch"
)

with open("src/engine/pipeline.py", "w", encoding="utf-8") as f:
    f.write(text)
