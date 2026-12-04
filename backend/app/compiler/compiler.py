"""
Compilateur : JSON du workflow -> StateGraph LangGraph.

    START -> modele -+-> validation -> outils -+-> modele
                     |       ^  '-- refus -----|---^
                     |       '--- appel suivant'
                     '-> END

Les appels d'un même message sont traités un par un, dans l'ordre : le modèle peut
enchaîner des actions dépendantes, et chaque écriture a sa propre validation.
"""
from __future__ import annotations

import os
import time
from typing import Any, Callable, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

from app.compiler.schema import AgentData, Workflow
from app.compiler.validator import resoudre_racine
from app.tools.excel_tool import ECRITURES as ECRITURES_EXCEL, fabrique_excel
from app.tools.fs_tool import ECRITURES as ECRITURES_FS, fabrique_fs

FABRIQUES = {"excel_tool": fabrique_excel, "fs_tool": fabrique_fs}
ECRITURES = ECRITURES_EXCEL | ECRITURES_FS

Emetteur = Callable[[str, dict], None]
Journal = Callable[[dict], None]


def creer_modele(config: AgentData) -> BaseChatModel:
    options = {"model": config.model, "temperature": config.temperature}
    if config.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(**options)
    if config.provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(**options)
    if config.provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(**options)
    from langchain_ollama import ChatOllama
    # La fenêtre par défaut d'Ollama (4096 tokens) tronquerait la conversation sans le dire.
    return ChatOllama(**options, base_url=os.getenv("OLLAMA_BASE_URL") or None,
                      num_ctx=int(os.getenv("OLLAMA_NUM_CTX") or 8192), keep_alive="30m")


def reparer_historique(messages: list) -> list:
    """Les API de LLM refusent un appel d'outil resté sans réponse (exécution annulée
    ou interrompue par une erreur) : on complète l'historique avant l'envoi."""
    repondus = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    resultat = []
    for m in messages:
        resultat.append(m)
        if isinstance(m, AIMessage):
            resultat += [
                ToolMessage(content="Action annulée, non exécutée.", tool_call_id=a["id"], name=a["name"])
                for a in m.tool_calls
                if a["id"] not in repondus
            ]
    return resultat


def appels_en_attente(messages: list) -> list[dict]:
    """Appels du dernier message du modèle qui n'ont pas encore de réponse, dans l'ordre."""
    repondus = set()
    for m in reversed(messages):
        if isinstance(m, ToolMessage):
            repondus.add(m.tool_call_id)
        elif isinstance(m, AIMessage):
            return [a for a in m.tool_calls if a["id"] not in repondus]
    return []


def echec(message: ToolMessage) -> bool:
    return message.status == "error" or str(message.content).startswith("Erreur")


def compiler(wf: Workflow, checkpointer: Any = None, emettre: Emetteur | None = None,
             journaliser: Journal | None = None):
    """Construit le graphe exécutable d'un workflow déjà validé."""
    emettre = emettre or (lambda type_evt, donnees: None)
    agent = wf.noeud_unique("agent")
    config: AgentData = agent.config()

    outils, bloc_de, a_valider = [], {}, set()
    for noeud in wf.relies_a(agent.id, poignee="tools"):
        reglages = noeud.config()
        for outil in FABRIQUES[noeud.type](reglages, resoudre_racine(reglages.root)):
            outils.append(outil)
            bloc_de[outil.name] = noeud.id
            if reglages.human_review and outil.name in ECRITURES:
                a_valider.add(outil.name)

    modele = creer_modele(config)
    if outils:
        modele = modele.bind_tools(outils)

    def appeler_modele(etat: MessagesState) -> dict:
        emettre("node_start", {"node": agent.id})
        messages = etat["messages"]
        tours = 0
        for m in reversed(messages):
            if isinstance(m, HumanMessage):
                break
            tours += isinstance(m, AIMessage)
        if tours >= config.max_iterations:
            return {"messages": [AIMessage(
                content=f"Arrêt : nombre maximal d'itérations atteint ({config.max_iterations}).")]}
        reponse = modele.invoke([SystemMessage(config.system_prompt), *reparer_historique(messages)])
        return {"messages": [reponse]}

    def aiguiller(etat: MessagesState) -> Literal["validation", "__end__"]:
        return "validation" if getattr(etat["messages"][-1], "tool_calls", None) else END

    def valider_ecriture(etat: MessagesState) -> Command[Literal["outils", "modele"]]:
        restants = appels_en_attente(etat["messages"])
        appel = restants[0]
        if appel["name"] not in a_valider:
            return Command(goto="outils")
        action = {"name": appel["name"], "args": appel["args"], "node": bloc_de.get(appel["name"])}
        decision = interrupt({"actions": [action]})  # pause jusqu'à la décision humaine
        if decision.get("approve") is True:
            return Command(goto="outils")
        # Les appels suivants peuvent dépendre de celui-ci : ils sont abandonnés aussi.
        refus = [ToolMessage(
            content="Action refusée par l'utilisateur : rien n'a été exécuté. Ne la retente pas sans son accord."
            if a is appel else "Non exécutée car une action précédente a été refusée.",
            tool_call_id=a["id"], name=a["name"], status="error") for a in restants]
        for m in refus:
            emettre("tool_result", {"id": m.tool_call_id, "name": m.name, "result": m.content,
                                    "node": bloc_de.get(m.name)})
        return Command(goto="modele", update={"messages": refus})

    def executer_outil(requete, executer):
        appel = requete.tool_call
        noeud = bloc_de.get(appel["name"])
        emettre("node_start", {"node": noeud})
        emettre("tool_call", {"id": appel["id"], "name": appel["name"], "args": appel["args"], "node": noeud})
        debut = time.perf_counter()
        reponse = executer(requete)
        duree = round((time.perf_counter() - debut) * 1000, 1)
        resultat = str(getattr(reponse, "content", reponse))
        emettre("tool_result", {"id": appel["id"], "name": appel["name"], "result": resultat,
                                "node": noeud, "duration_ms": duree})
        if journaliser:
            journaliser({"function": appel["name"], "args": appel["args"],
                         "duration_ms": duree, "result": resultat})
        return reponse

    noeud_outils = ToolNode(outils, handle_tool_errors=True, wrap_tool_call=executer_outil)

    def executer_suivant(etat: MessagesState, config: RunnableConfig) -> dict:
        appel = appels_en_attente(etat["messages"])[0]
        reponses = noeud_outils.invoke({"messages": [AIMessage(content="", tool_calls=[appel])]}, config)["messages"]
        if echec(reponses[-1]):
            # Les appels suivants supposaient la réussite de celui-ci (ne pas archiver
            # un classeur dont le classement vient d'échouer) : retour au modèle.
            reponses += [ToolMessage(content="Non exécutée car l'action précédente a échoué.",
                                     tool_call_id=a["id"], name=a["name"], status="error")
                         for a in appels_en_attente(etat["messages"]) if a["id"] != appel["id"]]
        return {"messages": reponses}

    def apres_outil(etat: MessagesState) -> Literal["validation", "modele"]:
        return "validation" if appels_en_attente(etat["messages"]) else "modele"

    graphe = StateGraph(MessagesState)
    graphe.add_node("modele", appeler_modele)
    graphe.add_node("validation", valider_ecriture)
    graphe.add_node("outils", executer_suivant)
    graphe.add_edge(START, "modele")
    graphe.add_conditional_edges("modele", aiguiller)
    graphe.add_conditional_edges("outils", apres_outil)
    return graphe.compile(checkpointer=checkpointer)


def config_execution(wf: Workflow, run_id: str) -> RunnableConfig:
    """Avec mémoire, la conversation est partagée par workflow ; sinon propre à l'exécution."""
    config: AgentData = wf.noeud_unique("agent").config()
    fil = f"workflow:{wf.id}" if config.memory else f"run:{run_id}"
    return {"configurable": {"thread_id": fil}, "recursion_limit": config.max_iterations * 20 + 10}
