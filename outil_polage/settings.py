import json
from copy import deepcopy
from pathlib import Path


RACINE = Path(__file__).resolve().parent.parent
EXEMPLE = RACINE / "config" / "connexion.example.json"
SEUILS = RACINE / "config" / "seuils.json"


def config_vide():
    if EXEMPLE.exists():
        data = json.loads(EXEMPLE.read_text(encoding="utf-8"))
        data.pop("commentaire", None)
        return data
    return {
        "connexion": {
            "hote": "",
            "port": 5432,
            "base": "",
            "utilisateur": "",
            "mot_de_passe": "",
            "schema": "",
        },
        "tables": {"enseigne": "", "codata": "", "poles": "", "resultats": ""},
        "colonnes_enseigne": {"id_enseigne": "id_enseigne", "nom_enseigne": "nom_enseigne"},
        "colonnes_codata": {},
        "colonnes_poles": {},
        "geocodage": {
            "utiliser_ban": True,
            "utiliser_osm": True,
            "url_ban": "https://api-adresse.data.gouv.fr/search/",
            "url_nominatim": "https://nominatim.openstreetmap.org/search",
            "user_agent": "OutilPolageQGIS/0.1 (usage interne; contact a renseigner)",
        },
    }


def charger_config_locale(chemin=None):
    config = config_vide()
    if chemin and Path(chemin).exists():
        local = json.loads(Path(chemin).read_text(encoding="utf-8"))
        _fusionner(config, local)
    return config


def _fusionner(base, extra):
    for cle, valeur in extra.items():
        if isinstance(valeur, dict) and isinstance(base.get(cle), dict):
            _fusionner(base[cle], valeur)
        else:
            base[cle] = deepcopy(valeur)


def tables_manquantes(config):
    manquantes = []
    tables = config.get("tables") or {}
    for nom in ("enseigne", "codata", "poles", "resultats"):
        if not (tables.get(nom) or "").strip():
            manquantes.append(nom)
    connexion = config.get("connexion") or {}
    for nom in ("hote", "base", "utilisateur"):
        if not str(connexion.get(nom) or "").strip():
            manquantes.append(f"connexion.{nom}")
    return manquantes
