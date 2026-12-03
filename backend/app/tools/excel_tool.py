"""
Tool 01 — ExcelTool
Toutes les opérations sur les classeurs .xlsx via openpyxl.
Chaque fonction expose un outil LangChain typé et sécurisé.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import openpyxl
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.tools.security import chemin_sur, ExcelConfig

logger = logging.getLogger(__name__)

MAX_LIGNES = 200  # nombre maximal de lignes renvoyées au modèle


# ---------------------------------------------------------------------------
# Schémas Pydantic pour les entrées
# ---------------------------------------------------------------------------

class ListerFeuillesInput(BaseModel):
    fichier: str = Field(description="Nom du fichier .xlsx (relatif au dossier racine)")


class LirePlageInput(BaseModel):
    fichier: str = Field(description="Nom du fichier .xlsx")
    feuille: str = Field(description="Nom de la feuille")
    plage: str = Field(default="A1:Z200", description="Plage Excel, ex: A1:F40")


class EcrireCellulesInput(BaseModel):
    fichier: str = Field(description="Nom du fichier .xlsx")
    feuille: str = Field(description="Nom de la feuille")
    cellules: dict[str, Any] = Field(
        description='Dictionnaire cellule→valeur, ex: {"B2": 13.5, "C2": "Admis"}'
    )


class AjouterFeuilleInput(BaseModel):
    fichier: str = Field(description="Nom du fichier .xlsx")
    nom: str = Field(description="Nom de la nouvelle feuille")
    en_tetes: list[str] = Field(default_factory=list, description="En-têtes de colonnes (ligne 1)")


class CreerClasseurInput(BaseModel):
    fichier: str = Field(description="Nom du nouveau fichier .xlsx")
    feuilles: list[dict] = Field(
        description='Liste de {nom, en_tetes, lignes?}, ex: [{"nom":"Résultats","en_tetes":["Matricule","Moyenne"]}]'
    )


# ---------------------------------------------------------------------------
# Fabrique : crée les outils liés à une config de bloc
# ---------------------------------------------------------------------------

def fabrique_excel(config: ExcelConfig):
    racine = config.racine

    @tool(args_schema=ListerFeuillesInput)
    def excel_lister_feuilles(fichier: str) -> str:
        """Liste les feuilles d'un classeur Excel et indique leurs dimensions."""
        try:
            path = chemin_sur(racine, fichier)
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            infos = []
            for name in wb.sheetnames:
                ws = wb[name]
                infos.append({
                    "feuille": name,
                    "lignes": ws.max_row,
                    "colonnes": ws.max_column,
                })
            wb.close()
            return json.dumps(infos, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("excel_lister_feuilles")
            return f"ERREUR: {e}"

    @tool(args_schema=LirePlageInput)
    def excel_lire_plage(fichier: str, feuille: str, plage: str = "A1:Z200") -> str:
        """Lit une plage de cellules et renvoie un tableau JSON de valeurs.
        Note : les formules ne sont PAS recalculées, seule la valeur mise en cache est lue."""
        try:
            path = chemin_sur(racine, fichier)
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            if feuille not in wb.sheetnames:
                return f"ERREUR: Feuille '{feuille}' inexistante. Feuilles disponibles : {wb.sheetnames}"
            ws = wb[feuille]
            rows = []
            for i, row in enumerate(ws[plage]):
                if i >= MAX_LIGNES:
                    rows.append(["[TRONQUÉ — limite atteinte]"])
                    break
                rows.append([
                    None if cell.value is None else cell.value
                    for cell in row
                ])
            wb.close()
            return json.dumps(rows, ensure_ascii=False, default=str)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("excel_lire_plage")
            return f"ERREUR: {e}"

    @tool(args_schema=EcrireCellulesInput)
    def excel_ecrire_cellules(fichier: str, feuille: str, cellules: dict[str, Any]) -> str:
        """Écrit des valeurs dans des cellules d'un classeur existant.
        Requiert une validation humaine si l'option human_in_the_loop est activée."""
        try:
            path = chemin_sur(racine, fichier)
            wb = openpyxl.load_workbook(path)
            if feuille not in wb.sheetnames:
                return f"ERREUR: Feuille '{feuille}' inexistante."
            ws = wb[feuille]
            for ref, valeur in cellules.items():
                ws[ref] = valeur
            wb.save(path)
            return json.dumps({"ecrites": list(cellules.keys()), "fichier": fichier}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("excel_ecrire_cellules")
            return f"ERREUR: {e}"

    @tool(args_schema=AjouterFeuilleInput)
    def excel_ajouter_feuille(fichier: str, nom: str, en_tetes: list[str] = None) -> str:
        """Ajoute une nouvelle feuille à un classeur existant avec des en-têtes optionnels."""
        try:
            path = chemin_sur(racine, fichier)
            wb = openpyxl.load_workbook(path)
            if nom in wb.sheetnames:
                return f"ERREUR: La feuille '{nom}' existe déjà."
            ws = wb.create_sheet(title=nom)
            if en_tetes:
                ws.append(en_tetes)
            wb.save(path)
            return json.dumps({"feuille_creee": nom, "fichier": fichier}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except FileNotFoundError:
            return f"ERREUR: Fichier introuvable — {fichier}"
        except Exception as e:
            logger.exception("excel_ajouter_feuille")
            return f"ERREUR: {e}"

    @tool(args_schema=CreerClasseurInput)
    def excel_creer_classeur(fichier: str, feuilles: list[dict]) -> str:
        """Crée un nouveau classeur Excel avec une ou plusieurs feuilles et leurs en-têtes."""
        try:
            path = chemin_sur(racine, fichier)
            wb = openpyxl.Workbook()
            # Supprimer la feuille vide par défaut
            del wb[wb.sheetnames[0]]
            for fdef in feuilles:
                ws = wb.create_sheet(title=fdef["nom"])
                if fdef.get("en_tetes"):
                    ws.append(fdef["en_tetes"])
                for ligne in fdef.get("lignes", []):
                    ws.append(ligne)
            wb.save(path)
            return json.dumps({"fichier_cree": str(path), "feuilles": [f["nom"] for f in feuilles]}, ensure_ascii=False)
        except PermissionError as e:
            return f"ERREUR_SECURITE: {e}"
        except Exception as e:
            logger.exception("excel_creer_classeur")
            return f"ERREUR: {e}"

    return {
        "excel_lister_feuilles": excel_lister_feuilles,
        "excel_lire_plage": excel_lire_plage,
        "excel_ecrire_cellules": excel_ecrire_cellules,
        "excel_ajouter_feuille": excel_ajouter_feuille,
        "excel_creer_classeur": excel_creer_classeur,
    }
