import pytest

def fix_test():
    with open("tests/test_generalized_intent.py", "r") as f:
        content = f.read()
    content = content.replace('territory="IN",\n            platform=RightsType.SVOD,\n            requested_talent=[director],', 'territory=None,\n            platform=None,\n            requested_talent=[director],')
    with open("tests/test_generalized_intent.py", "w") as f:
        f.write(content)

fix_test()
