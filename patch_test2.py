import re

def fix_test_file2():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()

    # In test_2 and test_3, we instantiate RightsUnit and pass to resolve_rights.
    # We should instantiate RightsRecord instead since that's what production uses.
    
    # Let's replace RightsUnit( in those tests with RightsRecord(
    # and valid_from/valid_to with window_start/window_end
    # contract_id with crm_contract_no
    # price with total_amount
    
    # but wait, test_1 is testing RightsUnit persistence. It SHOULD use RightsUnit.
    
    # We will just do targeted replaces.
    lines = content.split('\n')
    out = []
    in_test_1 = False
    
    for line in lines:
        if "def test_1_rights_unit_persistence" in line:
            in_test_1 = True
        if "def test_2" in line:
            in_test_1 = False
            
        if not in_test_1:
            line = line.replace('RightsUnit(', 'RightsRecord(')
            line = line.replace('contract_id="TEST-', 'crm_contract_no="TEST-')
            line = line.replace('valid_from=date', 'window_start=date')
            line = line.replace('valid_to=date', 'window_end=date')
            line = line.replace('price=100000.0,', 'total_amount=100000.0,')
            line = line.replace('rights_type_id=1,', 'rights_type="SVOD",')
            
        out.append(line)
        
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
        
fix_test_file2()
print("Fixed test models.")
