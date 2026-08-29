import re

def fix_test5():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()
        
    content = content.replace('title = Title(id=999, title="Price Lineage Test Title")', 'title = Title(id=999, title="Price Lineage Test Title", crm_title_name="CRM Test Title")')
    
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write(content)

fix_test5()
print("Fixed.")
