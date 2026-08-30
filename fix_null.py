import codecs
with codecs.open('tests/test_adversarial_recommendations.py', 'rb') as f:
    content = f.read()
# Replace null bytes
content = content.replace(b'\x00', b'')
with codecs.open('tests/test_adversarial_recommendations.py', 'wb') as f:
    f.write(content)
