import pytest

from app.compiler.schema import Workflow
from app.compiler.validator import valider


def messages(document):
    return " | ".join(e["message"] for e in valider(Workflow.model_validate(document)))


def noeud(scenario, identifiant):
    return next(n for n in scenario["nodes"] if n["id"] == identifiant)


def test_scenario_valide(base, scenario):
    assert messages(scenario) == ""


def test_agent_sans_modele(base, scenario):
    del noeud(scenario, "agent")["data"]["model"]
    assert "Agent sans modèle" in messages(scenario)


def test_outil_non_relie_a_la_poignee_outils(base, scenario):
    del scenario["edges"][1]["targetHandle"]
    assert "Outil non relié" in messages(scenario)


@pytest.mark.parametrize("racine,attendu", [
    ("workspace/absent", "Dossier inexistant"), ("..", "dans workspace"), ("C:/", "dans workspace"),
])
def test_dossiers_racines(base, scenario, racine, attendu):
    noeud(scenario, "excel")["data"]["root"] = racine
    assert attendu in messages(scenario)


def test_un_seul_agent(base, scenario):
    scenario["nodes"].append({**noeud(scenario, "agent"), "id": "agent2"})
    assert "exactement un bloc Agent" in messages(scenario)


def test_cle_inconnue_signalee(base, scenario):
    noeud(scenario, "fs")["data"]["human_reveiw"] = False
    assert "human_reveiw" in messages(scenario)
