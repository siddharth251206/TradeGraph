import re

with open("src/engine/types.py", "r") as f:
    content = f.read()

content = content.replace(
    "seller_pitch: list[str] = field(default_factory=list)",
    "seller_pitch: dict = field(default_factory=dict)"
)
content = content.replace(
    "bundle_pitch: list[str] = field(default_factory=list)",
    "bundle_pitch: dict = field(default_factory=dict)"
)

with open("src/engine/types.py", "w") as f:
    f.write(content)
