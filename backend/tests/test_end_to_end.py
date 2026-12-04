"""De bout en bout par l'API, avec un modèle simulé : compilation, pause, décision, reprise."""
import time

import openpyxl
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

from app.main import app


def appel(nom, identifiant, **args):
    return AIMessage("", tool_calls=[{"name": nom, "args": args, "id": identifiant}])


@pytest.fixture
def client(base):
    with TestClient(app) as c:
        yield c


def attendre(client, run_id, statut):
    for _ in range(200):
        run = client.get(f"/runs/{run_id}").json()
        if run["status"] == statut:
            return run
        time.sleep(0.05)
    raise AssertionError(f"statut {run['status']} au lieu de {statut} : {run['events']}")


def lancer(client, scenario, message="Traite les notes"):
    wid = client.post("/workflows", json=scenario).json()["id"]
    reponse = client.post(f"/workflows/{wid}/runs", json={"message": message})
    assert reponse.status_code == 201, reponse.text
    return wid, reponse.json()["run_id"]


def avec_memoire(scenario):
    next(n for n in scenario["nodes"] if n["id"] == "agent")["data"]["memory"] = True
    return scenario


def decider(client, run_id, approuver):
    return client.post(f"/runs/{run_id}/decision", json={"approve": approuver})


def test_scenario_complet_avec_validations(client, base, scenario, simuler):
    modele = simuler(
        appel("excel_lire_plage", "1", fichier="notes_M2GL.xlsx", feuille="Agents IA", plage="A1:E3"),
        appel("excel_creer_classeur", "2", fichier="resultats.xlsx",
              feuilles=[{"nom": "Classement", "en_tetes": ["Rang"], "lignes": [[1]]}]),
        appel("fs_deplacer", "3", source="data/notes_M2GL.xlsx", destination="data/archives/notes_M2GL.xlsx"),
        AIMessage("resultats.xlsx créé, anciennes notes archivées."),
    )
    wid, run_id = lancer(client, scenario)
    data = base / "workspace" / "data"

    attendre(client, run_id, "waiting")
    assert not (data / "resultats.xlsx").exists()  # rien n'est écrit avant l'accord
    assert decider(client, run_id, True).status_code == 200
    attendre(client, run_id, "waiting")
    assert openpyxl.load_workbook(data / "resultats.xlsx").sheetnames == ["Classement"]
    decider(client, run_id, True)
    run = attendre(client, run_id, "done")

    assert (data / "archives" / "notes_M2GL.xlsx").is_file()
    types = {e["type"] for e in run["events"]}
    assert {"node_start", "tool_call", "tool_result", "interrupt", "message", "end"} <= types
    assert [j["function"] for j in run["tool_logs"]] == ["excel_lire_plage", "excel_creer_classeur", "fs_deplacer"]
    assert "fs_supprimer" not in modele.outils
    assert decider(client, run_id, True).status_code == 409

    flux = client.get(f"/runs/{run_id}/events").text
    assert '"type": "interrupt"' in flux and '"type": "end"' in flux
    assert client.get(f"/workflows/{wid}/runs").json()[0]["status"] == "done"


def test_refus_puis_memoire(client, base, scenario, simuler):
    modele = simuler(appel("fs_creer_dossier", "1", dossier="interdit"), AIMessage("Entendu."), AIMessage("Oui."))
    wid, run_id = lancer(client, avec_memoire(scenario))
    attendre(client, run_id, "waiting")
    decider(client, run_id, False)
    attendre(client, run_id, "done")
    assert not (base / "workspace" / "interdit").exists()
    assert "refusée" in [m for m in modele.recus[1] if isinstance(m, ToolMessage)][0].content

    second = client.post(f"/workflows/{wid}/runs", json={"message": "Tu te souviens ?"}).json()["run_id"]
    attendre(client, second, "done")
    assert any(m.content == "Traite les notes" for m in modele.recus[2])


def test_nouvelle_execution_annule_celle_en_attente(client, scenario, simuler):
    modele = simuler(appel("fs_creer_dossier", "1", dossier="x"), AIMessage("Nouvelle réponse."))
    wid, premier = lancer(client, avec_memoire(scenario))
    attendre(client, premier, "waiting")
    second = client.post(f"/workflows/{wid}/runs", json={"message": "Autre chose"}).json()["run_id"]
    attendre(client, second, "done")
    assert client.get(f"/runs/{premier}").json()["status"] == "cancelled"
    # L'appel resté sans réponse est complété avant l'envoi au modèle.
    assert any(isinstance(m, ToolMessage) and m.tool_call_id == "1" for m in modele.recus[1])


def test_reprise_apres_redemarrage(base, scenario, simuler):
    simuler(appel("fs_creer_dossier", "1", dossier="apres"), AIMessage("Fait."))
    with TestClient(app) as c:
        _, run_id = lancer(c, scenario)
        attendre(c, run_id, "waiting")
    with TestClient(app) as c:
        decider(c, run_id, True)
        attendre(c, run_id, "done")
    assert (base / "workspace" / "apres").is_dir()


def test_limite_d_iterations(client, scenario, simuler):
    next(n for n in scenario["nodes"] if n["id"] == "agent")["data"]["max_iterations"] = 2
    simuler(*[appel("fs_lister", str(i)) for i in range(5)])
    _, run_id = lancer(client, scenario)
    run = attendre(client, run_id, "done")
    assert len(run["tool_logs"]) == 2


def test_workflow_invalide(client, scenario):
    scenario["edges"] = []
    wid = client.post("/workflows", json=scenario).json()["id"]
    assert client.post(f"/workflows/{wid}/validate").json()["valid"] is False
    assert client.post(f"/workflows/{wid}/runs", json={"message": "x"}).status_code == 422


def lot(*appels):
    return AIMessage("", tool_calls=[{"name": n, "args": a, "id": str(i)} for i, (n, a) in enumerate(appels)])


def test_lot_d_ecritures_valide_une_par_une_dans_l_ordre(client, base, scenario, simuler):
    simuler(lot(("fs_creer_dossier", {"dossier": "a"}),
                ("fs_ecrire_texte", {"fichier": "a/n.txt", "contenu": "x"}),
                ("fs_deplacer", {"source": "a/n.txt", "destination": "b/n.txt"})), AIMessage("Fait."))
    _, run_id = lancer(client, scenario)
    for attendu in (1, 2, 3):
        for _ in range(200):
            run = client.get(f"/runs/{run_id}").json()
            pauses = [e for e in run["events"] if e["type"] == "interrupt"]
            if run["status"] == "waiting" and len(pauses) == attendu:
                break
            time.sleep(0.05)
        assert len(pauses) == attendu and len(pauses[-1]["data"]["actions"]) == 1
        assert len(run["tool_logs"]) == attendu - 1
        decider(client, run_id, True)
    run = attendre(client, run_id, "done")
    assert [j["function"] for j in run["tool_logs"]] == ["fs_creer_dossier", "fs_ecrire_texte", "fs_deplacer"]
    assert (base / "workspace" / "b" / "n.txt").is_file()


def test_refus_abandonne_la_suite_du_lot(client, base, scenario, simuler):
    modele = simuler(lot(("fs_lister", {}), ("fs_creer_dossier", {"dossier": "non"}),
                         ("fs_creer_dossier", {"dossier": "non_plus"})), AIMessage("Entendu."))
    _, run_id = lancer(client, scenario)
    attendre(client, run_id, "waiting")
    decider(client, run_id, False)
    run = attendre(client, run_id, "done")
    assert [j["function"] for j in run["tool_logs"]] == ["fs_lister"]
    assert not (base / "workspace" / "non").exists() and not (base / "workspace" / "non_plus").exists()
    assert len([m for m in modele.recus[1] if isinstance(m, ToolMessage)]) == 3


def test_echec_abandonne_la_suite_du_lot(client, base, scenario, simuler):
    modele = simuler(lot(("excel_creer_classement", {"source": "data/notes_M2GL.xlsx"}),
                         ("fs_deplacer", {"source": "data/notes_M2GL.xlsx", "destination": "data/archives/n.xlsx"})),
                     AIMessage("Je corrige."))
    _, run_id = lancer(client, scenario)
    attendre(client, run_id, "waiting")
    decider(client, run_id, True)
    run = attendre(client, run_id, "done")
    assert [j["function"] for j in run["tool_logs"]] == ["excel_creer_classement"]
    assert "Classeurs disponibles : ['notes_M2GL.xlsx']" in run["tool_logs"][0]["result"]
    assert (base / "workspace" / "data" / "notes_M2GL.xlsx").is_file()
    assert len([m for m in modele.recus[1] if isinstance(m, ToolMessage)]) == 2
