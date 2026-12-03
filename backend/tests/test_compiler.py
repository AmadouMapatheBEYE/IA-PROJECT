"""
Tests d'intégration — compilateur + agent avec LLM simulé.
Le LLM est remplacé par un mock qui ne fait pas d'appel réseau.
"""
import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from langchain_core.messages import AIMessage, ToolMessage

from app.compiler.schema import Workflow, Bloc, Arete, TypeBloc
from app.compiler.compiler import compiler


def workflow_notes(work_dir: Path) -> Workflow:
    return Workflow(
        id="wf-notes",
        nom="Calcul notes M2GL",
        blocs=[
            Bloc(id="e1", type=TypeBloc.entree, label="Entrée",
                 config={"message_accueil": "Bonjour"}),
            Bloc(id="a1", type=TypeBloc.agent, label="Agent Notes",
                 config={
                     "fournisseur": "openai",
                     "modele": "gpt-4o-mini",
                     "temperature": 0.0,
                     "systeme": "Tu calcules des moyennes.",
                     "max_iterations": 5,
                 }),
            Bloc(id="o1", type=TypeBloc.outil, label="Excel",
                 config={
                     "type_outil": "excel_tool",
                     "racine": str(work_dir),
                     "human_in_the_loop": False,
                 }),
            Bloc(id="s1", type=TypeBloc.sortie, label="Sortie"),
        ],
        aretes=[
            Arete(id="1", source="e1", target="a1"),
            Arete(id="2", source="a1", target="o1"),
            Arete(id="3", source="a1", target="s1"),
        ],
    )


@pytest.fixture
def work_dir(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Notes"
    ws.append(["Matricule", "CC", "Examen"])
    ws.append(["ISI-001", 13, 14])
    wb.save(tmp_path / "notes.xlsx")
    return tmp_path


def test_compiler_cree_graphe(work_dir):
    """Le compilateur doit créer un graphe sans lever d'exception."""
    wf = workflow_notes(work_dir)

    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_llm
    # Le LLM répond directement sans appel d'outil
    mock_llm.invoke.return_value = AIMessage(content="La moyenne est 13.6.")

    with patch("app.compiler.compiler._construire_llm", return_value=mock_llm):
        graphe, config = compiler(wf)
        assert graphe is not None
        assert "configurable" in config


@pytest.mark.asyncio
async def test_execution_sans_outil(work_dir):
    """Exécution end-to-end avec LLM mocké qui ne fait pas d'appel d'outil."""
    from app.agent.runner import Runner

    wf = workflow_notes(work_dir)
    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_llm
    mock_llm.invoke.return_value = AIMessage(content="Réponse de test.")

    with patch("app.compiler.compiler._construire_llm", return_value=mock_llm):
        runner = Runner(wf)
        evenements = []
        async for evt in runner.executer("Calcule les moyennes"):
            evenements.append(evt)

    types = [e["type"] for e in evenements]
    assert "fin" in types
    assert "erreur" not in types
