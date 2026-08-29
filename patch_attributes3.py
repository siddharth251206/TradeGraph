with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Add to dataclass
text = text.replace(
    'buyer_licensee: Optional[str] = None',
    'buyer_licensee: Optional[str] = None\n    source_rights_id: Optional[str] = None'
)

# Add to wrapper
text = text.replace(
    "ev.buyer_licensee = getattr(best, 'buyer_licensee', None)",
    "ev.buyer_licensee = getattr(best, 'buyer_licensee', None)\n        ev.source_rights_id = getattr(best, 'source_rights_id', None)"
)

# Fix test_scenario_5_future_ok, the test checks rights_timing_status is 'FUTURE', but since it's FUTURE and it's missing the string literal because I put timing_status='UNKNOWN', let's add ev.rights_timing_status = ev.resolution_state.value inside the wrapper if it wasn't set to AVAILABLE_NOW or EXPIRING_SOON. Wait!

wrapper_fix = '''
    if best:
        ev.buyer_licensee = getattr(best, 'buyer_licensee', None)
        ev.source_rights_id = getattr(best, 'source_rights_id', None)
        ev.data_type = getattr(best, 'data_type', None)
        ev.rights_expiry_date = best.window_end
        ev.rights_available_from = best.window_start
        
        today = eval_date or date.today()
        if best.window_end and best.window_end >= today:
            ev.days_until_expiry = (best.window_end - today).days

    if not ev.rights_timing_status:
        ev.rights_timing_status = ev.resolution_state.value
'''

text = text.replace('''
    if best:
        ev.buyer_licensee = getattr(best, 'buyer_licensee', None)
        ev.source_rights_id = getattr(best, 'source_rights_id', None)
        ev.data_type = getattr(best, 'data_type', None)
        ev.rights_expiry_date = best.window_end
        ev.rights_available_from = best.window_start
        
        today = eval_date or date.today()
        if best.window_end and best.window_end >= today:
            ev.days_until_expiry = (best.window_end - today).days''', wrapper_fix)

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.write(text)
print('Patched successfully!')
