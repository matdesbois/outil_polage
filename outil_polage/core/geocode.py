import json
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .models import ResultatGeocodage
from .normalize import normaliser


class CacheGeocodage:
    def __init__(self, chemin):
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.chemin))
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cache (
                cle TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                cree_le REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    def lire(self, cle):
        row = self._conn.execute(
            "SELECT payload FROM cache WHERE cle = ?", (cle,)
        ).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        return ResultatGeocodage(**data)

    def ecrire(self, cle, resultat: ResultatGeocodage):
        payload = json.dumps(
            {
                "lon": resultat.lon,
                "lat": resultat.lat,
                "source": resultat.source,
                "precision": resultat.precision,
                "libelle": resultat.libelle,
                "score_brut": resultat.score_brut,
                "erreur": resultat.erreur,
            },
            ensure_ascii=False,
        )
        self._conn.execute(
            "INSERT OR REPLACE INTO cache (cle, payload, cree_le) VALUES (?, ?, ?)",
            (cle, payload, time.time()),
        )
        self._conn.commit()

    def fermer(self):
        self._conn.close()


class LimiteurDebit:
    def __init__(self, pause_s):
        self.pause_s = float(pause_s)
        self._dernier = 0.0

    def attendre(self, pause_event=None, stop_event=None):
        while True:
            if stop_event is not None and stop_event.is_set():
                return False
            if pause_event is not None and pause_event.is_set():
                time.sleep(0.1)
                continue
            reste = self.pause_s - (time.time() - self._dernier)
            if reste > 0:
                time.sleep(min(reste, 0.1))
                continue
            self._dernier = time.time()
            return True


def _http_json(url, user_agent, timeout=20):
    requete = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        return json.loads(reponse.read().decode("utf-8"))


def _precision_ban(props):
    kind = (props.get("type") or props.get("_type") or "").lower()
    mapping = {
        "housenumber": "numero",
        "street": "rue",
        "locality": "lieu-dit",
        "municipality": "commune",
    }
    return mapping.get(kind, kind or "inconnue")


def geocoder_ban(adresse, url_ban, user_agent, score_min=0.4, http_get=None):
    params = urllib.parse.urlencode({"q": adresse, "limit": 1})
    url = url_ban.rstrip("?") + ("&" if "?" in url_ban else "?") + params
    getter = http_get or _http_json
    try:
        data = getter(url, user_agent)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        return ResultatGeocodage(None, None, "BAN", "", erreur=str(exc))
    features = data.get("features") or []
    if not features:
        return ResultatGeocodage(None, None, "BAN", "", erreur="aucun résultat BAN")
    feat = features[0]
    props = feat.get("properties") or {}
    coords = (feat.get("geometry") or {}).get("coordinates") or [None, None]
    score = props.get("score")
    if score is not None and float(score) < float(score_min):
        return ResultatGeocodage(
            None,
            None,
            "BAN",
            _precision_ban(props),
            libelle=props.get("label") or "",
            score_brut=float(score),
            erreur="score BAN trop faible",
        )
    lon, lat = coords[0], coords[1]
    if lon is None or lat is None:
        return ResultatGeocodage(None, None, "BAN", "", erreur="coordonnées BAN absentes")
    return ResultatGeocodage(
        float(lon),
        float(lat),
        "BAN",
        _precision_ban(props),
        libelle=props.get("label") or "",
        score_brut=float(score) if score is not None else None,
    )


def _precision_nominatim(item):
    kind = (item.get("type") or item.get("class") or "").lower()
    if kind in {"house", "building", "shop", "yes"}:
        return "numero"
    if kind in {"residential", "road", "street"}:
        return "rue"
    if kind in {"suburb", "neighbourhood", "quarter"}:
        return "quartier"
    if kind in {"city", "town", "village", "municipality"}:
        return "commune"
    return kind or "inconnue"


def geocoder_nominatim(adresse, url_nominatim, user_agent, http_get=None):
    params = urllib.parse.urlencode(
        {
            "q": adresse,
            "format": "jsonv2",
            "addressdetails": 0,
            "limit": 1,
            "countrycodes": "fr,gp,mq,gf,re,yt",
        }
    )
    url = url_nominatim.rstrip("?") + ("&" if "?" in url_nominatim else "?") + params
    getter = http_get or _http_json
    try:
        data = getter(url, user_agent)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        return ResultatGeocodage(None, None, "OSM", "", erreur=str(exc))
    if not data:
        return ResultatGeocodage(None, None, "OSM", "", erreur="aucun résultat OSM")
    item = data[0]
    try:
        lon = float(item["lon"])
        lat = float(item["lat"])
    except (KeyError, TypeError, ValueError):
        return ResultatGeocodage(None, None, "OSM", "", erreur="coordonnées OSM absentes")
    importance = item.get("importance")
    return ResultatGeocodage(
        lon,
        lat,
        "OSM",
        _precision_nominatim(item),
        libelle=item.get("display_name") or "",
        score_brut=float(importance) if importance is not None else None,
    )


def cle_cache(source, requete):
    return f"{source}|{normaliser(requete)}"


def construire_requete(magasin) -> str:
    morceaux = [magasin.nom_enseigne, magasin.nom_magasin, magasin.adresse]
    return ", ".join(m for m in morceaux if m)


class MoteurGeocodage:
    def __init__(self, config, seuils, cache: CacheGeocodage, http_get=None):
        geo = config.get("geocodage") or {}
        self.utiliser_ban = bool(geo.get("utiliser_ban", True))
        self.utiliser_osm = bool(geo.get("utiliser_osm", True))
        self.url_ban = geo.get("url_ban") or "https://api-adresse.data.gouv.fr/search/"
        self.url_nominatim = geo.get("url_nominatim") or (
            "https://nominatim.openstreetmap.org/search"
        )
        self.user_agent = geo.get("user_agent") or "OutilPolageQGIS/0.1"
        self.seuils = seuils
        self.cache = cache
        self.http_get = http_get
        self.limiteur_ban = LimiteurDebit(seuils.get("ban_pause_s", 0.05))
        self.limiteur_osm = LimiteurDebit(seuils.get("nominatim_pause_s", 1.1))

    def geocoder_magasin(self, magasin, pause_event=None, stop_event=None):
        if magasin.point_corrige and magasin.a_un_point():
            return ResultatGeocodage(
                magasin.lon,
                magasin.lat,
                magasin.source_geocodage or "manuel",
                magasin.precision_geocodage or "manuel",
            )
        requete = construire_requete(magasin)
        if not requete:
            return ResultatGeocodage(None, None, "", "", erreur="adresse vide")

        if self.utiliser_ban:
            resultat = self._via_cache_ou_reseau(
                "BAN",
                requete,
                lambda: geocoder_ban(
                    requete,
                    self.url_ban,
                    self.user_agent,
                    self.seuils.get("ban_score_min", 0.4),
                    self.http_get,
                ),
                self.limiteur_ban,
                pause_event,
                stop_event,
            )
            if resultat and resultat.ok:
                return resultat

        if self.utiliser_osm:
            resultat = self._via_cache_ou_reseau(
                "OSM",
                requete,
                lambda: geocoder_nominatim(
                    requete, self.url_nominatim, self.user_agent, self.http_get
                ),
                self.limiteur_osm,
                pause_event,
                stop_event,
            )
            if resultat:
                return resultat

        return ResultatGeocodage(None, None, "", "", erreur="géocodage impossible")

    def _via_cache_ou_reseau(
        self, source, requete, appel, limiteur, pause_event, stop_event
    ):
        cle = cle_cache(source, requete)
        cached = self.cache.lire(cle)
        if cached is not None:
            return cached
        if not limiteur.attendre(pause_event, stop_event):
            return ResultatGeocodage(None, None, source, "", erreur="interrompu")
        resultat = appel()
        if resultat.erreur != "interrompu":
            self.cache.ecrire(cle, resultat)
        return resultat


def appliquer_geocodage(magasin, resultat: ResultatGeocodage):
    if magasin.point_corrige:
        return
    if resultat.ok:
        magasin.lon = resultat.lon
        magasin.lat = resultat.lat
        magasin.source_geocodage = resultat.source
        magasin.precision_geocodage = resultat.precision
    else:
        magasin.source_geocodage = resultat.source
        magasin.precision_geocodage = resultat.precision or "echec"
        if resultat.erreur:
            magasin.alertes.append(resultat.erreur)


def corriger_point(magasin, lon, lat):
    magasin.lon = float(lon)
    magasin.lat = float(lat)
    magasin.point_corrige = True
    magasin.source_geocodage = "manuel"
    magasin.precision_geocodage = "manuel"
