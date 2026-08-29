def test():
    with open("run_benchmark.py", "r") as f:
        content = f.read()
    
    if "load_embedding_model" not in content:
        import_str = "import src.engine.pipeline as pipeline_mod\nfrom src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings\n"
        content = content.replace("import src.engine.pipeline as pipeline_mod\n", import_str)
        
        load_str = "    session = Session()\n\n    print('Loading embeddings for real verification...')\n    load_embedding_model()\n    load_title_embeddings(session)\n"
        content = content.replace("    session = Session()\n", load_str)
        
        with open("run_benchmark.py", "w") as f:
            f.write(content)

test()
