"""
Compilateur JSON Workflow → LangGraph exécutable.

Prend un objet Workflow validé et construit :
  - les outils LangChain depuis les blocs Outil
  - le LLM depuis le bloc Agent
  - un StateGraph LangGraph avec :
      • nœud « agent » (raisonnement ReAct)
      • nœud « tools » (exécution des outils)
      • interruption human-in-the-loop avant toute écriture
      • checkpointer MemorySaver pour la mémoire / reprise
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Annotated

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.language_models import BaseChatModel
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from app.compiler.schema import Workflow, TypeBloc, ConfigAgent, ConfigOutil
from app.tools import FABRIQUES, ExcelConfig, FsConfig

logger = logging.getLogger(__name__)

DOSSIER_TRAVAIL = Path(os.getenv("WORK_DIR", "./work")).resolve()


# ---------------------------------------------------------------------------
# État du graphe
# ---------------------------------------------------------------------------

class EtatAgent(BaseModel):
    messages: Annotated[list[BaseMessage], add_messages] = []

    class Config:
        arbitrary_types_allowed = True


# ---------------------------------------------------------------------------
# Construction du LLM
# ---------------------------------------------------------------------------

def _construire_llm(config: ConfigAgent) -> BaseChatModel:
    fournisseur = config.fournisseur.lower()

    if fournisseur == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=config.modele,
            temperature=config.temperature,
        )
    elif fournisseur == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=config.modele,
            temperature=config.temperature,
        )
    elif fournisseur == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=config.modele,
            temperature=config.temperature,
        )
    else:
        raise ValueError(f"Fournisseur LLM inconnu : {fournisseur!r}")


# ---------------------------------------------------------------------------
# Construction des outils depuis les blocs
# ---------------------------------------------------------------------------

def _construire_outils(wf: Workflow, blocs_outil: list) -> list:
    outils = []
    for bloc in blocs_outil:
        cfg_raw = bloc.config
        type_outil = cfg_raw.get("type_outil")
        fabrique = FABRIQUES.get(type_outil)
        if fabrique is None:
            raise ValueError(f"Type d'outil inconnu : {type_outil!r}")

        racine_str = cfg_raw.get("racine", ".")
        racine = Path(racine_str) if Path(racine_str).is_absolute() else DOSSIER_TRAVAIL / racine_str
        racine = racine.resolve()
        racine.mkdir(parents=True, exist_ok=True)

        if type_outil == "excel_tool":
            config = ExcelConfig(
                racine=racine,
                human_in_the_loop=cfg_raw.get("human_in_the_loop", True),
            )
        else:
            config = FsConfig(
                racine=racine,
                human_in_the_loop=cfg_raw.get("human_in_the_loop", True),
                suppression_activee=cfg_raw.get("suppression_activee", False),
            )

        outils_bloc = fabrique(config)
        outils.extend(outils_bloc.values())

    return outils


# ---------------------------------------------------------------------------
# Outils d'écriture (nécessitent human-in-the-loop)
# ---------------------------------------------------------------------------

FONCTIONS_ECRITURE = {
    "excel_ecrire_cellules",
    "excel_ajouter_feuille",
    "excel_creer_classeur",
    "fs_ecrire_texte",
    "fs_creer_dossier",
    "fs_deplacer",
    "fs_supprimer",
}


def _necessite_validation(message: AIMessage) -> bool:
    """Renvoie True si le message contient un appel à un outil d'écriture."""
    if not hasattr(message, "tool_calls"):
        return False
    for tc in message.tool_calls:
        if tc.get("name") in FONCTIONS_ECRITURE:
            return True
    return False


# ---------------------------------------------------------------------------
# Compilation principale
# ---------------------------------------------------------------------------

def compiler(wf: Workflow, checkpointer: Any = None):
    """
    Compile le Workflow en un graphe LangGraph compilé.
    Renvoie (graphe_compile, config_invocation).
    """
    # Trouver les blocs par type
    blocs_agent = [b for b in wf.blocs if b.type == TypeBloc.agent]
    blocs_outil = [b for b in wf.blocs if b.type == TypeBloc.outil]

    if not blocs_agent:
        raise ValueError("Le workflow ne contient aucun bloc Agent")

    # On prend le premier bloc Agent (architecture simple)
    bloc_agent = blocs_agent[0]
    cfg_agent = ConfigAgent(**bloc_agent.config)

    llm = _construire_llm(cfg_agent)
    outils = _construire_outils(wf, blocs_outil)

    llm_avec_outils = llm.bind_tools(outils)
    nœud_outils = ToolNode(outils)

    # -----------------------------------------------------------------------
    # Nœuds du graphe
    # -----------------------------------------------------------------------

    def nœud_agent(etat: EtatAgent) -> dict:
        messages = etat.messages
        # Injecter le prompt système si absent
        if messages and not any(
            getattr(m, "type", None) == "system" for m in messages
        ):
            from langchain_core.messages import SystemMessage
            messages = [SystemMessage(content=cfg_agent.systeme)] + list(messages)
        reponse = llm_avec_outils.invoke(messages)
        return {"messages": [reponse]}

    def router(etat: EtatAgent) -> str:
        dernier = etat.messages[-1]
        if hasattr(dernier, "tool_calls") and dernier.tool_calls:
            if _necessite_validation(dernier):
                return "attendre_validation"
            return "tools"
        return END

    # -----------------------------------------------------------------------
    # Construction du graphe
    # -----------------------------------------------------------------------

    builder = StateGraph(EtatAgent)
    builder.add_node("agent", nœud_agent)
    builder.add_node("tools", nœud_outils)
    builder.add_node("attendre_validation", _nœud_attente)

    builder.set_entry_point("agent")
    builder.add_conditional_edges("agent", router, {
        "tools": "tools",
        "attendre_validation": "attendre_validation",
        END: END,
    })
    builder.add_edge("tools", "agent")
    # Après validation humaine → exécuter les outils
    builder.add_edge("attendre_validation", "tools")

    if checkpointer is None:
        checkpointer = MemorySaver()

    graphe = builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["attendre_validation"],
    )

    config_invocation = {
        "configurable": {"thread_id": wf.id},
        "recursion_limit": cfg_agent.max_iterations * 3,
    }

    return graphe, config_invocation


def _nœud_attente(etat: EtatAgent) -> dict:
    """Nœud factice — LangGraph s'arrête avant ce nœud grâce à interrupt_before."""
    return {}
