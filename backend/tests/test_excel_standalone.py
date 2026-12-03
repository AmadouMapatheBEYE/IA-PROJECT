"""
Tests autonomes — ExcelTool sans pydantic/langchain.
Teste la logique openpyxl directement.
"""
import json
import openpyxl
from pathlib import Path


def chemin_sur(racine: Path, relatif: str) -> Path:
    if Path(relatif).is_absolute():
        raise PermissionError(f"Chemin absolu refusé : {relatif!r}")
    resolu = (racine / relatif).resolve()
    try:
        resolu.relative_to(racine.resolve())
    except ValueError:
        raise PermissionError(f"Traversée refusée : {relatif!r}")
    return resolu


def creer_classeur_test(racine: Path, nom: str = "test.xlsx"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Notes"
    ws.append(["Matricule", "CC", "Examen"])
    ws.append(["ISI-001", 13.0, 14.5])
    ws.append(["ISI-002", 10.0, 12.0])
    ws.append(["ISI-003", "ABS", 11.0])
    wb.save(racine / nom)
    return nom


def lister_feuilles(racine: Path, fichier: str):
    path = chemin_sur(racine, fichier)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    result = [{"feuille": n, "lignes": wb[n].max_row, "colonnes": wb[n].max_column}
              for n in wb.sheetnames]
    wb.close()
    return result


def lire_plage(racine: Path, fichier: str, feuille: str, plage: str):
    path = chemin_sur(racine, fichier)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[feuille]
    rows = [[cell.value for cell in row] for row in ws[plage]]
    wb.close()
    return rows


def calculer_note_module(cc, examen):
    """40% CC + 60% Examen, ABS = 0."""
    cc_val = 0.0 if cc == "ABS" else float(cc)
    examen_val = 0.0 if examen == "ABS" else float(examen)
    return round(0.4 * cc_val + 0.6 * examen_val, 2)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_lister_feuilles(tmp_path):
    nom = creer_classeur_test(tmp_path)
    feuilles = lister_feuilles(tmp_path, nom)
    assert len(feuilles) == 1
    assert feuilles[0]["feuille"] == "Notes"
    assert feuilles[0]["lignes"] == 4  # 1 en-tête + 3 données


def test_lire_plage_entete(tmp_path):
    nom = creer_classeur_test(tmp_path)
    rows = lire_plage(tmp_path, nom, "Notes", "A1:C1")
    assert rows[0] == ["Matricule", "CC", "Examen"]


def test_lire_donnees(tmp_path):
    nom = creer_classeur_test(tmp_path)
    rows = lire_plage(tmp_path, nom, "Notes", "A2:C4")
    assert rows[0] == ["ISI-001", 13.0, 14.5]
    assert rows[2][1] == "ABS"


def test_ecrire_cellules(tmp_path):
    nom = creer_classeur_test(tmp_path)
    path = tmp_path / nom
    wb = openpyxl.load_workbook(path)
    ws = wb["Notes"]
    ws["D1"] = "Moyenne"
    ws["D2"] = calculer_note_module(13.0, 14.5)
    ws["D3"] = calculer_note_module(10.0, 12.0)
    ws["D4"] = calculer_note_module("ABS", 11.0)
    wb.save(path)

    # Relire et vérifier
    wb2 = openpyxl.load_workbook(path, data_only=True)
    ws2 = wb2["Notes"]
    assert ws2["D2"].value == pytest_approx(13.9)
    assert ws2["D3"].value == pytest_approx(11.2)
    assert ws2["D4"].value == pytest_approx(6.6)
    wb2.close()


def pytest_approx(val, rel=1e-3):
    """Mini comparateur flottant sans pytest.approx."""
    class Approx:
        def __eq__(self, other):
            return abs(other - val) <= abs(val) * rel
    return Approx()


def test_calcul_note_abs_cc(tmp_path):
    assert calculer_note_module("ABS", 14.0) == pytest_approx(8.4)


def test_calcul_note_abs_examen(tmp_path):
    assert calculer_note_module(13.0, "ABS") == pytest_approx(5.2)


def test_calcul_note_normale(tmp_path):
    assert calculer_note_module(13.0, 14.5) == pytest_approx(13.9)


def test_traversee_refusee(tmp_path):
    try:
        chemin_sur(tmp_path, "../autre.xlsx")
        assert False, "Devrait lever PermissionError"
    except PermissionError:
        pass


def test_creer_classeur_resultat(tmp_path):
    nom = creer_classeur_test(tmp_path)
    rows_data = lire_plage(tmp_path, nom, "Notes", "A1:C4")

    # Calculer les moyennes
    resultats = []
    for row in rows_data[1:]:
        mat, cc, ex = row
        note = calculer_note_module(cc, ex)
        resultats.append([mat, note])

    # Créer classeur résultats
    path_res = tmp_path / "resultats.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Résultats"
    ws.append(["Matricule", "Moyenne"])
    for r in resultats:
        ws.append(r)
    wb.save(path_res)

    # Vérifier
    wb2 = openpyxl.load_workbook(path_res, data_only=True)
    ws2 = wb2["Résultats"]
    assert ws2.max_row == 4  # entête + 3 étudiants
    wb2.close()
