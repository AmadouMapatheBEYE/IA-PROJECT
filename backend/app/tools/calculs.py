"""
Calculs de notes faits en Python (extension de Tool01, activée par `allow_calculations`).
openpyxl ne calcule rien et un petit modèle local se trompe sur 125 notes :
le modèle décide quoi faire, Python fait l'arithmétique.
"""
from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal

from openpyxl import Workbook

COLONNE = "Moyenne"


def arrondir(valeur: Decimal) -> float:
    return float(valeur.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def en_note(valeur, feuille: str, ligne: int) -> Decimal:
    if isinstance(valeur, str) and valeur.strip().upper() == "ABS":
        return Decimal(0)
    if isinstance(valeur, (int, float)) and 0 <= valeur <= 20:
        return Decimal(str(valeur))
    raise ValueError(f"Note invalide dans « {feuille} », ligne {ligne} : {valeur!r}")


def reperer(feuille, *debuts: str):
    """Cherche la ligne d'en-têtes contenant ces colonnes ; renvoie (ligne, {début: colonne})."""
    for ligne in feuille.iter_rows(max_row=20):
        titres = {str(c.value).strip().lower(): c.column for c in ligne if c.value is not None}
        trouves = {d: next((col for t, col in titres.items() if t.startswith(d.lower())), None) for d in debuts}
        if all(trouves.values()):
            return ligne[0].row, trouves
    return None, {}


def coefficients(classeur) -> dict[str, Decimal]:
    for feuille in classeur:
        entete, col = reperer(feuille, "coefficient", "feuille")
        if entete:
            resultat = {}
            for n in range(entete + 1, feuille.max_row + 1):
                nom, coef = feuille.cell(n, col["feuille"]).value, feuille.cell(n, col["coefficient"]).value
                if nom in classeur.sheetnames and isinstance(coef, (int, float)):
                    resultat[nom] = Decimal(str(coef))
            if resultat:
                return resultat
    raise ValueError("Tableau des coefficients introuvable (colonnes « Coefficient » et « Feuille »)")


def notes_de_module(classeur, poids_cc: float, poids_examen: float):
    """Pour chaque matière : (feuille, ligne d'en-têtes, colonnes, {ligne: (identité, note)})."""
    if abs(poids_cc + poids_examen - 1) > 1e-9:
        raise ValueError("Les poids du CC et de l'examen doivent totaliser 1")
    cc, ex = Decimal(str(poids_cc)), Decimal(str(poids_examen))
    for nom in coefficients(classeur):
        feuille = classeur[nom]
        entete, col = reperer(feuille, "matricule", "prénom", "nom", "cc", "examen")
        if not entete:
            raise ValueError(f"En-têtes Matricule, Prénom, Nom, CC, Examen introuvables dans « {nom} »")
        lignes = {}
        for n in range(entete + 1, feuille.max_row + 1):
            matricule = feuille.cell(n, col["matricule"]).value
            if matricule is None:
                continue
            identite = (matricule, feuille.cell(n, col["prénom"]).value, feuille.cell(n, col["nom"]).value)
            note = cc * en_note(feuille.cell(n, col["cc"]).value, nom, n) \
                + ex * en_note(feuille.cell(n, col["examen"]).value, nom, n)
            lignes[n] = (identite, note)
        yield feuille, entete, col, lignes


def ajouter_colonne_moyenne(classeur, poids_cc: float, poids_examen: float) -> str:
    bilan = []
    for feuille, entete, _, lignes in list(notes_de_module(classeur, poids_cc, poids_examen)):
        titres = {c.value: c.column for c in feuille[entete]}
        colonne = titres.get(COLONNE) or feuille.max_column + 1
        feuille.cell(entete, colonne, COLONNE)
        for n, (_, note) in lignes.items():
            feuille.cell(n, colonne, arrondir(note))
        bilan.append(f"{feuille.title} ({len(lignes)} étudiants)")
    return "Colonne Moyenne ajoutée : " + ", ".join(bilan)


def construire_classement(classeur, poids_cc: float, poids_examen: float) -> tuple[Workbook, str]:
    coefs = coefficients(classeur)
    totaux: dict = {}
    for feuille, _, _, lignes in notes_de_module(classeur, poids_cc, poids_examen):
        for identite, note in lignes.values():
            etudiant = totaux.setdefault(identite[0], {"identite": identite, "points": Decimal(0), "matieres": set()})
            etudiant["points"] += note * coefs[feuille.title]
            etudiant["matieres"].add(feuille.title)
    total_coefs = sum(coefs.values())
    for matricule, e in totaux.items():
        if e["matieres"] != set(coefs):
            raise ValueError(f"Notes manquantes pour {matricule} : {sorted(set(coefs) - e['matieres'])}")
    classes = sorted(totaux.values(), key=lambda e: (-e["points"], e["identite"][0]))
    resultat = Workbook()
    page = resultat.active
    page.title = "Classement"
    page.append(["Rang", "Matricule", "Prénom", "Nom", COLONNE])
    lignes = [[rang, *e["identite"], arrondir(e["points"] / total_coefs)] for rang, e in enumerate(classes, 1)]
    for ligne in lignes:
        page.append(ligne)
    resume = json.dumps({"etudiants": len(lignes), "trois_premiers": lignes[:3]}, ensure_ascii=False)
    return resultat, resume
