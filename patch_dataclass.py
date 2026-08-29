import re

def fix_dataclass():
    with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
        content = f.read()

    if "price: Optional[float] = None" not in content:
        content = content.replace(
            "rights_data_version: Optional[str] = None",
            "rights_data_version: Optional[str] = None\n    price: Optional[float] = None\n    currency: Optional[str] = None"
        )
        
    with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
        f.write(content)

def fix_test9():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()
        
    content = content.replace('price=50000.0', 'total_amount=50000.0')
    
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write(content)

fix_dataclass()
fix_test9()
print("Fixed.")
