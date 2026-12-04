"""Tool02 — système de fichiers, confiné au dossier racine du bloc."""
from __future__ import annotations

import json
from datetime import datetime

from langchain_core.tools import BaseTool, tool

from app.compiler.schema import FsData
from app.tools.errors import erreurs_lisibles
from app.tools.security import chemin_sur, verifier_extension

MAX_LECTURE_OCTETS = 20 * 1024
MAX_ENTREES = 500
ECRITURES = {"fs_ecrire_texte", "fs_creer_dossier", "fs_deplacer", "fs_supprimer"}


def fabrique_fs(config: FsData, racine) -> list[BaseTool]:
    base = racine.resolve()

    def resoudre_fichier(chemin: str):
        cible = chemin_sur(base, chemin)
        verifier_extension(cible, config.extensions)
        return cible

    def relatif(chemin) -> str:
        return chemin.relative_to(base).as_posix()

    @tool
    @erreurs_lisibles
    def fs_lister(dossier: str = ".", motif: str = "*") -> str:
        """Liste le contenu d'un dossier (noms, tailles, dates). motif : ex. *.xlsx"""
        cible = chemin_sur(base, dossier)
        if not cible.is_dir():
            raise ValueError(f"« {dossier} » n'est pas un dossier")
        if "/" in motif or "\\" in motif or ".." in motif:
            raise PermissionError("Le motif ne doit contenir ni séparateur de chemin ni « .. »")
        entrees = []
        for p in sorted(cible.glob(motif)):
            if not p.resolve().is_relative_to(base):
                continue  # lien symbolique pointant hors du bac à sable
            infos = p.stat()
            entrees.append({
                "nom": relatif(p) + ("/" if p.is_dir() else ""),
                "taille_octets": None if p.is_dir() else infos.st_size,
                "modifie": datetime.fromtimestamp(infos.st_mtime).isoformat(timespec="seconds"),
            })
        return json.dumps(entrees[:MAX_ENTREES], ensure_ascii=False)

    @tool
    @erreurs_lisibles
    def fs_lire_texte(fichier: str) -> str:
        """Lit un fichier texte (contenu limité à 20 Ko)."""
        cible = resoudre_fichier(fichier)
        with cible.open("rb") as flux:
            brut = flux.read(MAX_LECTURE_OCTETS + 1)
        if b"\x00" in brut:
            raise ValueError("Fichier binaire : utiliser les outils Excel pour les .xlsx")
        texte = brut[:MAX_LECTURE_OCTETS].decode("utf-8", errors="replace")
        if len(brut) > MAX_LECTURE_OCTETS:
            texte += "\n[Contenu tronqué à 20 Ko]"
        return texte

    @tool
    @erreurs_lisibles
    def fs_ecrire_texte(fichier: str, contenu: str) -> str:
        """Écrit un fichier texte (remplace le contenu existant)."""
        cible = resoudre_fichier(fichier)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(contenu, encoding="utf-8")
        return f"Fichier écrit : {relatif(cible)}"

    @tool
    @erreurs_lisibles
    def fs_creer_dossier(dossier: str) -> str:
        """Crée un dossier et ses parents."""
        cible = chemin_sur(base, dossier)
        cible.mkdir(parents=True, exist_ok=True)
        return f"Dossier prêt : {relatif(cible)}"

    @tool
    @erreurs_lisibles
    def fs_deplacer(source: str, destination: str) -> str:
        """Déplace ou renomme un fichier. Si la destination est un dossier existant,
        le fichier y est placé. N'écrase jamais un fichier."""
        origine = resoudre_fichier(source)
        if not origine.is_file():
            raise ValueError(f"Fichier source introuvable : {source}")
        cible = chemin_sur(base, destination)
        if cible.is_dir():
            cible = cible / origine.name
        verifier_extension(cible, config.extensions)
        if cible.exists():
            raise ValueError(f"La destination existe déjà : {relatif(cible)}")
        cible.parent.mkdir(parents=True, exist_ok=True)
        origine.rename(cible)
        return f"Fichier déplacé : {source} -> {relatif(cible)}"

    @tool
    @erreurs_lisibles
    def fs_supprimer(fichier: str) -> str:
        """Supprime définitivement un fichier."""
        resoudre_fichier(fichier).unlink()
        return f"Fichier supprimé : {fichier}"

    outils: list[BaseTool] = [fs_lister, fs_lire_texte]
    if config.allow_write:
        outils += [fs_ecrire_texte, fs_creer_dossier, fs_deplacer]
    if config.allow_delete:
        outils.append(fs_supprimer)
    return outils
