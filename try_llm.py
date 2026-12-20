import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
base = os.environ["LLM_BASE_URL"].rstrip("/")
headers = {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"}

print("=== Modèles disponibles ===")
r = requests.get(base + "/models", headers=headers, timeout=30)
print(r.status_code)
for m in r.json().get("data", []):
    print(" ", m["id"])

model = os.environ["LLM_MODEL"]
print(f"\n=== Test rapide avec {model} ===")
t = time.time()
r = requests.post(
    base + "/chat/completions",
    headers=headers,
    json={"model": model, "max_tokens": 20,
          "messages": [{"role": "user", "content": "Réponds juste : OK"}]},
    timeout=120,
)
print(r.status_code, f"{time.time() - t:.1f} s")
print(r.text[:300])