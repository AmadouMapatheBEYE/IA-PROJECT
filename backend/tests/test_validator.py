"""Tests unitaires — Validateur de workflow."""
import pytest
from app.compiler.schema import Workflow, Bloc, Arete, TypeBloc
from app.compiler.validator import valider


def workflow_valide():
    return Workflow(
        id="wf-test",
        nom="Test",
        blocs=[
            Bloc(id="e1", type=TypeBloc.entree, label="Entrée"),
            Bloc(id="a1", type=TypeBloc.agent, label="Agent",
                 config={"modele": "gpt-4o-mini", "fournisseur": "openai"}),
            Bloc(id="o1", type=TypeBloc.outil, label="Excel",
                 config={"type_outil": "excel_tool", "racine": "./work"}),
            Bloc(id="s1", type=TypeBloc.sortie, label="Sortie"),
        ],
        aretes=[
            Arete(id="a-e1-a1", source="e1", target="a1"),
            Arete(id="a-a1-o1", source="a1", target="o1"),
            Arete(id="a-a1-s1", source="a1", target="s1"),
        ],
    )


def test_workflow_valide():
    erreurs = valider(workflow_valide())
    assert erreurs == []


def test_sans_entree():
    wf = workflow_valide()
    wf.blocs = [b for b in wf.blocs if b.type != TypeBloc.entree]
    erreurs = valider(wf)
    assert any("Entrée" in e["message"] for e in erreurs)


def test_sans_sortie():
    wf = workflow_valide()
    wf.blocs = [b for b in wf.blocs if b.type != TypeBloc.sortie]
    erreurs = valider(wf)
    assert any("Sortie" in e["message"] for e in erreurs)


def test_agent_sans_modele():
    wf = workflow_valide()
    for b in wf.blocs:
        if b.type == TypeBloc.agent:
            b.config = {}
    erreurs = valider(wf)
    assert any("modèle" in e["message"] for e in erreurs)


def test_outil_sans_racine():
    wf = workflow_valide()
    for b in wf.blocs:
        if b.type == TypeBloc.outil:
            b.config = {"type_outil": "excel_tool"}
    erreurs = valider(wf)
    assert any("racine" in e["message"] for e in erreurs)


def test_arete_vers_bloc_inexistant():
    wf = workflow_valide()
    wf.aretes.append(Arete(id="bad", source="e1", target="fantome"))
    erreurs = valider(wf)
    assert any("fantome" in e["message"] for e in erreurs)


def test_cycle_detecte():
    wf = Workflow(
        id="wf-cycle",
        blocs=[
            Bloc(id="e1", type=TypeBloc.entree, label="Entrée"),
            Bloc(id="a1", type=TypeBloc.agent, label="A1",
                 config={"modele": "gpt-4o-mini"}),
            Bloc(id="a2", type=TypeBloc.agent, label="A2",
                 config={"modele": "gpt-4o-mini"}),
            Bloc(id="s1", type=TypeBloc.sortie, label="Sortie"),
        ],
        aretes=[
            Arete(id="1", source="e1", target="a1"),
            Arete(id="2", source="a1", target="a2"),
            Arete(id="3", source="a2", target="a1"),  # cycle
            Arete(id="4", source="a2", target="s1"),
        ],
    )
    erreurs = valider(wf)
    assert any("cycle" in e["message"] for e in erreurs)
