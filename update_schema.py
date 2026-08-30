import sys
with open('src/api/schemas/recommend.py', 'r') as f:
    content = f.read()

# Add SellerPitch schema
schema_insert = '''
class SellerPitch(BaseModel):
    why_this_title: str
    selling_points: list[str]
    caveats: list[str]
'''
content = content.replace('class SlateTitle(BaseModel):', schema_insert + '\nclass SlateTitle(BaseModel):')

# Replace seller_pitch: list[str] with SellerPitch
content = content.replace(
    'seller_pitch: list[str] = Field(default_factory=list, description="Pitch points for the seller")',
    'seller_pitch: SellerPitch | None = Field(default=None, description="Structured pitch info for the seller")'
)

with open('src/api/schemas/recommend.py', 'w') as f:
    f.write(content)
