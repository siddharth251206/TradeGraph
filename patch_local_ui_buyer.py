with open("local_ui.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if "@app.post(\"/run_with_verification\")" in line:
        new_lines.append(line)
        new_lines.append("async def run_with_verification(request: Request, buyer_account_id: int | None = None, db: Session = Depends(get_db)):\n")
        continue

    if "async def run_with_verification(request: Request, db: Session = Depends(get_db)):" in line:
        # Skip original signature
        continue
    
    if "result = pipeline.recommend_now(brief=brief)" in line:
        new_lines.append("        result = pipeline.recommend_now(brief=brief, buyer_account_id=buyer_account_id)\n")
        continue
        
    new_lines.append(line)

with open("local_ui.py", "w", encoding="utf-8") as f:
    f.writelines(new_lines)
