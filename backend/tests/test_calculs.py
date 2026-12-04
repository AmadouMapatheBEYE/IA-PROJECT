"""Les calculs sont comparés à une référence indépendante sur le classeur de démonstration."""
import openpyxl
import pytest

from app.compiler.schema import ExcelData
from app.tools.excel_tool import fabrique_excel


@pytest.fixture
def outils(base):
    config = ExcelData(root="workspace/data", allow_write=True, allow_calculations=True)
    return {o.name: o for o in fabrique_excel(config, base / "workspace" / "data")}


def reference(chemin):
    """Recalcul naïf, volontairement séparé du code testé."""
    wb = openpyxl.load_workbook(chemin)
    coefs = {"Agents IA": 3, "Génie logiciel avancé": 3, "Architecture logicielle": 2,
             "Bases de données avancées": 2, "Gestion de projet": 1}
    totaux = {}
    for nom, coef in coefs.items():
        for matricule, _, _, cc, ex, *_ in wb[nom].iter_rows(min_row=2, values_only=True):
            note = 0.4 * (0 if cc == "ABS" else cc) + 0.6 * (0 if ex == "ABS" else ex)
            totaux[matricule] = totaux.get(matricule, 0) + note * coef
    return {m: t / sum(coefs.values()) for m, t in totaux.items()}


def test_colonne_moyenne(outils, base):
    chemin = base / "workspace" / "data" / "notes_M2GL.xlsx"
    for _ in range(2):  # rejouer ne doit pas ajouter une seconde colonne
        assert "Colonne Moyenne" in outils["excel_ajouter_moyennes"].invoke({"fichier": chemin.name})
    feuille = openpyxl.load_workbook(chemin)["Architecture logicielle"]
    assert [c.value for c in feuille[1]].count("Moyenne") == 1 and feuille.max_column == 6
    assert feuille["F8"].value == 6.4  # CC 16, examen ABS


def test_classement(outils, base):
    data = base / "workspace" / "data"
    attendu = reference(data / "notes_M2GL.xlsx")
    reponse = outils["excel_creer_classement"].invoke({"source": "notes_M2GL.xlsx"})
    assert "Fichier créé" in reponse
    lignes = list(openpyxl.load_workbook(data / "resultats.xlsx").active.iter_rows(min_row=2, values_only=True))
    assert len(lignes) == 25 and [l[0] for l in lignes] == list(range(1, 26))
    assert [l[4] for l in lignes] == sorted((l[4] for l in lignes), reverse=True)
    for _, matricule, _, _, moyenne in lignes:
        assert moyenne == pytest.approx(attendu[matricule], abs=0.006)
    assert "existe déjà" in outils["excel_creer_classement"].invoke({"source": "notes_M2GL.xlsx"})


def test_note_invalide_signalee(outils, base):
    chemin = base / "workspace" / "data" / "notes_M2GL.xlsx"
    wb = openpyxl.load_workbook(chemin)
    wb["Agents IA"]["D2"] = "treize"
    wb.save(chemin)
    assert "Note invalide" in outils["excel_ajouter_moyennes"].invoke({"fichier": chemin.name})


def test_calculs_desactives_par_defaut(base):
    noms = [o.name for o in fabrique_excel(ExcelData(root="x", allow_write=True), base)]
    assert "excel_creer_classement" not in noms
