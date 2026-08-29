import re

with open("src/engine/stage5_recommendation_engine.py", "r") as f:
    content = f.read()

# Replace assignments:
# slate.bundle_selection_mode = bundle_metadata.get("selection_mode", "unknown")
# slate.bundle_value_weights = bundle_metadata.get("value_weights")
# with the added lines:
replacement = """slate.bundle_selection_mode = bundle_metadata.get("selection_mode", "unknown")
    slate.bundle_value_weights = bundle_metadata.get("value_weights")
    slate.bundle_rejected_candidates = bundle_metadata.get("rejected_candidates", [])
    slate.bundle_stop_reason = bundle_metadata.get("bundle_stop_reason")"""

content = content.replace(
    'slate.bundle_selection_mode = bundle_metadata.get("selection_mode", "unknown")\n    slate.bundle_value_weights = bundle_metadata.get("value_weights")',
    replacement
)

with open("src/engine/stage5_recommendation_engine.py", "w") as f:
    f.write(content)

print("stage5 patched")
