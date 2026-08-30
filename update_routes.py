import sys
with open('src/api/routes/recommend.py', 'r') as f:
    content = f.read()

import re

# We need to replace the seller_pitch assignment:
# seller_pitch=[p for p in ([candidate.seller_pitch.get("why_this_title", "")] + candidate.seller_pitch.get("selling_points", [])) if p] if getattr(candidate, "seller_pitch", None) else [],

# We will just write a regex or replace the exact line.
line_to_replace = 'seller_pitch=[p for p in ([candidate.seller_pitch.get("why_this_title", "")] + candidate.seller_pitch.get("selling_points", [])) if p] if getattr(candidate, "seller_pitch", None) else [],'
new_line = 'seller_pitch=candidate.seller_pitch if getattr(candidate, "seller_pitch", None) else None,'

if line_to_replace in content:
    content = content.replace(line_to_replace, new_line)
else:
    print("Could not find the seller_pitch line to replace.")
    # let's try a regex
    content = re.sub(r'seller_pitch=\[p for p in.*?else \[\],', new_line, content, flags=re.DOTALL)

with open('src/api/routes/recommend.py', 'w') as f:
    f.write(content)
