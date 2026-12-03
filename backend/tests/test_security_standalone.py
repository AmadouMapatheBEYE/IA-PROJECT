"""
Tests autonomes — logique chemin_sur() sans dépendances externes.
Fonctionne avec pytest seul (pas besoin de pydantic/langchain).
"""
import sys
import os
from pathlib import Path

# Injecter la logique directement pour éviter l'import pydantic
def chemin_sur(racine: Path, relatif: str) -> Path:
    if Path(relatif).is_absolute():
        raise PermissionError(f"Chemin absolu refusé : {relatif!r}")
    resolu = (racine / relatif).resolve()
    try:
        resolu.relative_to(racine.resolve())
    except ValueError:
        raise PermissionError(f"Traversée refusée : {relatif!r}")
    return resolu


def test_chemin_simple(tmp_path):
    p = chemin_sur(tmp_path, "notes.xlsx")
    assert p == (tmp_path / "notes.xlsx").resolve()


def test_chemin_sous_dossier(tmp_path):
    p = chemin_sur(tmp_path, "archives/old.xlsx")
    assert p.parent == (tmp_path / "archives").resolve()


def test_traversee_refusee(tmp_path):
    try:
        chemin_sur(tmp_path, "../secret.txt")
        assert False, "Devrait lever PermissionError"
    except PermissionError:
        pass


def test_chemin_absolu_refuse(tmp_path):
    try:
        chemin_sur(tmp_path, "/etc/passwd")
        assert False, "Devrait lever PermissionError"
    except PermissionError:
        pass


def test_double_traversee(tmp_path):
    try:
        chemin_sur(tmp_path, "sous/../../../etc/passwd")
        assert False, "Devrait lever PermissionError"
    except PermissionError:
        pass
