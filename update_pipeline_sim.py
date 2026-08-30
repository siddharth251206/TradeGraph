import sys
with open('src/engine/pipeline.py', 'r') as f:
    content = f.read()

content = content.replace(
    "brief_vec = embed_brief(brief_text)",
    "brief_vec = embed_brief(brief_text, similarity_titles=getattr(brief, 'similarity_titles', []))"
)

with open('src/engine/pipeline.py', 'w') as f:
    f.write(content)
