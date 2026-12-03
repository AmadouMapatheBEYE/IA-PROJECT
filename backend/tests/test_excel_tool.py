"""Tests unitaires — ExcelTool."""
import json
import pytest
from pathlib import Path

from app.tools.excel_tool import fabrique_excel
from app.tools.security import ExcelConfig


@pytest.fixture
def config(tmp_path):
    return ExcelConfig(racine=tmp_path, human_in_the_loop=False)


@pytest.fixture
def outils(config):
    return fabrique_excel(config)


@pytest.fixture
def classeur_simple(config):
    """Crée un classeur minimal pour les tests."""
    import openpyxl
    path = config.racine / "test.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Feuille1"
    ws.append(["Matricule", "CC", "Examen"])
    ws.append(["ISI-001", 13, 14.5])
    ws.append(["ISI-002", 10, 12])
    wb.save(path)
    return "test.xlsx"


def test_lister_feuilles(outils, classeur_simple):
    result = outils["excel_lister_feuilles"].invoke({"fichier": classeur_simple})
    data = json.loads(result)
    assert len(data) == 1
    assert data[0]["feuille"] == "Feuille1"
    assert data[0]["lignes"] == 3


def test_lire_plage(outils, classeur_simple):
    result = outils["excel_lire_plage"].invoke({
        "fichier": classeur_simple,
        "feuille": "Feuille1",
        "plage": "A1:C3",
    })
    data = json.loads(result)
    assert data[0] == ["Matricule", "CC", "Examen"]
    assert data[1][0] == "ISI-001"
    assert data[1][1] == 13


def test_lire_feuille_inexistante(outils, classeur_simple):
    result = outils["excel_lire_plage"].invoke({
        "fichier": classeur_simple,
        "feuille": "Inexistante",
        "plage": "A1:C3",
    })
    assert "ERREUR" in result


def test_ecrire_cellules(outils, classeur_simple):
    result = outils["excel_ecrire_cellules"].invoke({
        "fichier": classeur_simple,
        "feuille": "Feuille1",
        "cellules": {"D1": "Moyenne", "D2": 13.9, "D3": 11.2},
    })
    data = json.loads(result)
    assert "D1" in data["ecrites"]


def test_ajouter_feuille(outils, classeur_simple):
    result = outils["excel_ajouter_feuille"].invoke({
        "fichier": classeur_simple,
        "nom": "Résultats",
        "en_tetes": ["Matricule", "Moyenne", "Mention"],
    })
    data = json.loads(result)
    assert data["feuille_creee"] == "Résultats"

    # Vérifier qu'elle est listée
    res2 = json.loads(outils["excel_lister_feuilles"].invoke({"fichier": classeur_simple}))
    noms = [f["feuille"] for f in res2]
    assert "Résultats" in noms


def test_creer_classeur(outils, tmp_path):
    result = outils["excel_creer_classeur"].invoke({
        "fichier": "nouveau.xlsx",
        "feuilles": [
            {"nom": "Notes", "en_tetes": ["Matricule", "Moyenne"], "lignes": [["ISI-001", 14.1]]},
        ],
    })
    data = json.loads(result)
    assert "nouveau.xlsx" in data["fichier_cree"]
    assert (tmp_path / "nouveau.xlsx").exists()


def test_traversee_refusee(outils):
    result = outils["excel_lister_feuilles"].invoke({"fichier": "../secret.xlsx"})
    assert "ERREUR_SECURITE" in result
