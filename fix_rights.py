import re

with open("src/engine/rights_intelligence.py", "r") as f:
    text = f.read()

old_query = """        titles_by_id: dict[int, Title] = {
            t.id: t
            for t in self._db.query(Title).filter(Title.id.in_(all_title_ids)).all()
        }"""

new_query = """        # Optimize extraction: only fetch required fields, not the heavy embedding_json
        titles_by_id: dict[int, dict] = {
            row.id: {"crm_title_name": row.crm_title_name, "title": row.title}
            for row in self._db.query(Title.id, Title.crm_title_name, Title.title).filter(Title.id.in_(all_title_ids)).all()
        }"""
text = text.replace(old_query, new_query)

# Also fix the usage of title_obj
text = text.replace(
    'title_name=titles_by_id[tid].crm_title_name if tid in titles_by_id else ""',
    'title_name=titles_by_id[tid]["crm_title_name"] if tid in titles_by_id and titles_by_id[tid]["crm_title_name"] else ""'
)

text = text.replace(
    'title_obj = titles_by_id.get(title_id)\n            title_name = title_obj.title if title_obj else f"Title#{title_id}"',
    'title_dict = titles_by_id.get(title_id)\n            title_name = title_dict["title"] if title_dict and title_dict.get("title") else f"Title#{title_id}"'
)

with open("src/engine/rights_intelligence.py", "w") as f:
    f.write(text)

