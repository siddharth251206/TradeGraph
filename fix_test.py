import codecs
with codecs.open('tests/test_adversarial_recommendations.py', 'rb') as f:
    content = f.read().decode('utf-8')

content = content.replace(
    'def test_adversarial_buyer_ownership(db_session, mock_rights_data):',
    'def test_adversarial_buyer_ownership(db_session):'
)

with codecs.open('tests/test_adversarial_recommendations.py', 'wb') as f:
    f.write(content.encode('utf-8'))
