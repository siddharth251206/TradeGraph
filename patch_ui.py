import re

with open("local_ui.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace the HTML_CONTENT variable entirely, or just replace the / route.
# Actually, the simplest is to make / point to seller_panel.html.
new_content = re.sub(
    r'@app\.get\("/", response_class=HTMLResponse\)\ndef read_root\(\):\n    return HTML_CONTENT',
    '@app.get("/", response_class=HTMLResponse)\ndef read_root():\n    with open("seller_panel.html", "r", encoding="utf-8") as f:\n        return f.read()',
    content
)

with open("local_ui.py", "w", encoding="utf-8") as f:
    f.write(new_content)
