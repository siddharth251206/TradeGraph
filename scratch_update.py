import re
with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    content = f.read()

def repl(m):
    if 'price=' in m.group(0):
        return m.group(0)
    
    last_paren_idx = m.group(0).rfind(')')
    if last_paren_idx == -1:
        return m.group(0)
    
    injection = '    price=getattr(best, "price", None),\n            currency=getattr(best, "currency", None),\n        '
    return m.group(0)[:last_paren_idx] + injection + m.group(0)[last_paren_idx:]

new_content = re.sub(r'RightsEvaluation\([^)]*crm_contract_no=best\.crm_contract_no[^)]*\)', repl, content, flags=re.DOTALL)

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.write(new_content)
print('Done')
