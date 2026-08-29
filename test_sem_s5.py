import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings
from src.engine.stage3_content_intelligence import semantic_search, embed_brief

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
session = sessionmaker(bind=engine)()
load_embedding_model()
load_title_embeddings(session)

b = embed_brief("Urgent window starting immediately in US SVOD.")
res = semantic_search(b, [10, 11, 12, 13, 14, 91, 92, 93, 110, 203, 150, 175])
print(res[:10])
