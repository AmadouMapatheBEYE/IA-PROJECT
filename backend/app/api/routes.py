"""
API REST FastAPI + Server-Sent Events (SSE).

Routes :
  POST   /workflows                      Créer un workflow
  GET    /workflows/{id}                 Charger
  PUT    /workflows/{id}                 Enregistrer
  POST   /workflows/{id}/validate        Valider (retourne liste d'erreurs)
  POST   /workflows/{id}/run             Lancer une exécution → run_id
  GET    /runs/{run_id}/events           Stream SSE des événements
  POST   /runs/{run_id}/decision         Approuver / Refuser (human-in-the-loop)
  GET    /workflows/{id}/runs            Historique des exécutions
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import AsyncIterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.compiler.schema import Workflow
from app.compiler.validator import valider
from app.agent.runner import Runner

logger = logging.getLogger(__name__)
router = APIRouter()

# ------------------------------------------------------------------
# Stockage en mémoire (remplacé par SQLAlchemy en production)
# ------------------------------------------------------------------

_workflows: dict[str, dict] = {}           # id → dict JSON
_runners: dict[str, Runner] = {}          # run_id → Runner
_historique: dict[str, list[str]] = {}    # workflow_id → [run_id]
_runs_meta: dict[str, dict] = {}          # run_id → meta


# ------------------------------------------------------------------
# Modèles de requête
# ------------------------------------------------------------------

class RunRequest(BaseModel):
    message: str


class DecisionRequest(BaseModel):
    approuver: bool


# ------------------------------------------------------------------
# Workflows CRUD
# ------------------------------------------------------------------

@router.post("/workflows", status_code=201)
async def creer_workflow(wf_data: dict):
    wid = wf_data.get("id") or str(uuid.uuid4())
    wf_data["id"] = wid
    _workflows[wid] = wf_data
    _historique[wid] = []
    return {"id": wid}


@router.get("/workflows/{wid}")
async def charger_workflow(wid: str):
    if wid not in _workflows:
        raise HTTPException(404, f"Workflow '{wid}' introuvable")
    return _workflows[wid]


@router.put("/workflows/{wid}")
async def enregistrer_workflow(wid: str, wf_data: dict):
    wf_data["id"] = wid
    _workflows[wid] = wf_data
    if wid not in _historique:
        _historique[wid] = []
    return {"id": wid}


# ------------------------------------------------------------------
# Validation
# ------------------------------------------------------------------

@router.post("/workflows/{wid}/validate")
async def valider_workflow(wid: str):
    if wid not in _workflows:
        raise HTTPException(404, f"Workflow '{wid}' introuvable")
    try:
        wf = Workflow(**_workflows[wid])
    except Exception as e:
        return {"valide": False, "erreurs": [{"bloc": None, "message": str(e)}]}
    erreurs = valider(wf)
    return {"valide": len(erreurs) == 0, "erreurs": erreurs}


# ------------------------------------------------------------------
# Exécution
# ------------------------------------------------------------------

@router.post("/workflows/{wid}/run", status_code=201)
async def lancer_execution(wid: str, req: RunRequest):
    if wid not in _workflows:
        raise HTTPException(404, f"Workflow '{wid}' introuvable")

    try:
        wf = Workflow(**_workflows[wid])
    except Exception as e:
        raise HTTPException(422, str(e))

    erreurs = valider(wf)
    if erreurs:
        raise HTTPException(422, {"erreurs": erreurs})

    runner = Runner(wf)
    run_id = runner.run_id
    _runners[run_id] = runner
    _historique.setdefault(wid, []).append(run_id)
    _runs_meta[run_id] = {
        "run_id": run_id,
        "workflow_id": wid,
        "message": req.message,
        "statut": "en_cours",
    }

    # Lancer l'exécution en arrière-plan et stocker les événements
    asyncio.create_task(_executer_en_fond(runner, req.message, run_id))

    return {"run_id": run_id}


async def _executer_en_fond(runner: Runner, message: str, run_id: str):
    async for _ in runner.executer(message):
        pass
    if _runs_meta.get(run_id):
        _runs_meta[run_id]["statut"] = "termine"


# ------------------------------------------------------------------
# Streaming SSE
# ------------------------------------------------------------------

@router.get("/runs/{run_id}/events")
async def stream_evenements(run_id: str, request: Request):
    if run_id not in _runners:
        raise HTTPException(404, f"Run '{run_id}' introuvable")

    runner = _runners[run_id]

    async def generateur() -> AsyncIterator[str]:
        # Rejouer les événements déjà produits
        for evt in runner.evenements:
            yield f"data: {json.dumps(evt.to_dict(), ensure_ascii=False)}\n\n"

        # Attendre les nouveaux événements (polling simple)
        dernier_index = len(runner.evenements)
        while True:
            if await request.is_disconnected():
                break
            nouveaux = runner.evenements[dernier_index:]
            for evt in nouveaux:
                yield f"data: {json.dumps(evt.to_dict(), ensure_ascii=False)}\n\n"
            dernier_index += len(nouveaux)

            # Terminer si l'exécution est finie
            if _runs_meta.get(run_id, {}).get("statut") == "termine":
                yield "data: {\"type\": \"stream_fin\"}\n\n"
                break

            await asyncio.sleep(0.3)

    return StreamingResponse(
        generateur(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ------------------------------------------------------------------
# Decision human-in-the-loop
# ------------------------------------------------------------------

@router.post("/runs/{run_id}/decision")
async def decision(run_id: str, req: DecisionRequest):
    if run_id not in _runners:
        raise HTTPException(404, f"Run '{run_id}' introuvable")

    runner = _runners[run_id]
    _runs_meta[run_id]["statut"] = "en_cours"

    asyncio.create_task(_reprendre_en_fond(runner, req.approuver, run_id))
    return {"run_id": run_id, "approuver": req.approuver}


async def _reprendre_en_fond(runner: Runner, approuver: bool, run_id: str):
    async for _ in runner.reprendre(approuver):
        pass
    if _runs_meta.get(run_id):
        _runs_meta[run_id]["statut"] = "termine"


# ------------------------------------------------------------------
# Historique
# ------------------------------------------------------------------

@router.get("/workflows/{wid}/runs")
async def historique_runs(wid: str):
    if wid not in _historique:
        raise HTTPException(404, f"Workflow '{wid}' introuvable")
    runs = [
        _runs_meta[rid]
        for rid in _historique[wid]
        if rid in _runs_meta
    ]
    return {"runs": runs}
