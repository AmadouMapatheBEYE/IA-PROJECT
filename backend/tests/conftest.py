"""Chaque test travaille dans un dossier isolé, avec un modèle simulé et sans réseau."""
import json
import shutil
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

import app.compiler.compiler as module_compilateur
from app.settings import preparer_workspace, scenario_path

DEPOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def base(tmp_path, monkeypatch):
    shutil.copy(DEPOT / "notes_M2GL.xlsx", tmp_path)
    monkeypatch.setenv("AGENTFLOW_BASE", str(tmp_path))
    preparer_workspace()
    return tmp_path


@pytest.fixture
def scenario():
    return json.loads(scenario_path().read_text(encoding="utf-8"))


class ModeleSimule:
    """Rejoue des réponses écrites à l'avance et mémorise ce qu'on lui envoie."""

    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.recus = []
        self.outils = []

    def bind_tools(self, outils):
        self.outils = [o.name for o in outils]
        return self

    def invoke(self, messages):
        self.recus.append(messages)
        return self.reponses.pop(0) if self.reponses else AIMessage("Terminé.")


@pytest.fixture
def simuler(monkeypatch):
    def installer(*reponses):
        modele = ModeleSimule(reponses)
        monkeypatch.setattr(module_compilateur, "creer_modele", lambda config: modele)
        return modele
    return installer
