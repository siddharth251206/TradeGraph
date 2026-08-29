from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
session = sessionmaker(bind=engine)()
load_embedding_model()
load_title_embeddings(session)

pline = RecommendationPipeline(session)

# S7 (Sci-Fi)
b7 = StructuredBrief(territory="US", platform="SVOD", 
    content_preferences="Space, aliens, futuristic",
    semantic_intent="Action packed sci-fi adventure with space travel."
)
r7 = pline.run(b7)
print("S7 candidates:", len(r7.slate.titles))
if len(r7.slate.titles) > 0:
    for t in r7.slate.titles[:3]:
        print(f"Title: {t.title_name} - Score: {t.final_score} - S_match: {getattr(t, 'semantic_match', None)}")
print("S7 stage5 rejects:")
for rc in getattr(r7.slate, 'stage5_rejected_candidates', [])[:5]:
    print(f" - {rc.get('reason')}")
