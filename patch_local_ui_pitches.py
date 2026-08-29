with open("local_ui.py", "r", encoding="utf-8") as f:
    text = f.read()

# For local_ui.py, `run_with_verification` creates the JSON response.
# We append seller_pitch to the candidate payload in `titles.append(...)`
text = text.replace(
    '                "explanations": c.explanations,',
    '                "explanations": c.explanations,\n                "seller_pitch": getattr(c, "seller_pitch", []),',
)

# And bundle_pitch to bundle_info
if 'bundle_info["selection_mode"]' in text:
    pass

text = text.replace(
    '        if bundle_info is not None:',
    '        if bundle_info is not None:\n            bundle_info["bundle_pitch"] = getattr(s, "bundle_pitch", [])'
)

with open("local_ui.py", "w", encoding="utf-8") as f:
    f.write(text)
