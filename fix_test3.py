with open("tests/test_price_lineage.py", 'r') as f:
    content = f.read()

content = content.replace('status="available"', 'status="Active"')

with open("tests/test_price_lineage.py", 'w') as f:
    f.write(content)
print("Fixed test_price_lineage.py")
