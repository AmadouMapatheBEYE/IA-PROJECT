"""
Sécurité commune aux tools.
- chemin_sur() : résout et vérifie que le chemin reste sous la racine
- Modèles de config pour ExcelTool et FsTool
"""
from __future__ import annotations

from pathlib import Path
from pydantic import BaseModel, Field


class ExcelConfig(BaseModel):
    racine: Path = Field(description="Dossier racine absolu autorisé pour les fichiers Excel")
    human_in_the_loop: bool = Field(default=True, description="Demande confirmation avant toute écriture")


class FsConfig(BaseModel):
    racine: Path = Field(description="Dossier racine absolu autorisé pour les opérations FS")
    extensions_autorisees: list[str] = Field(
        default_factory=lambda: [".xlsx", ".xls", ".csv", ".txt", ".json", ".md"]
    )
    suppression_activee: bool = Field(default=False)
    human_in_the_loop: bool = Field(default=True)


def chemin_sur(racine: Path, relatif: str) -> Path:
    """
    Résout `relatif` par rapport à `racine` et lève PermissionError
    si le chemin résultant sort de la racine (traversée de répertoire).
    Refuse également les chemins absolus.
    """
    if Path(relatif).is_absolute():
        raise PermissionError(f"Les chemins absolus sont refusés : {relatif!r}")

    resolu = (racine / relatif).resolve()

    try:
        resolu.relative_to(racine.resolve())
    except ValueError:
        raise PermissionError(
            f"Traversée de répertoire refusée : {relatif!r} sort de {racine}"
        )

    return resolu
