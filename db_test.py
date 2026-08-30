import sqlite3
conn = sqlite3.connect('recommendation_engine.db')
cur = conn.cursor()
cur.execute('''
SELECT t.title, u.price 
FROM titles t 
JOIN rights_records r ON t.id = r.title_id 
JOIN rights_units u ON r.id = u.rights_record_id 
WHERE t.title IN ('RRR', 'Salaar: Part 1 - Ceasefire', 'Devara: Part 1')
''')
for row in cur.fetchall():
    print(row[0], row[1])
