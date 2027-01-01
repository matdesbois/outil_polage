import csv
from pathlib import Path

from .models import valeur_texte


def lire_tableur(chemin):
    path = Path(chemin)
    suffixe = path.suffix.lower()
    if suffixe in {".xlsx", ".xlsm"}:
        return _lire_xlsx(path)
    if suffixe == ".csv":
        return _lire_csv(path)
    raise ValueError("Format non pris en charge. Utiliser un fichier Excel .xlsx.")


def _lire_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as flux:
        lecteur = csv.DictReader(flux)
        colonnes = list(lecteur.fieldnames or [])
        lignes = [{c: valeur_texte(row.get(c)) for c in colonnes} for row in lecteur]
    return colonnes, lignes


def _lire_xlsx(path: Path):
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError(
            "Le module openpyxl est requis pour lire un fichier Excel. "
            "Il est en général fourni avec QGIS ; sinon installer python3-openpyxl."
        ) from exc

    classeur = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        feuille = classeur.active
        lignes_brutes = list(feuille.iter_rows(values_only=True))
    finally:
        classeur.close()

    if not lignes_brutes:
        return [], []

    entetes = list(lignes_brutes[0] or [])
    while entetes and valeur_texte(entetes[-1]) == "":
        entetes.pop()
    colonnes = [valeur_texte(c) or f"colonne_{i+1}" for i, c in enumerate(entetes)]
    lignes = []
    for brute in lignes_brutes[1:]:
        if brute is None or all(v is None or str(v).strip() == "" for v in brute):
            continue
        ligne = {}
        for i, col in enumerate(colonnes):
            ligne[col] = valeur_texte(brute[i] if i < len(brute) else "")
        lignes.append(ligne)
    return colonnes, lignes
