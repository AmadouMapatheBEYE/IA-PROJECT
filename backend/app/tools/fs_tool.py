"""
Tool 02 — FsTool
Opérations sur le système de fichiers local.
Toutes les écritures passent par la validation humaine si activée.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.tools.security import chemin_sur, FsConfig

logger = logging.getLogger(__name__)

EXTENSIONS_AUTORISEES = {".xlsx", ".xls", ".csv", ".txt", ".json", ".md"}
MAX_LECTURE_OCTETS = 512 * 1024  # 512 Ko
MAX_LIGNES_RENVOYEES = 300


# ---------------------------------------------------------------------------
# Schémas
# ---------------------------------------------------------------------------

class ListerInput(BaseModel):
    dossier: str = Field(default=".", description="Dossier à lister (relatif au dossier racine)")
    filtre: str = Field(default="*", description="Glob, ex: *.xlsx")


class LireTexteInput(BaseModel):
    fichier: str = Field(description="Chemin relatif du fichier à lire")


class EcrireTexteInput(BaseModel):
    fichier: str = Field(description="Chemin relatif du fichier à écrire")
    contenu: str = Field(description="Contenu textuel à écrire")


class CreerDossierInput(BaseModel):
    dossier: str = Field(description="Chemin relatif du dossier à créer")


class DeplacerInput(BaseModel):
    source: str = Field(description="Chemin relatif source")
    destination: str = Field(description="Chemin relatif destination")


class SupprimerInput(BaseModel):
    fichier: str = Field(description="Chemin relatif du fichier à supprimer")


# ---------------------------------------------------------------------------
# Fabrique
# ---------------------------------------------------------------------------

def fabrique_fs(config: FsConfig):
    racine = config.racine
    suppression_activee = config.suppression_activee

    @tool(args_schema=ListerInput)
    def fs_lister(dossier: str = ".", filtre: str = "*") -> str:
        """Liste les fichiers d'un dossier avec leur taille et date de modification."""
        try:
            path = chemin_sur(racine, dossier)
            if not path.is_dir():
                return f"ERREUR: '{dossier}' n'est pas un dossier."
            entrees = []
            for p in sorted(path.glob(filtre)):
                if p.is_file():
                    stat = p.stat()
                    entrees.append({
                        "nom": p.name,
                        "chemin": str(p.relative_to(racine)),
                        "taille_octets": stat.st_size,
                        "modifie": str(p.stat().st_mtime),
                    })
            return json.dumps(entrees, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except Exception as e:
            logger.exception("fs_lister")
            return f"ERREUR: {e}"

    @tool(args_schema=LireTexteInput)
    def fs_lire_texte(fichier: str) -> str:
        """Lit le contenu textuel d'un fichier (limité à 512 Ko et 300 lignes)."""
        try:
            path = chemin_sur(racine, fichier)
            if path.suffix.lower() not in EXTENSIONS_AUTORISEES:
                return f"ERREUR: Extension '{path.suffix}' non autorisée pour la lecture texte."
            taille = path.stat().st_size
            if taille > MAX_LECTURE_OCTETS:
                return f"ERREUR: Fichier trop volumineux ({taille} octets > {MAX_LECTURE_OCTETS})."
            lignes = path.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(lignes) > MAX_LIGNES_RENVOYEES:
                lignes = lignes[:MAX_LIGNES_RENVOYEES]
                lignes.append(f"[TRONQUÉ — {len(lignes)} premières lignes sur {len(lignes)} total]")
            return "\n".join(lignes)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("fs_lire_texte")
            return f"ERREUR: {e}"

    @tool(args_schema=EcrireTexteInput)
    def fs_ecrire_texte(fichier: str, contenu: str) -> str:
        """Écrit du texte dans un fichier (crée les dossiers parents si nécessaire)."""
        try:
            path = chemin_sur(racine, fichier)
            if path.suffix.lower() not in EXTENSIONS_AUTORISEES:
                return f"ERREUR: Extension '{path.suffix}' non autorisée pour l'écriture."
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contenu, encoding="utf-8")
            return json.dumps({"fichier_ecrit": str(path.relative_to(racine)), "octets": len(contenu.encode())}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except Exception as e:
            logger.exception("fs_ecrire_texte")
            return f"ERREUR: {e}"

    @tool(args_schema=CreerDossierInput)
    def fs_creer_dossier(dossier: str) -> str:
        """Crée un dossier (et ses parents) s'il n'existe pas déjà."""
        try:
            path = chemin_sur(racine, dossier)
            path.mkdir(parents=True, exist_ok=True)
            return json.dumps({"dossier_cree": str(path.relative_to(racine))}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except Exception as e:
            logger.exception("fs_creer_dossier")
            return f"ERREUR: {e}"

    @tool(args_schema=DeplacerInput)
    def fs_deplacer(source: str, destination: str) -> str:
        """Déplace ou renomme un fichier dans le dossier de travail."""
        try:
            src = chemin_sur(racine, source)
            dst = chemin_sur(racine, destination)
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
            return json.dumps({"deplace": source, "vers": str(dst.relative_to(racine))}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier source introuvable — {source}"
        except Exception as e:
            logger.exception("fs_deplacer")
            return f"ERREUR: {e}"

    @tool(args_schema=SupprimerInput)
    def fs_supprimer(fichier: str) -> str:
        """Supprime un fichier. Désactivée par défaut, nécessite suppression_activee=true dans la config."""
        if not suppression_activee:
            return "ERREUR: La suppression est désactivée pour ce bloc. Activez suppression_activee dans la configuration."
        try:
            path = chemin_sur(racine, fichier)
            path.unlink()
            return json.dumps({"supprime": fichier}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("fs_supprimer")
            return f"ERREUR: {e}"

    return {
        "fs_lister": fs_lister,
        "fs_lire_texte": fs_lire_texte,
        "fs_ecrire_texte": fs_ecrire_texte,
        "fs_creer_dossier": fs_creer_dossier,
        "fs_deplacer": fs_deplacer,
        "fs_supprimer": fs_supprimer,
    }
