"""API REST et flux SSE."""
from __future__ import annotations

import asyncio
import json
import uuid

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select

from app.agent.runner import Conflit, Moteur
from app.compiler.schema import Workflow
from app.compiler.validator import valider
from app.db import EventRow, RunRow, ToolLogRow, WorkflowRow, maintenant
from app.settings import scenario_path

router = APIRouter()


class DemandeRun(BaseModel):
    message: str = Field(min_length=1)


class Decision(BaseModel):
    approve: StrictBool


def moteur(request: Request) -> Moteur:
    return request.app.state.moteur


def charger(request: Request, wid: str) -> Workflow:
    with moteur(request).db.session() as s:
        ligne = s.get(WorkflowRow, wid)
    if ligne is None:
        raise HTTPException(404, f"Workflow introuvable : {wid}")
    return Workflow.model_validate(ligne.document)


def charger_run(request: Request, run_id: str) -> RunRow:
    with moteur(request).db.session() as s:
        run = s.get(RunRow, run_id)
    if run is None:
        raise HTTPException(404, f"Exécution introuvable : {run_id}")
    return run


def enregistrer(request: Request, wf: Workflow) -> None:
    with moteur(request).db.session.begin() as s:
        s.merge(WorkflowRow(id=wf.id, name=wf.name, document=wf.model_dump(), updated_at=maintenant()))


def resume(run: RunRow) -> dict:
    return {"run_id": run.id, "workflow_id": run.workflow_id, "message": run.message,
            "status": run.status, "created_at": run.created_at}


@router.get("/scenarios/notes-m2gl")
def scenario_demo():
    return json.loads(scenario_path().read_text(encoding="utf-8"))


@router.get("/workflows")
def lister_workflows(request: Request):
    with moteur(request).db.session() as s:
        lignes = s.scalars(select(WorkflowRow).order_by(WorkflowRow.updated_at.desc())).all()
    return [{"id": w.id, "name": w.name, "updated_at": w.updated_at} for w in lignes]


@router.post("/workflows", status_code=201)
def creer_workflow(wf: Workflow, request: Request):
    # Nouvel identifiant si celui fourni est déjà pris (import d'un export par exemple).
    with moteur(request).db.session() as s:
        if not wf.id or s.get(WorkflowRow, wf.id):
            wf.id = f"wf-{uuid.uuid4().hex[:8]}"
    enregistrer(request, wf)
    return {"id": wf.id}


@router.get("/workflows/{wid}")
def lire_workflow(wid: str, request: Request):
    return charger(request, wid)


@router.put("/workflows/{wid}")
def mettre_a_jour(wid: str, wf: Workflow, request: Request):
    wf.id = wid
    enregistrer(request, wf)
    return {"id": wid}


@router.post("/workflows/{wid}/validate")
def valider_workflow(wid: str, request: Request):
    erreurs = valider(charger(request, wid))
    return {"valid": not erreurs, "errors": erreurs}


@router.post("/workflows/{wid}/runs", status_code=201)
def demarrer_run(wid: str, demande: DemandeRun, request: Request):
    wf = charger(request, wid)
    erreurs = valider(wf)
    if erreurs:
        raise HTTPException(422, {"errors": erreurs})
    try:
        return {"run_id": moteur(request).demarrer(wf, demande.message)}
    except Conflit as e:
        raise HTTPException(409, str(e))


@router.get("/workflows/{wid}/runs")
def historique(wid: str, request: Request):
    charger(request, wid)
    with moteur(request).db.session() as s:
        runs = s.scalars(select(RunRow).where(RunRow.workflow_id == wid).order_by(RunRow.created_at.desc())).all()
    return [resume(r) for r in runs]


@router.get("/runs/{run_id}")
def detail_run(run_id: str, request: Request):
    run = charger_run(request, run_id)
    with moteur(request).db.session() as s:
        evenements = s.scalars(select(EventRow).where(EventRow.run_id == run_id).order_by(EventRow.id)).all()
        journal = s.scalars(select(ToolLogRow).where(ToolLogRow.run_id == run_id).order_by(ToolLogRow.id)).all()
    return {
        **resume(run),
        "events": [{"id": e.id, "type": e.type, "data": e.data, "ts": e.ts} for e in evenements],
        "tool_logs": [{"function": j.function, "args": j.args, "duration_ms": j.duration_ms,
                       "result": j.result, "ts": j.ts} for j in journal],
    }


@router.get("/runs/{run_id}/events")
async def flux(run_id: str, request: Request, after: int = 0,
               last_event_id: int | None = Header(default=None)):
    charger_run(request, run_id)
    db = moteur(request).db

    def nouveaux(depuis: int):
        with db.session() as s:
            # Le statut est lu avant les événements pour ne pas perdre les derniers.
            statut = s.get(RunRow, run_id).status
            lignes = s.scalars(select(EventRow).where(
                EventRow.run_id == run_id, EventRow.id > depuis).order_by(EventRow.id)).all()
        return statut, lignes

    async def generer():
        dernier = max(after, last_event_id or 0)
        silence = 0
        while not await request.is_disconnected():
            statut, lignes = await asyncio.to_thread(nouveaux, dernier)
            for e in lignes:
                dernier = e.id
                charge = {"id": e.id, "type": e.type, "data": e.data, "ts": e.ts}
                yield f"id: {e.id}\ndata: {json.dumps(charge, ensure_ascii=False)}\n\n"
                if e.type == "end":
                    return
            if statut in ("done", "error", "cancelled") and not lignes:
                fin = {"id": dernier + 1, "type": "end", "data": {"status": statut}, "ts": maintenant()}
                yield f"data: {json.dumps(fin)}\n\n"
                return
            silence = 0 if lignes else silence + 1
            if silence >= 50:  # commentaire SSE pour garder la connexion ouverte
                silence = 0
                yield ": ping\n\n"
            await asyncio.sleep(0.2)

    return StreamingResponse(generer(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/runs/{run_id}/decision")
def decision(run_id: str, corps: Decision, request: Request):
    charger_run(request, run_id)
    try:
        moteur(request).decider(run_id, corps.approve)
    except Conflit as e:
        raise HTTPException(409, str(e))
    return {"run_id": run_id, "approve": corps.approve}
