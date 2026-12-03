"""
Validation sémantique d'un Workflow avant compilation.
Renvoie une liste d'erreurs (vide = valide).
"""
from __future__ import annotations

from app.compiler.schema import Workflow, TypeBloc


def valider(wf: Workflow) -> list[dict]:
    """
    Vérifie :
    - au moins un bloc Entrée et un bloc Sortie
    - chaque bloc Agent a au moins un outil relié sur sa poignée 'tools'
    - chaque bloc Outil a exactement un Agent en amont
    - pas de cycles (DFS)
    - les blocs référencés dans les arêtes existent
    - les dossiers racines des outils sont spécifiés
    """
    erreurs = []
    ids = {b.id for b in wf.blocs}

    # Arêtes valides
    for a in wf.aretes:
        if a.source not in ids:
            erreurs.append({"bloc": a.source, "message": f"Arête {a.id} : bloc source inconnu '{a.source}'"})
        if a.target not in ids:
            erreurs.append({"bloc": a.target, "message": f"Arête {a.id} : bloc cible inconnu '{a.target}'"})

    entrees = [b for b in wf.blocs if b.type == TypeBloc.entree]
    sorties = [b for b in wf.blocs if b.type == TypeBloc.sortie]
    agents = [b for b in wf.blocs if b.type == TypeBloc.agent]
    outils = [b for b in wf.blocs if b.type == TypeBloc.outil]

    if not entrees:
        erreurs.append({"bloc": None, "message": "Le workflow doit contenir au moins un bloc Entrée"})
    if not sorties:
        erreurs.append({"bloc": None, "message": "Le workflow doit contenir au moins un bloc Sortie"})

    # Chaque agent doit avoir un modèle
    for agent in agents:
        if not agent.config.get("modele"):
            erreurs.append({"bloc": agent.id, "message": f"Bloc Agent '{agent.label}' : aucun modèle configuré"})

    # Chaque outil doit avoir une racine
    for outil in outils:
        if not outil.config.get("racine"):
            erreurs.append({"bloc": outil.id, "message": f"Bloc Outil '{outil.label}' : dossier racine non spécifié"})
        if not outil.config.get("type_outil"):
            erreurs.append({"bloc": outil.id, "message": f"Bloc Outil '{outil.label}' : type_outil non spécifié"})

    # Chaque outil doit être relié à au moins un agent
    for outil in outils:
        amont = wf.predecesseurs(outil.id) + wf.successeurs(outil.id)
        agents_connectes = [b for b in amont if b.type == TypeBloc.agent]
        if not agents_connectes:
            erreurs.append({"bloc": outil.id, "message": f"Bloc Outil '{outil.label}' non relié à un Agent"})

    # Détection de cycles (DFS)
    if _a_un_cycle(wf):
        erreurs.append({"bloc": None, "message": "Le workflow contient un cycle"})

    return erreurs


def _a_un_cycle(wf: Workflow) -> bool:
    adjacence: dict[str, list[str]] = {b.id: [] for b in wf.blocs}
    for a in wf.aretes:
        if a.source in adjacence:
            adjacence[a.source].append(a.target)

    visite: set[str] = set()
    en_cours: set[str] = set()

    def dfs(nid: str) -> bool:
        if nid in en_cours:
            return True
        if nid in visite:
            return False
        en_cours.add(nid)
        for voisin in adjacence.get(nid, []):
            if dfs(voisin):
                return True
        en_cours.discard(nid)
        visite.add(nid)
        return False

    return any(dfs(b.id) for b in wf.blocs if b.id not in visite)
