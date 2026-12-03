"""
Runner : gère le cycle de vie d'une exécution (run).
- Crée le graphe compilé
- Exécute en streaming
- Gère les interruptions human-in-the-loop
- Persiste les événements en base
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import AsyncIterator

from langchain_core.messages import HumanMessage

from app.compiler.compiler import compiler
from app.compiler.schema import Workflow

logger = logging.getLogger(__name__)


class Evenement:
    def __init__(self, type: str, donnees: dict):
        self.id = str(uuid.uuid4())
        self.type = type          # "message" | "tool_call" | "tool_result" | "interrupt" | "fin" | "erreur"
        self.donnees = donnees
        self.ts = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.type, "donnees": self.donnees, "ts": self.ts}


class Runner:
    """
    Encapsule un graphe compilé + son état d'exécution.
    Une instance par run_id.
    """

    def __init__(self, workflow: Workflow, checkpointer=None):
        self.workflow = workflow
        self.graphe, self.config = compiler(workflow, checkpointer)
        self.run_id = str(uuid.uuid4())
        self.evenements: list[Evenement] = []
        self._en_attente = False

    # ------------------------------------------------------------------
    # Exécution streaming
    # ------------------------------------------------------------------

    async def executer(self, message: str) -> AsyncIterator[dict]:
        """Lance une exécution et produit des événements au fil de l'eau."""
        input_state = {"messages": [HumanMessage(content=message)]}

        try:
            async for chunk in self.graphe.astream(
                input_state,
                config=self.config,
                stream_mode="updates",
            ):
                for nœud, valeur in chunk.items():
                    evt = self._chunk_vers_evenement(nœud, valeur)
                    if evt:
                        self.evenements.append(evt)
                        yield evt.to_dict()

            # Vérifier si interrompu
            etat = self.graphe.get_state(self.config)
            if etat.next and "attendre_validation" in etat.next:
                self._en_attente = True
                dernier_msg = etat.values["messages"][-1]
                tool_calls = getattr(dernier_msg, "tool_calls", [])
                evt = Evenement("interrupt", {
                    "message": "Validation humaine requise avant écriture",
                    "tool_calls": [
                        {"nom": tc["name"], "args": tc["args"]}
                        for tc in tool_calls
                    ],
                })
                self.evenements.append(evt)
                yield evt.to_dict()
            else:
                evt = Evenement("fin", {"message": "Exécution terminée"})
                self.evenements.append(evt)
                yield evt.to_dict()

        except Exception as e:
            logger.exception("Erreur durant l'exécution du workflow")
            evt = Evenement("erreur", {"message": str(e)})
            self.evenements.append(evt)
            yield evt.to_dict()

    async def reprendre(self, approuver: bool) -> AsyncIterator[dict]:
        """Reprend après une interruption human-in-the-loop."""
        if not self._en_attente:
            yield Evenement("erreur", {"message": "Aucune interruption en cours"}).to_dict()
            return

        self._en_attente = False

        if not approuver:
            evt = Evenement("fin", {"message": "Action refusée par l'utilisateur"})
            self.evenements.append(evt)
            yield evt.to_dict()
            return

        # Reprendre en envoyant None (aucun nouvel input)
        try:
            async for chunk in self.graphe.astream(
                None,
                config=self.config,
                stream_mode="updates",
            ):
                for nœud, valeur in chunk.items():
                    evt = self._chunk_vers_evenement(nœud, valeur)
                    if evt:
                        self.evenements.append(evt)
                        yield evt.to_dict()

            etat = self.graphe.get_state(self.config)
            if etat.next and "attendre_validation" in etat.next:
                self._en_attente = True
                dernier_msg = etat.values["messages"][-1]
                tool_calls = getattr(dernier_msg, "tool_calls", [])
                evt = Evenement("interrupt", {
                    "message": "Nouvelle validation requise",
                    "tool_calls": [
                        {"nom": tc["name"], "args": tc["args"]}
                        for tc in tool_calls
                    ],
                })
                self.evenements.append(evt)
                yield evt.to_dict()
            else:
                evt = Evenement("fin", {"message": "Exécution terminée"})
                self.evenements.append(evt)
                yield evt.to_dict()

        except Exception as e:
            logger.exception("Erreur à la reprise")
            evt = Evenement("erreur", {"message": str(e)})
            self.evenements.append(evt)
            yield evt.to_dict()

    # ------------------------------------------------------------------
    # Conversion chunk → Evenement
    # ------------------------------------------------------------------

    def _chunk_vers_evenement(self, nœud: str, valeur: dict) -> Evenement | None:
        messages = valeur.get("messages", [])
        if not messages:
            return None

        dernier = messages[-1]
        type_msg = getattr(dernier, "type", "")

        if nœud == "agent":
            if hasattr(dernier, "tool_calls") and dernier.tool_calls:
                return Evenement("tool_call", {
                    "nœud": nœud,
                    "tool_calls": [
                        {"nom": tc["name"], "args": tc["args"]}
                        for tc in dernier.tool_calls
                    ],
                })
            else:
                return Evenement("message", {
                    "nœud": nœud,
                    "contenu": getattr(dernier, "content", ""),
                })

        elif nœud == "tools":
            return Evenement("tool_result", {
                "nœud": nœud,
                "resultats": [
                    {
                        "outil": getattr(m, "name", ""),
                        "contenu": getattr(m, "content", ""),
                    }
                    for m in messages
                ],
            })

        return None
