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

b = StructuredBrief(territory="US", platform="SVOD", 
    content_preferences="Urgent window starting immediately in US SVOD."
)
r = pline.run(b)
print("candidates:", len(r.slate.titles))
if len(r.slate.titles) > 0:
    for t in r.slate.titles[:5]:
        print(f"Title: {t.title_name} - Score: {t.final_score}")
        print(t.explanations)
else:
    print("S5 stage5 rejects:")
    for rc in getattr(r.slate, 'stage5_rejected_candidates', [])[:5]:
        print(f" - {rc.get('title_name')} : {rc.get('reason')} : {rc.get('final_score')}")
