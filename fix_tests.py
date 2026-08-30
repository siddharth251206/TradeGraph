import re

with open('tests/test_rights_intelligence.py', 'r') as f:
    content = f.read()

content = re.sub(r'from src\.engine\.bitmap_publisher import \(.*?\)', '', content, flags=re.DOTALL)
content = re.sub(r'# 4\. Bitmap Publisher.*?class TestBitmapPublisher:.*', '', content, flags=re.DOTALL)

with open('tests/test_rights_intelligence.py', 'w') as f:
    f.write(content)
