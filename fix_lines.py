with open("local_ui.py", "r") as f:
    content = f.read()

content = content.replace("\ntitles = []", "\n        titles = []")

with open("local_ui.py", "w") as f:
    f.write(content)
