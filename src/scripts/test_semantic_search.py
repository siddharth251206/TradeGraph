"""
Demo script to test the Semantic Search engine (Stage 3).

This script will:
1. Insert three dummy movies into our catalog.
2. Generate AI embeddings for their synopses.
3. Run the exact semantic search used in Stage 3 for "patriotic movies".
4. Print out the ranked results!
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from src.db.session import SessionLocal
from src.db.models import Title
from src.engine import stage3_content_intelligence as stage3


DUMMY_MOVIES = [
    # Patriotic / Military
    {"crm_title_name": "Uri", "title": "Uri: The Surgical Strike", "genres": ["Action", "Drama"], "synopsis": "Following the roque assassination of Indian military personnel, Major Vihaan Singh Shergill of the Indian Army leads a covert operation against a group of militants who attacked a base in Uri, Kashmir. A deeply patriotic and intense military action film."},
    {"crm_title_name": "Border", "title": "Border", "genres": ["Action", "War"], "synopsis": "In 1971, a small battalion of Indian soldiers in Longewala goes up against a large Pakistani strike force. An epic patriotic war film about sacrifice and duty."},
    
    # Romance / Drama
    {"crm_title_name": "DDLJ", "title": "Dilwale Dulhania Le Jayenge", "genres": ["Romance", "Drama"], "synopsis": "Two young non-resident Indians fall in love during a vacation through Europe with their friends. A classic romantic comedy about love, family, and tradition."},
    {"crm_title_name": "K3G", "title": "Kabhi Khushi Kabhie Gham", "genres": ["Romance", "Family"], "synopsis": "A wealthy family faces misunderstandings and heartbreak when their adopted son chooses to marry a woman from a lower socioeconomic class. A sprawling family melodrama."},
    
    # High-Octane Action
    {"crm_title_name": "Jawan", "title": "Jawan", "genres": ["Action", "Thriller"], "synopsis": "A high-octane action thriller which outlines the emotional journey of a man who is set to rectify the wrongs in the society."},
    {"crm_title_name": "Pathaan", "title": "Pathaan", "genres": ["Action", "Spy"], "synopsis": "An Indian spy races against time to stop a rogue mercenary group from unleashing a deadly virus. Explosive spy thriller with global stakes."},
    
    # Sci-Fi / Fantasy
    {"crm_title_name": "Koi_Mil_Gaya", "title": "Koi... Mil Gaya", "genres": ["Sci-Fi", "Family"], "synopsis": "A developmentally disabled young man discovers an alien spacecraft and befriends an extraterrestrial who grants him extraordinary abilities. A heartwarming sci-fi family film."},
    {"crm_title_name": "Brahmastra", "title": "Brahmastra Part One: Shiva", "genres": ["Fantasy", "Action"], "synopsis": "A young man discovers he has the power of fire and a connection to a secret society of guardians protecting ancient divine weapons. A visually stunning fantasy epic."},
    
    # Comedy
    {"crm_title_name": "Hera_Pheri", "title": "Hera Pheri", "genres": ["Comedy"], "synopsis": "Three unemployed men looking for answers to all their money problems find themselves involved in a kidnapping scheme that goes hilariously wrong. A cult classic comedy of errors."},
    {"crm_title_name": "3_Idiots", "title": "3 Idiots", "genres": ["Comedy", "Drama"], "synopsis": "Two friends search for their long-lost companion, revisiting their college days and recalling the lessons he taught them about thinking differently. A touching comedy about education and friendship."}
]


def run_demo():
    print("--- RECOMMENDATION ENGINE: SEMANTIC SEARCH DEMO ---")
    
    # 1. Load the AI Model
    print("\n[1/4] Loading the AI Embedding Model (MiniLM)...")
    start = time.time()
    stage3.load_embedding_model()
    print(f"      Model loaded in {time.time() - start:.2f} seconds.")

    db = SessionLocal()
    
    try:
        # 2. Insert dummy movies and generate embeddings
        print(f"\n[2/4] Injecting catalog of {len(DUMMY_MOVIES)} diverse movies and generating embeddings...")
        db.query(Title).delete()
        db.commit()

        for movie in DUMMY_MOVIES:
            content_dna = f"{movie['title']}. Genres: {', '.join(movie['genres'])}. {movie['synopsis']}"
            vector = stage3.embed_brief(content_dna)
            title_record = Title(
                crm_title_name=movie["crm_title_name"],
                title=movie["title"],
                genres=movie["genres"],
                synopsis=movie["synopsis"],
                embedding_json=vector.tolist()
            )
            db.add(title_record)
        
        db.commit()
        print("      Movies successfully saved to the database.")

        # 3. Load embeddings into memory
        print("\n[3/4] Loading embedding matrix from Database to Engine memory...")
        loaded_count = stage3.load_title_embeddings(db)
        print(f"      Loaded {loaded_count} movies into memory matrix.")

        # 4. Perform multiple searches!
        queries = [
            "patriotic movies with soldiers",
            "funny movies about college or friends",
            "epic fantasy or aliens"
        ]
        
        all_ids = stage3._title_ids 

        for query in queries:
            print(f"\n========================================================")
            print(f"Running Buyer Brief Query: '{query}'")
            print(f"========================================================")
            
            query_vector = stage3.embed_brief(query)
            results = stage3.semantic_search(
                brief_embedding=query_vector,
                available_title_ids=all_ids,
                top_k=3,
                exploration_fraction=0.0
            )

            print("RESULTS (Ranked by AI Semantic Match):")
            for rank, (title_id, score) in enumerate(results, 1):
                title_obj = db.query(Title).filter(Title.id == title_id).first()
                match_percentage = score * 100
                print(f"  #{rank} | {title_obj.title:35s} | {match_percentage:.1f}% Match")

    finally:
        db.close()


if __name__ == "__main__":
    run_demo()
