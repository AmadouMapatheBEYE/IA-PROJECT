"""Tests unitaires — sécurité des chemins."""
import pytest
from pathlib import Path
from app.tools.security import chemin_sur


@pytest.fixture
def racine(tmp_path):
    return tmp_path


def test_chemin_simple(racine):
    p = chemin_sur(racine, "notes.xlsx")
    assert p == racine / "notes.xlsx"


def test_chemin_sous_dossier(racine):
    p = chemin_sur(racine, "archives/old.xlsx")
    assert p.parent == racine / "archives"


def test_traversee_refusee(racine):
    with pytest.raises(PermissionError):
        chemin_sur(racine, "../secret.txt")


def test_chemin_absolu_refuse(racine):
    with pytest.raises(PermissionError):
        chemin_sur(racine, "/etc/passwd")


def test_double_traversee_refusee(racine):
    with pytest.raises(PermissionError):
        chemin_sur(racine, "sous/../../../etc/passwd")
