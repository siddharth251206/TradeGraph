import os
import re

def fix_file(filepath):
    with open(filepath, 'r') as f:
        content = f.read()

    # Replace `entities[0] == ` with `getattr(entities[0], "class_", entities[0]) is `
    content = content.replace("entities[0] == Territory:", "getattr(entities[0], 'class_', entities[0]) is Territory:")
    content = content.replace("entities[0] == RightsTypeLookup:", "getattr(entities[0], 'class_', entities[0]) is RightsTypeLookup:")
    content = content.replace("entities[0] == Title:", "getattr(entities[0], 'class_', entities[0]) is Title:")
    content = content.replace("entities[0] == RightsUnit:", "getattr(entities[0], 'class_', entities[0]) is RightsUnit:")
    
    with open(filepath, 'w') as f:
        f.write(content)
    print(f"Fixed {filepath}")

fix_file("tests/test_canonical_rights_type.py")
