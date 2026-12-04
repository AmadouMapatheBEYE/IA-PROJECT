"""Exécution des workflows en arrière-plan : flux LangGraph -> événements persistés."""
from __future__ import annotations

import logging
import sqlite3
import threading
import uuid

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from sqlalchemy import select

from app.compiler.compiler import compiler, config_execution
from app.compiler.schema import Workflow
from app.db import BaseDeDonnees, EventRow, RunRow, ToolLogRow, maintenant

logger = logging.getLogger(__name__)


class Conflit(Exception):
    pass


class Moteur:
    def __init__(self, dossier):
        dossier.mkdir(parents=True, exist_ok=True)
        self.db = BaseDeDonnees(dossier / "agentflow.db")
        self.db.interrompre_runs_orphelins()
        self._connexion = sqlite3.connect(dossier / "checkpoints.db", check_same_thread=False)
        self.checkpointer = SqliteSaver(self._connexion)
        self._demarrage = threading.Lock()
        self._threads: dict[str, threading.Thread] = {}

    def fermer(self) -> None:
        for thread in list(self._threads.values()):
            thread.join(timeout=5)
        self._connexion.close()
        self.db.engine.dispose()

    def emettre(self, run_id: str, type_evt: str, donnees: dict) -> None:
        self.db.ajouter(EventRow(run_id=run_id, type=type_evt, data=donnees, ts=maintenant()))

    def demarrer(self, wf: Workflow, message: str) -> str:
        run_id = str(uuid.uuid4())
        with self._demarrage:
            with self.db.session() as s:
                actifs = s.scalars(select(RunRow).where(
                    RunRow.workflow_id == wf.id, RunRow.status.in_(["running", "waiting"]))).all()
            if any(r.status == "running" for r in actifs):
                raise Conflit("Une exécution de ce workflow est déjà en cours")
            for ancien in actifs:  # validation jamais donnée : on abandonne l'ancienne exécution
                if self.db.changer_statut(ancien.id, "cancelled", attendu="waiting"):
                    self.emettre(ancien.id, "end", {"status": "cancelled"})
            self.db.ajouter(RunRow(id=run_id, workflow_id=wf.id, message=message, status="running",
                                   snapshot=wf.model_dump(), created_at=maintenant()))
        self.emettre(run_id, "node_start", {"node": wf.noeud_unique("input").id})
        self._lancer(run_id, wf, {"messages": [HumanMessage(message)]})
        return run_id

    def decider(self, run_id: str, approuver: bool) -> None:
        if not self.db.changer_statut(run_id, "running", attendu="waiting"):
            raise Conflit("Aucune action en attente de validation pour cette exécution")
        with self.db.session() as s:
            run = s.get(RunRow, run_id)
        self.emettre(run_id, "decision", {"approve": approuver})
        self._lancer(run_id, Workflow.model_validate(run.snapshot), Command(resume={"approve": approuver}))

    def _lancer(self, run_id: str, wf: Workflow, entree) -> None:
        thread = threading.Thread(target=self._executer, args=(run_id, wf, entree), daemon=True)
        self._threads[run_id] = thread
        thread.start()

    def _executer(self, run_id: str, wf: Workflow, entree) -> None:
        def journaliser(appel: dict) -> None:
            self.db.ajouter(ToolLogRow(workflow_id=wf.id, run_id=run_id, ts=maintenant(), **appel))

        try:
            graphe = compiler(wf, self.checkpointer,
                              emettre=lambda t, d: self.emettre(run_id, t, d), journaliser=journaliser)
            for mise_a_jour in graphe.stream(entree, config_execution(wf, run_id), stream_mode="updates"):
                if "__interrupt__" in mise_a_jour:
                    attente = mise_a_jour["__interrupt__"][0].value
                    # Statut d'abord : l'interface peut décider dès qu'elle reçoit l'événement.
                    self.db.changer_statut(run_id, "waiting")
                    self.emettre(run_id, "interrupt", attente)
                    return
                for message in (mise_a_jour.get("modele") or {}).get("messages", []):
                    texte = str(message.text) if isinstance(message, AIMessage) else ""
                    if texte.strip():
                        self.emettre(run_id, "message", {"content": texte, "final": not message.tool_calls})
            self.emettre(run_id, "node_start", {"node": wf.noeud_unique("output").id})
            self.emettre(run_id, "end", {"status": "done"})
            self.db.changer_statut(run_id, "done")
        except Exception as e:
            logger.exception("Échec de l'exécution %s", run_id)
            self.emettre(run_id, "error", {"message": f"{type(e).__name__} : {e}"})
            self.emettre(run_id, "end", {"status": "error"})
            self.db.changer_statut(run_id, "error")
