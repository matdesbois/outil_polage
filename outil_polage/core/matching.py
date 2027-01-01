from .models import Magasin, PointCodata, PointPole
from .normalize import (
    distance_m,
    similarite,
    type_pole_suggere,
    type_ss_pole_suggere,
)


def _codata_compatibles(magasin: Magasin, points):
    if magasin.id_enseigne:
        memes = [p for p in points if p.id_enseigne and p.id_enseigne == magasin.id_enseigne]
        if memes:
            return memes
    return list(points)


def candidats_codata(magasin: Magasin, points, seuils):
    if not magasin.a_un_point():
        return []
    rayon = float(seuils["distance_codata_m"])
    classes = []
    for point in _codata_compatibles(magasin, points):
        dist = distance_m(magasin.lon, magasin.lat, point.lon, point.lat)
        if dist > rayon:
            continue
        sim_nom = similarite(magasin.nom_magasin, point.nom_magasin)
        sim_adr = similarite(magasin.adresse, point.adresse)
        classes.append(
            {
                "point": point,
                "distance_m": dist,
                "similarite_nom": sim_nom,
                "similarite_adresse": sim_adr,
                "score_local": (1.0 - min(dist / rayon, 1.0)) * 0.6
                + sim_nom * 0.25
                + sim_adr * 0.15,
            }
        )
    classes.sort(key=lambda c: (-c["score_local"], c["distance_m"]))
    return classes


def candidats_poles(magasin: Magasin, poles, seuils, type_pole="", type_ss_pole=""):
    if not magasin.a_un_point():
        return []
    rayon = float(seuils["distance_pole_m"])
    texte = f"{magasin.nom_magasin} {magasin.adresse}"
    classes = []
    for pole in poles:
        if not pole.id_ss_pole:
            continue
        dist = distance_m(magasin.lon, magasin.lat, pole.lon, pole.lat)
        if dist > rayon:
            continue
        sim_nom = max(
            similarite(texte, pole.nom_ss_pole),
            similarite(texte, pole.nom_pole),
        )
        bonus_type = 0.0
        if type_pole and pole.type_pole and pole.type_pole.lower() == type_pole.lower():
            bonus_type += 0.15
        if (
            type_ss_pole
            and pole.type_ss_pole
            and pole.type_ss_pole.lower() == type_ss_pole.lower()
        ):
            bonus_type += 0.1
        classes.append(
            {
                "point": pole,
                "distance_m": dist,
                "similarite_nom": sim_nom,
                "score_local": (1.0 - min(dist / rayon, 1.0)) * 0.55
                + sim_nom * 0.3
                + bonus_type,
            }
        )
    classes.sort(key=lambda c: (-c["score_local"], c["distance_m"]))
    return classes


def _appliquer_pole(magasin: Magasin, pole: PointPole):
    magasin.id_pole = pole.id_pole
    magasin.id_ss_pole = pole.id_ss_pole
    magasin.type_pole = pole.type_pole
    magasin.type_ss_pole = pole.type_ss_pole


def _pole_par_ids(poles, id_pole, id_ss_pole):
    for pole in poles:
        if pole.id_pole == id_pole and pole.id_ss_pole == id_ss_pole:
            return pole
    for pole in poles:
        if id_ss_pole and pole.id_ss_pole == id_ss_pole:
            return pole
    return None


def rapprocher_magasin(magasin: Magasin, points_codata, poles, seuils):
    magasin.id_codata = None
    magasin.id_pole = None
    magasin.id_ss_pole = None
    magasin.type_pole = ""
    magasin.type_ss_pole = ""
    magasin.origine_rapprochement = ""
    magasin.conflit = ""

    if not magasin.a_un_point():
        magasin.origine_rapprochement = "sans_point"
        magasin.statut_relecture = "echec"
        return magasin

    type_p = type_pole_suggere(magasin.nom_magasin, magasin.adresse)
    type_ss = type_ss_pole_suggere(magasin.nom_magasin, magasin.adresse)
    proches_codata = candidats_codata(magasin, points_codata, seuils)
    proches_poles = candidats_poles(magasin, poles, seuils, type_p, type_ss)

    meilleur_codata = proches_codata[0] if proches_codata else None
    if meilleur_codata:
        point = meilleur_codata["point"]
        magasin.id_codata = point.id_codata
        pole_herite = None
        if point.id_pole and point.id_ss_pole:
            pole_herite = _pole_par_ids(poles, point.id_pole, point.id_ss_pole)
            magasin.id_pole = point.id_pole
            magasin.id_ss_pole = point.id_ss_pole
            if pole_herite:
                magasin.type_pole = pole_herite.type_pole
                magasin.type_ss_pole = pole_herite.type_ss_pole
        if not magasin.id_ss_pole:
            # Codata sans rattachement : on descend au sous-pôle via le point Codata.
            fantome = Magasin(
                source=magasin.source,
                id_source=magasin.id_source,
                nom_magasin=magasin.nom_magasin or point.nom_magasin,
                adresse=magasin.adresse or point.adresse,
                lon=point.lon,
                lat=point.lat,
            )
            via_codata = candidats_poles(fantome, poles, seuils, type_p, type_ss)
            if via_codata:
                _appliquer_pole(magasin, via_codata[0]["point"])
        magasin.origine_rapprochement = "codata"

        if proches_poles:
            autre = proches_poles[0]["point"]
            if (
                magasin.id_ss_pole
                and autre.id_ss_pole
                and autre.id_ss_pole != magasin.id_ss_pole
                and proches_poles[0]["distance_m"]
                <= float(seuils["distance_codata_conflit_m"])
            ):
                magasin.conflit = (
                    "Codata retenu malgré un sous-pôle plus proche à vol d'oiseau"
                )
        return magasin

    if proches_poles:
        _appliquer_pole(magasin, proches_poles[0]["point"])
        magasin.origine_rapprochement = "nom_adresse"
        if type_p and magasin.type_pole and type_p != magasin.type_pole:
            magasin.conflit = "type de pôle suggéré par le nom/adresse différent du point retenu"
        return magasin

    magasin.origine_rapprochement = "aucun"
    magasin.statut_relecture = "echec"
    return magasin


def rapprocher_lot(magasins, points_codata, poles, seuils):
    for magasin in magasins:
        rapprocher_magasin(magasin, points_codata, poles, seuils)
    _alerter_codata_partage(magasins)
    return magasins


def _alerter_codata_partage(magasins):
    vus = {}
    for magasin in magasins:
        if not magasin.id_codata:
            continue
        vus.setdefault(magasin.id_codata, []).append(magasin)
    for ident, groupe in vus.items():
        if len(groupe) < 2:
            continue
        for magasin in groupe:
            magasin.conflit = (
                (magasin.conflit + " ; ") if magasin.conflit else ""
            ) + f"Codata {ident} proposé pour plusieurs lignes"
            if magasin.statut_relecture == "propose":
                magasin.statut_relecture = "a_revoir"


def charger_codata(lignes, colonnes):
    points = []
    for ligne in lignes:
        lon, lat = _lon_lat(ligne, colonnes)
        ident = str(ligne.get(colonnes.get("id_codata", "id_codata")) or "").strip()
        if not ident or lon is None:
            continue
        points.append(
            PointCodata(
                id_codata=ident,
                lon=lon,
                lat=lat,
                id_enseigne=str(ligne.get(colonnes.get("id_enseigne", "id_enseigne")) or "").strip(),
                nom_magasin=str(ligne.get(colonnes.get("nom_magasin", "nom_magasin")) or "").strip(),
                adresse=str(ligne.get(colonnes.get("adresse", "adresse")) or "").strip(),
                id_pole=str(ligne.get(colonnes.get("id_pole", "id_pole")) or "").strip(),
                id_ss_pole=str(ligne.get(colonnes.get("id_ss_pole", "id_ss_pole")) or "").strip(),
            )
        )
    return points


def charger_poles(lignes, colonnes):
    poles = []
    for ligne in lignes:
        lon, lat = _lon_lat(ligne, colonnes)
        id_pole = str(ligne.get(colonnes.get("id_pole", "id_pole")) or "").strip()
        id_ss = str(ligne.get(colonnes.get("id_ss_pole", "id_ss_pole")) or "").strip()
        if not id_pole or not id_ss or lon is None:
            continue
        poles.append(
            PointPole(
                id_pole=id_pole,
                id_ss_pole=id_ss,
                lon=lon,
                lat=lat,
                nom_pole=str(ligne.get(colonnes.get("nom_pole", "nom_pole")) or "").strip(),
                nom_ss_pole=str(ligne.get(colonnes.get("nom_ss_pole", "nom_ss_pole")) or "").strip(),
                type_pole=str(ligne.get(colonnes.get("type_pole", "type_pole")) or "").strip(),
                type_ss_pole=str(ligne.get(colonnes.get("type_ss_pole", "type_ss_pole")) or "").strip(),
            )
        )
    return poles


def _lon_lat(ligne, colonnes):
    if ligne.get("lon") not in (None, "") and ligne.get("lat") not in (None, ""):
        return float(ligne["lon"]), float(ligne["lat"])
    geom = ligne.get(colonnes.get("geom", "geom"))
    if isinstance(geom, (tuple, list)) and len(geom) >= 2:
        return float(geom[0]), float(geom[1])
    return None, None
