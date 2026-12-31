"""Warm a preinstalled Ollama model, then run the actual diagnostic graph."""
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agents import FAULTS, diagnose, simulate

model = os.environ["OLLAMA_MODEL"]
url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
with httpx.Client(timeout=900, trust_env=False) as client:
    result = client.post(url + "/api/generate", json={
        "model": model, "prompt": "Return the single word ready.",
        "stream": False, "options": {"temperature": 0, "num_predict": 4}
    }).raise_for_status().json()
    assert result.get("done") and result["response"].strip()
    print("Local generation verified:", result["model"], flush=True)

matches = 0
for fault in FAULTS:
    diagnosis = diagnose(simulate(fault), [], 1)
    assert diagnosis["fault"] == fault
    matches += diagnosis["source"] == "Rules + Ollama"
    print(fault, diagnosis["source"], flush=True)
print(f"{matches}/{len(FAULTS)} reviewer labels corroborated the simulated diagnosis")
if not matches:
    raise SystemExit("No model corroboration observed. Verify model latency and responses.")
