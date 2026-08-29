with open("src/engine/pipeline.py", "r") as f:
    text = f.read()

text = text.replace("titles_after_semantic=len(semantic_results),", "titles_after_semantic=len(candidates),  # All eligible IDs continue, semantic search overlay is non-filtering")

with open("src/engine/pipeline.py", "w") as f:
    f.write(text)
