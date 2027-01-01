import math
import re
import unicodedata


_ESPACES = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

MOTS_PERIPHERIE = (
    "centre commercial",
    "c commercial",
    "ccial",
    "cc ",
    "galerie",
    "retail park",
    "retail-park",
    "zac",
    "zone commerciale",
    "pac ",
    "parc d activite",
    "parc commercial",
)

MOTS_CENTRE_VILLE = (
    "centre ville",
    "centre-ville",
    "hyper centre",
    "hypercentre",
    "rue ",
    "avenue ",
    "boulevard ",
    "place ",
)

MOTS_SOUS_POLE = {
    "galerie": ("galerie", "centre commercial", "ccial"),
    "retail-park": ("retail park", "retail-park", "parc commercial"),
    "pac": (" pac", "parc d activite", "zone d activite", "zac"),
    "rue": ("rue ", "avenue ", "boulevard ", "place ", "centre ville", "centre-ville"),
}


def sans_accents(texte: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texte or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normaliser(texte: str) -> str:
    base = sans_accents(texte or "").lower()
    base = _NON_ALNUM.sub(" ", base)
    return _ESPACES.sub(" ", base).strip()


def jetons(texte: str) -> set:
    return {j for j in normaliser(texte).split(" ") if j}


def similarite(a: str, b: str) -> float:
    na, nb = normaliser(a), normaliser(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.85
    ja, jb = jetons(a), jetons(b)
    if not ja or not jb:
        return 0.0
    inter = len(ja & jb)
    union = len(ja | jb)
    return inter / union if union else 0.0


def contient_motif(texte: str, motifs) -> bool:
    n = " " + normaliser(texte) + " "
    for motif in motifs:
        if normaliser(motif) and normaliser(motif) in n:
            return True
    return False


def type_pole_suggere(nom_magasin: str, adresse: str) -> str:
    texte = f"{nom_magasin} {adresse}"
    peri = contient_motif(texte, MOTS_PERIPHERIE)
    ville = contient_motif(texte, MOTS_CENTRE_VILLE)
    if peri and not ville:
        return "Périphérie"
    if ville and not peri:
        return "Centre-ville"
    if peri:
        return "Périphérie"
    return ""


def type_ss_pole_suggere(nom_magasin: str, adresse: str) -> str:
    texte = f"{nom_magasin} {adresse}"
    for type_ss, motifs in MOTS_SOUS_POLE.items():
        if contient_motif(texte, motifs):
            return type_ss
    return ""


def distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    rayon = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * rayon * math.asin(min(1.0, math.sqrt(a)))


def dans_france_ou_dom(lon: float, lat: float) -> bool:
    if 41.0 <= lat <= 51.5 and -5.5 <= lon <= 10.0:
        return True
    # Antilles, Guyane, Réunion, Mayotte (boîtes larges)
    boites = (
        (-61.9, 15.8, -60.9, 16.6),
        (-61.3, 14.3, -60.7, 14.9),
        (-54.7, 2.0, -51.5, 5.9),
        (55.2, -21.5, 55.9, -20.8),
        (45.0, -13.1, 45.4, -12.6),
    )
    for xmin, ymin, xmax, ymax in boites:
        if xmin <= lon <= xmax and ymin <= lat <= ymax:
            return True
    return False
