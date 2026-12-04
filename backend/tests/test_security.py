"""Tentatives de sortie du bac à sable."""
import pytest

from app.tools.security import chemin_sur


def test_chemin_normal(tmp_path):
    assert chemin_sur(tmp_path, "a/b.txt") == tmp_path.resolve() / "a" / "b.txt"


@pytest.mark.parametrize("malveillant", [
    "../secret.txt", "a/../../secret.txt", "..\\secret.txt", "/etc/passwd",
    "\\Windows\\win.ini", "C:\\Windows\\win.ini", "C:secret.txt", "\\\\serveur\\partage\\x",
])
def test_chemin_malveillant(tmp_path, malveillant):
    with pytest.raises(PermissionError):
        chemin_sur(tmp_path / "racine", malveillant)


def test_dossier_voisin_de_meme_prefixe(tmp_path):
    (tmp_path / "data-secret").mkdir()
    with pytest.raises(PermissionError):
        chemin_sur(tmp_path / "data", "../data-secret/x.txt")


def test_lien_symbolique_sortant(tmp_path):
    (tmp_path / "racine").mkdir()
    (tmp_path / "dehors").mkdir()
    try:
        (tmp_path / "racine" / "lien").symlink_to(tmp_path / "dehors", target_is_directory=True)
    except OSError:
        pytest.skip("Liens symboliques non autorisés sur ce poste")
    with pytest.raises(PermissionError):
        chemin_sur(tmp_path / "racine", "lien/x.txt")
