import re

def patch_file():
    with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # We want to add price and currency to every instantiation of RightsEvaluation in resolve_rights
    
    lines = content.split('\n')
    out = []
    in_best = False
    for line in lines:
        # Check if we're in the section that has 'best' defined
        if "best = active_records_sorted[0]" in line:
            in_best = True
        
        # In python files, if we see 'crm_contract_no=best.crm_contract_no,'
        # and we haven't already added price/currency, we add it.
        # But wait, we might have already run the script and added it.
        # Let's filter out previously added lines to avoid duplication.
        if "price=getattr(best," in line or "currency=getattr(best," in line:
            continue

        out.append(line)
        if in_best and "crm_contract_no=best.crm_contract_no," in line:
            out.append("            price=getattr(best, 'price', getattr(best, 'total_amount', None)),")
            out.append("            currency=getattr(best, 'currency', None),")
            
    with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
    
patch_file()
print("Patched.")
