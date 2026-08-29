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

# Now we need to add these fields to ALL RightsEvaluation( constructions where best is available.
# Actually, it's easier to just post-process the constructed object!

# But wait, python returns directly.
# Let's replace the return statements with assigning to a variable 'ev' and then returning 'ev'.
