import os
import sys
import requests
import json

sys.path.insert(0, os.path.abspath('.'))
from src.config.settings import settings

def check_health():
    print("=== Ollama Health Diagnostic ===")
    
    base_url = settings.llm_base_url.rstrip("/")
    model = settings.llm_model
    
    print(f"Provider Config: {settings.llm_provider}")
    print(f"Base URL: {base_url}")
    print(f"Model: {model}")
    print("-" * 30)
    
    # 1. Check if Ollama is reachable
    print("1. Checking if Ollama is reachable...")
    try:
        res = requests.get(base_url, timeout=5)
        res.raise_for_status()
        print("   [OK] Ollama is reachable.")
    except Exception as e:
        print(f"   [FAIL] Could not reach Ollama: {e}")
        sys.exit(1)
        
    # 2. Check if model is available
    print(f"2. Checking if model '{model}' is available...")
    try:
        res = requests.get(f"{base_url}/api/tags", timeout=5)
        res.raise_for_status()
        tags = res.json().get("models", [])
        available_models = [m["name"] for m in tags]
        
        # Exact match or prefix match (e.g. llama3.1 vs llama3.1:latest)
        if any(m == model or m.startswith(f"{model}:") for m in available_models):
            print(f"   [OK] Model '{model}' is available.")
        else:
            print(f"   [FAIL] Model '{model}' not found in available models: {available_models}")
            sys.exit(1)
    except Exception as e:
        print(f"   [FAIL] Could not list models: {e}")
        sys.exit(1)
        
    # 3. Test inference
    print("3. Testing inference (JSON mode)...")
    payload = {
        "model": model,
        "prompt": "Return a JSON object with a single key 'status' set to 'ok'.",
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": 50
        }
    }
    
    try:
        res = requests.post(f"{base_url}/api/generate", json=payload, timeout=15)
        res.raise_for_status()
        data = res.json()
        response_text = data.get("response", "").strip()
        parsed = json.loads(response_text)
        
        if parsed.get("status") == "ok":
            print("   [OK] Inference successful.")
        else:
            print(f"   [FAIL] Inference succeeded but returned unexpected JSON: {parsed}")
            sys.exit(1)
    except Exception as e:
        print(f"   [FAIL] Inference test failed: {e}")
        sys.exit(1)
        
    print("-" * 30)
    print("Diagnostic result: GREEN (All checks passed)")

if __name__ == "__main__":
    check_health()
