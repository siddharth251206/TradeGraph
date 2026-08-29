import requests
import time
import subprocess
import signal
import sys
import os

proc = subprocess.Popen([sys.executable, "local_ui.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

start_time = time.time()
server_up = False
output = []
while time.time() - start_time < 30:
    line = proc.stdout.readline()
    if not line:
        break
    output.append(line.strip())
    print(line.strip())
    if "Uvicorn running on" in line or "Application startup complete" in line:
        server_up = True
        break
    if "Embedding model loaded" in line:
        pass

if not server_up:
    print("Server failed to start")
    proc.kill()
    sys.exit(1)

# Now send a test request
resp = requests.get("http://127.0.0.1:8002/")
print(f"Index status: {resp.status_code}")

resp = requests.post("http://127.0.0.1:8002/run_with_verification", json={
    "territory": "US", "platform": "SVOD"
})
if resp.status_code == 200:
    data = resp.json()
    print("Request successful:", data.get("fallback_warning"), len(data.get("slate", [])))
else:
    print("Request failed:", resp.text)

proc.kill()
