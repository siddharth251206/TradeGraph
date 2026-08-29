import re

with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('best.crm_contract_no', 'getattr(best, "crm_contract_no", getattr(best, "contract_id", None))')
content = content.replace('rights_records[0].crm_contract_no', 'getattr(rights_records[0], "crm_contract_no", getattr(rights_records[0], "contract_id", None))')
content = content.replace('active_records[0].crm_contract_no', 'getattr(active_records[0], "crm_contract_no", getattr(active_records[0], "contract_id", None))')

# Also fix best.exclusivity
content = content.replace('best.exclusivity', 'getattr(best, "exclusivity", None)')

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Done")
