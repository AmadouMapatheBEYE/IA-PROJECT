"""Sécurité commune aux outils : résolution des chemins dans le bac à sable."""
from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath


def chemin_sur(racine: Path, relatif: str) -> Path:
    """
    Résout `relatif` sous `racine`. Refuse les chemins absolus (Unix ou Windows),
    les lettres de lecteur et tout chemin qui sort de la racine après résolution
    (« .. », liens symboliques).
    """
    texte = str(relatif)
    windows = PureWindowsPath(texte)
    if PurePosixPath(texte).is_absolute() or windows.drive or windows.root:
        raise PermissionError(f"Chemin absolu refusé : {relatif}")

    base = Path(racine).resolve()
    cible = (base / texte.replace("\\", "/")).resolve()
    if not cible.is_relative_to(base):
        raise PermissionError(f"Chemin hors du dossier autorisé : {relatif}")
    return cible


def verifier_extension(chemin: Path, autorisees: list[str]) -> None:
    permises = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in autorisees}
    if chemin.suffix.lower() not in permises:
        raise PermissionError(
            f"Extension « {chemin.suffix or '(aucune)'} » non autorisée. Permises : {sorted(permises)}"
        )
