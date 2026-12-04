import json

import openpyxl
import pytest

from app.compiler.schema import ExcelData
from app.tools.excel_tool import fabrique_excel


@pytest.fixture
def outils(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "Notes"
    wb.active.append(["Matricule", "CC"])
    wb.active.append(["ISI-001", 13])
    wb.save(tmp_path / "n.xlsx")
    return {o.name: o for o in fabrique_excel(ExcelData(root="x", allow_write=True), tmp_path)}


def test_lecture(outils):
    assert json.loads(outils["excel_lister_feuilles"].invoke({"fichier": "n.xlsx"}))[0]["lignes"] == 2
    lu = outils["excel_lire_plage"].invoke({"fichier": "n.xlsx", "feuille": "Notes", "plage": "A1:B2"})
    assert json.loads(lu) == [["Matricule", "CC"], ["ISI-001", 13]]


def test_lecture_d_une_seule_cellule(outils):
    lu = outils["excel_lire_plage"].invoke({"fichier": "n.xlsx", "feuille": "Notes", "plage": "B2"})
    assert json.loads(lu) == [[13]]


def test_feuille_inconnue(outils):
    lu = outils["excel_lire_plage"].invoke({"fichier": "n.xlsx", "feuille": "Maths2", "plage": "A1:B2"})
    assert "Feuille inconnue : Maths2" in lu


def test_ecriture_et_creation(outils, tmp_path):
    outils["excel_ecrire_cellules"].invoke({"fichier": "n.xlsx", "feuille": "Notes", "cellules": {"C2": 14.5}})
    outils["excel_ajouter_feuille"].invoke({"fichier": "n.xlsx", "nom": "Bilan", "en_tetes": ["Rang"]})
    wb = openpyxl.load_workbook(tmp_path / "n.xlsx")
    assert wb["Notes"]["C2"].value == 14.5 and "Bilan" in wb.sheetnames
    demande = {"fichier": "r.xlsx", "feuilles": [{"nom": "R", "en_tetes": ["A"], "lignes": [[1]]}]}
    assert "créé" in outils["excel_creer_classeur"].invoke(demande)
    assert "existe déjà" in outils["excel_creer_classeur"].invoke(demande)


@pytest.mark.parametrize("fichier", ["../n.xlsx", "/n.xlsx", "n.txt"])
def test_chemins_refuses(outils, fichier):
    assert "Erreur de sécurité" in outils["excel_lister_feuilles"].invoke({"fichier": fichier})


def test_lecture_seule_par_defaut(tmp_path):
    noms = [o.name for o in fabrique_excel(ExcelData(root="x"), tmp_path)]
    assert noms == ["excel_lister_feuilles", "excel_lire_plage"]
