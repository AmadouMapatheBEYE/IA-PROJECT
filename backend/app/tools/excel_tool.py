"""Tool01 — classeurs Excel avec openpyxl."""
from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any

import openpyxl
from langchain_core.tools import BaseTool, tool
from openpyxl.utils.cell import coordinate_from_string, range_boundaries
from pydantic import BaseModel, Field

from app.compiler.schema import ExcelData
from app.tools.calculs import ajouter_colonne_moyenne, construire_classement
from app.tools.errors import erreurs_lisibles
from app.tools.security import chemin_sur, verifier_extension

MAX_LIGNES = 500
MAX_COLONNES = 100
ECRITURES = {"excel_ecrire_cellules", "excel_ajouter_feuille", "excel_creer_classeur",
             "excel_ajouter_moyennes", "excel_creer_classement"}


class FeuilleSpec(BaseModel):
    nom: str = Field(description="Nom de la feuille")
    en_tetes: list[str] = Field(default_factory=list, description="En-têtes (ligne 1)")
    lignes: list[list[Any]] = Field(default_factory=list, description="Lignes de données")


def fabrique_excel(config: ExcelData, racine) -> list[BaseTool]:
    """Renvoie les outils Excel liés à ce bac à sable. Le modèle ne choisit jamais la racine."""

    def resoudre(fichier: str):
        chemin = chemin_sur(racine, fichier)
        verifier_extension(chemin, [".xlsx"])
        return chemin

    def existant(fichier: str):
        chemin = resoudre(fichier)
        if not chemin.is_file():
            presents = sorted(p.relative_to(chemin_sur(racine, ".")).as_posix()
                              for p in chemin_sur(racine, ".").rglob("*.xlsx"))[:20]
            raise ValueError(f"Fichier introuvable : {fichier}. Les chemins partent du dossier du bloc Excel. "
                             f"Classeurs disponibles : {presents}")
        return chemin

    @contextmanager
    def ouvrir(fichier: str, **options):
        classeur = openpyxl.load_workbook(existant(fichier), **options)
        try:
            yield classeur
        finally:
            classeur.close()  # indispensable sous Windows pour pouvoir déplacer le fichier

    def feuille_de(classeur, nom: str):
        if nom not in classeur.sheetnames:
            raise ValueError(f"Feuille inconnue : {nom}. Feuilles disponibles : {classeur.sheetnames}")
        return classeur[nom]

    @tool
    @erreurs_lisibles
    def excel_lister_feuilles(fichier: str) -> str:
        """Liste les feuilles d'un classeur .xlsx avec leurs dimensions."""
        with ouvrir(fichier, read_only=True, data_only=True) as wb:
            return json.dumps(
                [{"feuille": ws.title, "lignes": ws.max_row, "colonnes": ws.max_column} for ws in wb],
                ensure_ascii=False,
            )

    @tool
    @erreurs_lisibles
    def excel_lire_plage(fichier: str, feuille: str, plage: str) -> str:
        """Lit une plage de cellules (ex. A1:F40), 500 lignes au maximum.
        Les formules ne sont pas recalculées : seule la valeur en cache est lue."""
        min_col, min_lig, max_col, max_lig = range_boundaries(plage.upper())
        if None in (min_col, min_lig, max_col, max_lig):
            raise ValueError("Plage attendue au format A1:F40")
        fin = min(max_lig, min_lig + MAX_LIGNES - 1)
        fin_col = min(max_col, min_col + MAX_COLONNES - 1)
        with ouvrir(fichier, read_only=True, data_only=True) as wb:
            valeurs = [
                list(ligne)
                for ligne in feuille_de(wb, feuille).iter_rows(
                    min_row=min_lig, max_row=fin, min_col=min_col, max_col=fin_col, values_only=True
                )
            ]
        texte = json.dumps(valeurs, ensure_ascii=False, default=str)
        if fin < max_lig or fin_col < max_col:
            texte += f"\n[Résultat tronqué à {MAX_LIGNES} lignes et {MAX_COLONNES} colonnes]"
        return texte

    @tool
    @erreurs_lisibles
    def excel_ecrire_cellules(fichier: str, feuille: str, cellules: dict[str, Any]) -> str:
        """Écrit des valeurs dans un classeur existant, ex. cellules={"F1": "Moyenne", "F2": 14.5}."""
        for reference in cellules:
            coordinate_from_string(reference.upper())  # refuse les plages et références invalides
        with ouvrir(fichier) as wb:
            ws = feuille_de(wb, feuille)
            for reference, valeur in cellules.items():
                ws[reference.upper()] = valeur
            wb.save(resoudre(fichier))
        return f"{len(cellules)} cellule(s) écrite(s) dans {fichier} / {feuille}"

    @tool
    @erreurs_lisibles
    def excel_ajouter_feuille(fichier: str, nom: str, en_tetes: list[str]) -> str:
        """Ajoute une feuille avec ses en-têtes à un classeur existant."""
        with ouvrir(fichier) as wb:
            if nom in wb.sheetnames:
                raise ValueError(f"La feuille {nom} existe déjà")
            wb.create_sheet(nom).append(en_tetes)
            wb.save(resoudre(fichier))
        return f"Feuille « {nom} » ajoutée à {fichier}"

    @tool
    @erreurs_lisibles
    def excel_creer_classeur(fichier: str, feuilles: list[FeuilleSpec]) -> str:
        """Crée un nouveau classeur .xlsx (feuilles, en-têtes et lignes). N'écrase jamais un fichier."""
        chemin = resoudre(fichier)
        if chemin.exists():
            raise ValueError(f"Le fichier {fichier} existe déjà : choisir un autre nom ou le déplacer")
        if not feuilles:
            raise ValueError("Au moins une feuille est requise")
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for spec in feuilles:
            ws = wb.create_sheet(spec.nom)
            if spec.en_tetes:
                ws.append(spec.en_tetes)
            for ligne in spec.lignes:
                ws.append(ligne)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        wb.save(chemin)
        return f"Fichier créé : {fichier}"

    @tool
    @erreurs_lisibles
    def excel_ajouter_moyennes(fichier: str, poids_cc: float = 0.4, poids_examen: float = 0.6) -> str:
        """Calcule en Python la note de chaque module (CC et Examen, ABS = 0) et ajoute
        la colonne Moyenne dans toutes les feuilles de matière du classeur."""
        with ouvrir(fichier) as wb:
            bilan = ajouter_colonne_moyenne(wb, poids_cc, poids_examen)
            wb.save(resoudre(fichier))
        return bilan

    @tool
    @erreurs_lisibles
    def excel_creer_classement(source: str, destination: str = "resultats.xlsx",
                               poids_cc: float = 0.4, poids_examen: float = 0.6) -> str:
        """Calcule en Python la moyenne générale pondérée de chaque étudiant à partir du classeur
        source et crée le classeur destination avec le classement. N'écrase jamais un fichier."""
        cible = resoudre(destination)
        if cible.exists():
            raise ValueError(f"Le fichier {destination} existe déjà : choisir un autre nom")
        with ouvrir(source, data_only=True) as wb:
            resultat, resume = construire_classement(wb, poids_cc, poids_examen)
        cible.parent.mkdir(parents=True, exist_ok=True)
        resultat.save(cible)
        return f"Fichier créé : {destination}. {resume}"

    outils: list[BaseTool] = []
    if config.allow_read:
        outils += [excel_lister_feuilles, excel_lire_plage]
    if config.allow_write:
        outils += [excel_ecrire_cellules, excel_ajouter_feuille, excel_creer_classeur]
        if config.allow_calculations:
            outils += [excel_ajouter_moyennes, excel_creer_classement]
    return outils
