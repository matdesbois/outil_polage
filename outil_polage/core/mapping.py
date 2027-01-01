from .models import CHAMPS_SOURCE, Magasin, valeur_texte
from .normalize import normaliser


ALIAS = {
    "id_source": (
        "id_source",
        "id",
        "identifiant",
        "code",
        "code_magasin",
        "id_magasin",
        "magasin_id",
    ),
    "nom_magasin": (
        "nom_magasin",
        "nom",
        "magasin",
        "libelle",
        "nom_mag",
        "store_name",
    ),
    "adresse": (
        "adresse",
        "adresse_complete",
        "address",
        "adr",
        "voie",
        "adresse_magasin",
    ),
    "nom_enseigne": (
        "nom_enseigne",
        "enseigne",
        "brand",
        "nom_brand",
        "libelle_enseigne",
    ),
}


def proposer_mapping(colonnes):
    mapping = {}
    normalisees = {normaliser(c): c for c in colonnes}
    for champ, alias in ALIAS.items():
        choisi = ""
        for nom in alias:
            if nom in normalisees:
                choisi = normalisees[nom]
                break
            for col_n, col in normalisees.items():
                if nom in col_n or col_n in nom:
                    choisi = col
                    break
            if choisi:
                break
        mapping[champ] = choisi
    return mapping


def mapping_complet(mapping) -> bool:
    return all(mapping.get(champ) for champ in CHAMPS_SOURCE)


def appliquer_mapping(lignes, mapping, source: str):
    magasins = []
    for ligne in lignes:
        magasins.append(
            Magasin(
                source=source,
                id_source=valeur_texte(ligne.get(mapping.get("id_source"))),
                nom_magasin=valeur_texte(ligne.get(mapping.get("nom_magasin"))),
                adresse=valeur_texte(ligne.get(mapping.get("adresse"))),
                nom_enseigne=valeur_texte(ligne.get(mapping.get("nom_enseigne"))),
            )
        )
    return magasins


def controler_import(magasins):
    alertes = []
    vus = {}
    for i, magasin in enumerate(magasins, start=1):
        locales = []
        if not magasin.id_source:
            locales.append("identifiant manquant")
        if not magasin.adresse:
            locales.append("adresse manquante")
        if not magasin.nom_enseigne:
            locales.append("nom d'enseigne manquant")
        if not magasin.nom_magasin:
            locales.append("nom de magasin manquant")
        cle = magasin.id_source
        if cle:
            if cle in vus:
                locales.append(f"identifiant déjà vu ligne {vus[cle]}")
            else:
                vus[cle] = i
        for message in locales:
            if message not in magasin.alertes:
                magasin.alertes.append(message)
        if magasin.alertes:
            alertes.append(
                {"ligne": i, "id_source": magasin.id_source, "alertes": list(magasin.alertes)}
            )
    return alertes
