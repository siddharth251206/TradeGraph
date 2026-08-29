import re

with open("ui/index.html", "r", encoding="utf-8") as f:
    content = f.read()

# Add the final score to the UI
html_to_replace = """<li>${excl.reason || excl.explanations?.[0] || 'Unknown constraint failure'}</li>"""
replacement = """<li>${excl.reason || excl.explanations?.[0] || 'Unknown constraint failure'}</li>
                                ${excl.final_score !== undefined && excl.final_score !== null ? `<li style="color:var(--text-main); font-size: 0.8rem; border: none; padding-top: 5px;">Score reached: ${(excl.final_score * 100).toFixed(1)}%</li>` : ''}"""

content = content.replace(html_to_replace, replacement)

with open("ui/index.html", "w", encoding="utf-8") as f:
    f.write(content)

print("UI metrics patched successfully.")
