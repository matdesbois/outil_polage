import json
from copy import deepcopy
from pathlib import Path


DEFAUTS = {
    "distance_codata_m": 150,
    "distance_pole_m": 400,
    "distance_codata_conflit_m": 80,
    "similarite_nom_min": 0.55,
    "score_certain": 80,
    "score_probable": 60,
    "score_a_revoir": 40,
    "nominatim_pause_s": 1.1,
    "ban_pause_s": 0.05,
    "ban_score_min": 0.4,
}


def charger_seuils(chemin=None):
    seuils = deepcopy(DEFAUTS)
    if chemin:
        path = Path(chemin)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            for cle, valeur in data.items():
                if cle in seuils:
                    seuils[cle] = valeur
    return seuils


def palier_score(score, seuils) -> str:
    if score is None:
        return "echec"
    if score >= seuils["score_certain"]:
        return "certain"
    if score >= seuils["score_probable"]:
        return "probable"
    if score >= seuils["score_a_revoir"]:
        return "a_revoir"
    return "echec"
