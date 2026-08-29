import re

with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Add to dataclass
old_dataclass = '''    rights_timing_status: Optional[str] = None
    data_type: Optional[str] = None
    is_eligible_with_future: bool = False'''

new_dataclass = '''    rights_timing_status: Optional[str] = None
    data_type: Optional[str] = None
    is_eligible_with_future: bool = False
    rights_expiry_date: Optional[object] = None  # Using object for date
    rights_available_from: Optional[object] = None
    days_until_expiry: Optional[int] = None
    buyer_licensee: Optional[str] = None'''
text = text.replace(old_dataclass, new_dataclass)


# Now rename resolve_rights to _resolve_rights_inner
# and define resolve_rights at the end of the file. Wait, RightsIntelligenceService uses it.
# We must inject the wrapper right before RightsIntelligenceService.
text = text.replace('def resolve_rights(', 'def _resolve_rights_inner(')

wrapper = '''
def resolve_rights(
    title_id: int,
    title_name: str,
    territory: str,
    platform: Optional[str],
    rights_type_requested: Optional[str],
    window_start_requested: Optional[date],
    window_end_requested: Optional[date],
    episode_from_requested: Optional[int],
    episode_to_requested: Optional[int],
    rights_records: list,
    rights_data_version: Optional[str],
    eval_date: Optional[date] = None,
    future_availability_ok: bool = False,
    expiry_soon_days: int = 0,
) -> RightsEvaluation:
    ev = _resolve_rights_inner(
        title_id=title_id,
        title_name=title_name,
        territory=territory,
        platform=platform,
        rights_type_requested=rights_type_requested,
        window_start_requested=window_start_requested,
        window_end_requested=window_end_requested,
        episode_from_requested=episode_from_requested,
        episode_to_requested=episode_to_requested,
        rights_records=rights_records,
        rights_data_version=rights_data_version,
        eval_date=eval_date,
        future_availability_ok=future_availability_ok,
        expiry_soon_days=expiry_soon_days,
    )
    
    # Try to find the best record matching the returned contract number if possible, or just look through records
    best = None
    for r in rights_records:
        if ev.rights_record_id and r.id == ev.rights_record_id:
            best = r
            break
            
    if best:
        ev.buyer_licensee = getattr(best, 'buyer_licensee', None)
        ev.data_type = getattr(best, 'data_type', None)
        ev.rights_expiry_date = best.window_end
        ev.rights_available_from = best.window_start
        
        today = eval_date or date.today()
        if best.window_end and best.window_end >= today:
            ev.days_until_expiry = (best.window_end - today).days

    return ev

class RightsIntelligenceService:
'''

text = text.replace('class RightsIntelligenceService:', wrapper)

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.write(text)
print('Patched successfully!')
