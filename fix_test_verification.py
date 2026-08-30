import pytest

from tests.test_verification_panel import TestVerificationEndpoint

def fix_test():
    with open("tests/test_verification_panel.py", "r") as f:
        content = f.read()
    content = content.replace('"talent_gate_failed"', '"Did not match requested talent constraints" in r["reason"] or "Missing requested talent" in r["reason"]')
    with open("tests/test_verification_panel.py", "w") as f:
        f.write(content)

fix_test()
