from .models import Magasin
from .normalize import dans_france_ou_dom
from .thresholds import palier_score


PRECISION_POINTS = {
    "manuel": 25,
    "numero": 25,
    "rue": 18,
    "lieu-dit": 12,
    "quartier": 10,
    "commune": 6,
    "inconnue": 8,
    "echec": 0,
}


def noter_magasin(magasin: Magasin, seuils) -> Magasin:
    motifs = []
    score = 0

    if magasin.id_enseigne:
        score += 15
        motifs.append("enseigne reconnue")
    else:
        motifs.append("enseigne non reconnue")

    precision = magasin.precision_geocodage or "echec"
    pts_geo = PRECISION_POINTS.get(precision, 8 if magasin.a_un_point() else 0)
    score += pts_geo
    if magasin.point_corrige:
        motifs.append("point corrigé à la main")
    elif magasin.a_un_point():
        motifs.append(f"géocodage {magasin.source_geocodage or '?'} ({precision})")
    else:
        motifs.append("pas de point")

    if magasin.a_un_point() and not dans_france_ou_dom(magasin.lon, magasin.lat):
        score = min(score, 20)
        motifs.append("point hors France + DOM")

    if magasin.origine_rapprochement == "codata" and magasin.id_codata:
        score += 30
        motifs.append("rattachement hérité de Codata")
    elif magasin.origine_rapprochement == "nom_adresse":
        score += 15
        motifs.append("rattachement par nom, adresse et points")
    else:
        motifs.append("aucun rapprochement")

    if magasin.livrable_complet():
        score += 20
        motifs.append("id_pole et id_ss_pole renseignés")
    else:
        motifs.append("livrable incomplet")
        score = min(score, seuils["score_a_revoir"] - 1)

    if magasin.type_pole:
        score += 5
    if magasin.conflit:
        score = max(0, score - 20)
        motifs.append(magasin.conflit)

    if magasin.alertes:
        score = max(0, score - 5)

    score = max(0, min(100, int(round(score))))
    magasin.score = score
    magasin.motif_score = " ; ".join(motifs)
    palier = palier_score(score, seuils)
    if magasin.statut_relecture in {"valide", "corrige", "rejete"}:
        return magasin
    if not magasin.livrable_complet() or palier == "echec":
        magasin.statut_relecture = "echec"
    elif palier == "a_revoir" or magasin.conflit:
        magasin.statut_relecture = "a_revoir"
    else:
        magasin.statut_relecture = "propose"
    return magasin


def noter_lot(magasins, seuils):
    for magasin in magasins:
        noter_magasin(magasin, seuils)
    return magasins
