import json

import pytest

from app.compiler.schema import FsData
from app.tools.fs_tool import fabrique_fs


def creer(racine, **reglages):
    return {o.name: o for o in fabrique_fs(FsData(root="x", **reglages), racine)}


@pytest.fixture
def racine(tmp_path):
    dossier = tmp_path / "racine"
    dossier.mkdir()
    (tmp_path / "secret.txt").write_text("secret")
    (dossier / "a.txt").write_text("bonjour", encoding="utf-8")
    return dossier


def test_lister_et_lire(racine):
    outils = creer(racine)
    assert json.loads(outils["fs_lister"].invoke({}))[0]["nom"] == "a.txt"
    assert outils["fs_lire_texte"].invoke({"fichier": "a.txt"}) == "bonjour"


def test_motif_ne_sort_pas_du_bac_a_sable(racine):
    resultat = creer(racine)["fs_lister"].invoke({"dossier": ".", "motif": "../*"})
    assert "Erreur de sécurité" in resultat and "secret" not in resultat


def test_lecture_tronquee_a_20_ko(racine):
    (racine / "gros.txt").write_text("x" * 50_000)
    assert len(creer(racine)["fs_lire_texte"].invoke({"fichier": "gros.txt"})) < 21_000


def test_ecrire_et_ranger(racine):
    outils = creer(racine, allow_write=True)
    outils["fs_ecrire_texte"].invoke({"fichier": "b.txt", "contenu": "x"})
    outils["fs_creer_dossier"].invoke({"dossier": "archives"})
    outils["fs_deplacer"].invoke({"source": "a.txt", "destination": "archives"})
    assert (racine / "archives" / "a.txt").is_file()
    refus = outils["fs_deplacer"].invoke({"source": "b.txt", "destination": "archives/a.txt"})
    assert "existe déjà" in refus and (racine / "b.txt").exists()


def test_extensions(racine):
    outils = creer(racine, allow_write=True)
    assert "Erreur de sécurité" in outils["fs_ecrire_texte"].invoke({"fichier": "x.py", "contenu": ""})
    assert "Erreur de sécurité" in outils["fs_deplacer"].invoke({"source": "a.txt", "destination": "a.exe"})


def test_droits(racine):
    assert set(creer(racine)) == {"fs_lister", "fs_lire_texte"}
    assert "fs_supprimer" not in creer(racine, allow_write=True)
    creer(racine, allow_delete=True)["fs_supprimer"].invoke({"fichier": "a.txt"})
    assert not (racine / "a.txt").exists()
