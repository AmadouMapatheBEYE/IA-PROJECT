"""Tests unitaires — FsTool."""
import json
import pytest
from pathlib import Path

from app.tools.fs_tool import fabrique_fs
from app.tools.security import FsConfig


@pytest.fixture
def config(tmp_path):
    return FsConfig(racine=tmp_path, suppression_activee=True, human_in_the_loop=False)


@pytest.fixture
def outils(config):
    return fabrique_fs(config)


@pytest.fixture
def fichier_texte(config):
    p = config.racine / "rapport.txt"
    p.write_text("Ligne 1\nLigne 2\nLigne 3", encoding="utf-8")
    return "rapport.txt"


def test_lister_vide(outils):
    result = outils["fs_lister"].invoke({"dossier": ".", "filtre": "*.xlsx"})
    data = json.loads(result)
    assert isinstance(data, list)


def test_lire_texte(outils, fichier_texte):
    result = outils["fs_lire_texte"].invoke({"fichier": fichier_texte})
    assert "Ligne 1" in result
    assert "Ligne 3" in result


def test_lire_fichier_inexistant(outils):
    result = outils["fs_lire_texte"].invoke({"fichier": "fantome.txt"})
    assert "ERREUR" in result


def test_ecrire_texte(outils, config):
    result = outils["fs_ecrire_texte"].invoke({
        "fichier": "sortie.txt",
        "contenu": "Résultats de l'analyse\n42 étudiants",
    })
    data = json.loads(result)
    assert "sortie.txt" in data["fichier_ecrit"]
    assert (config.racine / "sortie.txt").exists()


def test_creer_dossier(outils, config):
    result = outils["fs_creer_dossier"].invoke({"dossier": "archives/2027"})
    data = json.loads(result)
    assert (config.racine / "archives" / "2027").is_dir()


def test_deplacer(outils, config, fichier_texte):
    result = outils["fs_deplacer"].invoke({
        "source": fichier_texte,
        "destination": "archives/rapport.txt",
    })
    data = json.loads(result)
    assert not (config.racine / fichier_texte).exists()
    assert (config.racine / "archives" / "rapport.txt").exists()


def test_supprimer_active(outils, config, fichier_texte):
    result = outils["fs_supprimer"].invoke({"fichier": fichier_texte})
    data = json.loads(result)
    assert not (config.racine / fichier_texte).exists()


def test_supprimer_desactive(config, tmp_path):
    cfg = FsConfig(racine=tmp_path, suppression_activee=False)
    outils = fabrique_fs(cfg)
    p = tmp_path / "test.txt"
    p.write_text("contenu")
    result = outils["fs_supprimer"].invoke({"fichier": "test.txt"})
    assert "ERREUR" in result
    assert p.exists()


def test_traversee_refusee(outils):
    result = outils["fs_lire_texte"].invoke({"fichier": "../../etc/passwd"})
    assert "ERREUR_SECURITE" in result
