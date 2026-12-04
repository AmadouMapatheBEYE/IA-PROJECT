"""Validation sémantique d'un workflow : liste d'erreurs par bloc (vide = valide)."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from app.compiler.schema import TYPES_OUTILS, Workflow
from app.settings import base_dir, workspace_dir

NOMS = {"input": "Entrée", "agent": "Agent", "excel_tool": "Excel", "fs_tool": "Fichiers", "output": "Sortie"}


def resoudre_racine(root: str) -> Path:
    """Dossier racine d'un bloc outil : il doit se trouver dans workspace/."""
    chemin = (base_dir() / root).resolve()
    if not chemin.is_relative_to(workspace_dir().resolve()):
        raise PermissionError(f"Le dossier « {root} » doit se trouver dans workspace/")
    return chemin


def valider(wf: Workflow) -> list[dict]:
    erreurs: list[dict] = []

    def erreur(noeud: str | None, message: str) -> None:
        erreurs.append({"node": noeud, "message": message})

    for identifiant, nombre in Counter(n.id for n in wf.nodes).items():
        if nombre > 1:
            erreur(identifiant, f"Identifiant de bloc en double : {identifiant}")

    for type_bloc in ("input", "agent", "output"):
        nombre = len(wf.noeuds_de_type(type_bloc))
        if nombre != 1:
            erreur(None, f"Il faut exactement un bloc {NOMS[type_bloc]} (trouvé : {nombre})")
    for type_bloc in TYPES_OUTILS:
        if len(wf.noeuds_de_type(type_bloc)) > 1:
            erreur(None, f"Un seul bloc {NOMS[type_bloc]} est autorisé (les noms de fonctions seraient en double)")

    for n in wf.nodes:
        try:
            config = n.config()
        except ValidationError as e:
            for detail in e.errors():
                champ = ".".join(str(p) for p in detail["loc"]) or "data"
                if n.type == "agent" and champ == "model":
                    erreur(n.id, "Agent sans modèle")
                else:
                    erreur(n.id, f"Bloc {NOMS[n.type]}, champ « {champ} » : {detail['msg']}")
            continue
        if n.type in TYPES_OUTILS:
            try:
                if not resoudre_racine(config.root).is_dir():
                    erreur(n.id, f"Dossier inexistant : {config.root}")
            except PermissionError as e:
                erreur(n.id, str(e))

    par_id = {n.id: n for n in wf.nodes}
    liens = set()
    for e in wf.edges:
        source, cible = par_id.get(e.source), par_id.get(e.target)
        if source is None or cible is None:
            erreur(None, f"Connexion vers un bloc inconnu : {e.source} -> {e.target}")
            continue
        vers_outils = e.targetHandle == "tools"
        if source.type in TYPES_OUTILS and cible.type == "agent" and vers_outils:
            liens.add(source.id)
        elif source.type == "input" and cible.type == "agent" and not vers_outils:
            liens.add("entree")
        elif source.type == "agent" and cible.type == "output":
            liens.add("sortie")
        else:
            erreur(source.id, f"Connexion non autorisée : {NOMS[source.type]} -> {NOMS[cible.type]}")

    if "entree" not in liens:
        erreur(None, "L'Entrée doit être reliée à l'Agent")
    if "sortie" not in liens:
        erreur(None, "L'Agent doit être relié à la Sortie")
    for n in wf.noeuds_de_type(*TYPES_OUTILS):
        if n.id not in liens:
            erreur(n.id, f"Outil non relié à la poignée « outils » de l'Agent : {NOMS[n.type]}")

    return erreurs
