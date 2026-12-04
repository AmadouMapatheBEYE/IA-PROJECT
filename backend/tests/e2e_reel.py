"""
Joue le scénario imposé contre une API lancée et un vrai modèle, en approuvant chaque écriture.
    python tests/e2e_reel.py [modele] [url]
Non collecté par pytest (il faut Ollama et plusieurs minutes sur CPU).
"""
import json
import sys
import time

import httpx

DEMANDE = ("Calcule la moyenne de chaque étudiant, ajoute une colonne Moyenne, crée resultats.xlsx "
           "avec le classement, puis range les anciens fichiers dans un dossier archives")


def jouer(api, modele: str) -> None:
    workflow = api.get("/scenarios/notes-m2gl").json()
    next(n for n in workflow["nodes"] if n["type"] == "agent")["data"]["model"] = modele
    wid = api.post("/workflows", json=workflow).json()["id"]
    run_id = api.post(f"/workflows/{wid}/runs", json={"message": DEMANDE}).json()["run_id"]
    debut, vu = time.time(), 0
    while True:
        run = api.get(f"/runs/{run_id}").json()
        for e in run["events"][vu:]:
            if e["type"] != "node_start":
                print(f"[{time.time() - debut:6.0f}s] {e['type']}: {json.dumps(e['data'], ensure_ascii=False)[:300]}", flush=True)
        vu = len(run["events"])
        if run["status"] == "waiting" and run["events"][-1]["type"] == "interrupt":
            api.post(f"/runs/{run_id}/decision", json={"approve": True})
        elif run["status"] in ("done", "error", "cancelled"):
            break
        time.sleep(2)
    print("statut :", run["status"], "| appels :", [j["function"] for j in run["tool_logs"]])


if __name__ == "__main__":
    url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000"
    jouer(httpx.Client(base_url=url, timeout=60), sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:3b")
