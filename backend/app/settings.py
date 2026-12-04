"""Chemins et configuration globale (surchargeables par variables d'environnement)."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

_RACINE_DEPOT = Path(__file__).resolve().parents[2]
load_dotenv(_RACINE_DEPOT / ".env")


def base_dir() -> Path:
    """Dossier de référence : les racines des blocs outils sont relatives à lui."""
    return Path(os.getenv("AGENTFLOW_BASE") or _RACINE_DEPOT).resolve()


def workspace_dir() -> Path:
    """Seul dossier dans lequel les outils ont le droit de travailler."""
    return base_dir() / "workspace"


def data_dir() -> Path:
    """Bases SQLite (workflows, exécutions, checkpoints)."""
    return base_dir() / "data"


def scenario_path() -> Path:
    return Path(__file__).resolve().parents[1] / "scenarios" / "notes_m2gl.json"


def preparer_workspace() -> None:
    """Au premier démarrage, crée workspace/data et y dépose le classeur de démonstration."""
    cible = workspace_dir() / "data"
    if cible.exists():
        return
    cible.mkdir(parents=True)
    source = base_dir() / "notes_M2GL.xlsx"
    if source.is_file():
        shutil.copy2(source, cible / source.name)
