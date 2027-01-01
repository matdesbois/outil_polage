from dataclasses import dataclass, field, asdict
from typing import Any, Optional


CHAMPS_SOURCE = ("id_source", "nom_magasin", "adresse", "nom_enseigne")

STATUTS_RELECTURE = (
    "propose",
    "a_revoir",
    "valide",
    "corrige",
    "rejete",
    "echec",
)


@dataclass
class Magasin:
    source: str
    id_source: str
    nom_magasin: str = ""
    adresse: str = ""
    nom_enseigne: str = ""
    id_enseigne: Optional[str] = None
    lon: Optional[float] = None
    lat: Optional[float] = None
    source_geocodage: str = ""
    precision_geocodage: str = ""
    point_corrige: bool = False
    id_codata: Optional[str] = None
    id_pole: Optional[str] = None
    id_ss_pole: Optional[str] = None
    type_pole: str = ""
    type_ss_pole: str = ""
    origine_rapprochement: str = ""
    conflit: str = ""
    score: Optional[int] = None
    motif_score: str = ""
    statut_relecture: str = "propose"
    alertes: list = field(default_factory=list)

    def a_un_point(self) -> bool:
        return self.lon is not None and self.lat is not None

    def livrable_complet(self) -> bool:
        return bool(self.id_pole) and bool(self.id_ss_pole)

    def vers_dict(self) -> dict:
        data = asdict(self)
        data.pop("alertes", None)
        return data


@dataclass
class Enseigne:
    id_enseigne: str
    nom_enseigne: str


@dataclass
class PointCodata:
    id_codata: str
    lon: float
    lat: float
    id_enseigne: str = ""
    nom_magasin: str = ""
    adresse: str = ""
    id_pole: str = ""
    id_ss_pole: str = ""


@dataclass
class PointPole:
    id_pole: str
    id_ss_pole: str
    lon: float
    lat: float
    nom_pole: str = ""
    nom_ss_pole: str = ""
    type_pole: str = ""
    type_ss_pole: str = ""


@dataclass
class ResultatGeocodage:
    lon: Optional[float]
    lat: Optional[float]
    source: str
    precision: str
    libelle: str = ""
    score_brut: Optional[float] = None
    erreur: str = ""

    @property
    def ok(self) -> bool:
        return self.lon is not None and self.lat is not None and not self.erreur


def valeur_texte(valeur: Any) -> str:
    if valeur is None:
        return ""
    return str(valeur).strip()
