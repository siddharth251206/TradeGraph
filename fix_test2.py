with open("tests/test_rights_intelligence.py", 'r') as f:
    content = f.read()

content = content.replace("if model.__name__ == \"Title\"", "if getattr(model, 'class_', model).__name__ == \"Title\"")
content = content.replace("elif model.__name__ == \"Territory\"", "elif getattr(model, 'class_', model).__name__ == \"Territory\"")
content = content.replace("elif model.__name__ == \"RightsTypeLookup\"", "elif getattr(model, 'class_', model).__name__ == \"RightsTypeLookup\"")
content = content.replace("elif model.__name__ == \"RightsUnit\"", "elif getattr(model, 'class_', model).__name__ == \"RightsUnit\"")

with open("tests/test_rights_intelligence.py", 'w') as f:
    f.write(content)
print("Fixed test_rights_intelligence.py")
