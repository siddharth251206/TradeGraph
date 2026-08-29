import re

with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
in_rights_eval = False

for i, line in enumerate(lines):
    if line.strip() == 'source_rights_id: Optional[str] = None':
        new_lines.append(line)
        new_lines.append('    price: Optional[float] = None\n')
        new_lines.append('    currency: Optional[str] = None\n')
        continue
    
    # We want to add price and currency when returning RightsEvaluation where best is used.
    # We can search for 'data_type=getattr(best, "data_type", None)'
    if line.strip().startswith('data_type=getattr(best, "data_type", None)'):
        new_lines.append(line)
        new_lines.append('            price=getattr(best, "price", None),\n')
        new_lines.append('            currency=getattr(best, "currency", None),\n')
        continue
        
    # Also find 'exclusivity=getattr(best, "exclusivity", None)' in the AVAILABLE return block
    if line.strip().startswith('source_rights_id=getattr(best, "source_rights_id", None),'):
        new_lines.append(line)
        new_lines.append('        price=getattr(best, "price", None),\n')
        new_lines.append('        currency=getattr(best, "currency", None),\n')
        continue
    
    new_lines.append(line)

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print('Done')
