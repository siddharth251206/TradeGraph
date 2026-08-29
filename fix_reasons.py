import re

with open('src/engine/stage5_recommendation_engine.py', 'r', encoding='utf-8') as f:
    text = f.read()

text = text.replace('"talent_gate_failed"', '"Failed explicit talent gate (no matched actors/directors from brief)"')
text = text.replace('"duplicate_title_id"', '"Duplicate title ID (already included)"')
text = text.replace('"near_duplicate_embedding"', 'f"Near duplicate of selected title {sel_cand.title_id} (semantic match > {max_similarity})"')

with open('src/engine/stage5_recommendation_engine.py', 'w', encoding='utf-8') as f:
    f.write(text)

