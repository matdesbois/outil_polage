from .models import Enseigne, Magasin
from .normalize import normaliser, similarite


def indexer_enseignes(enseignes):
    index = {}
    for enseigne in enseignes:
        cle = normaliser(enseigne.nom_enseigne)
        if cle:
            index.setdefault(cle, enseigne)
    return index


def rapprocher_enseigne(magasin: Magasin, index, enseignes=None, seuil=0.92):
    nom = normaliser(magasin.nom_enseigne)
    if not nom:
        magasin.id_enseigne = None
        magasin.alertes.append("enseigne absente")
        return None
    if nom in index:
        magasin.id_enseigne = index[nom].id_enseigne
        return index[nom]

    meilleur = None
    meilleur_score = 0.0
    catalogue = enseignes if enseignes is not None else list(index.values())
    for enseigne in catalogue:
        score = similarite(magasin.nom_enseigne, enseigne.nom_enseigne)
        if score > meilleur_score:
            meilleur_score = score
            meilleur = enseigne
    if meilleur and meilleur_score >= seuil:
        magasin.id_enseigne = meilleur.id_enseigne
        return meilleur

    magasin.id_enseigne = None
    magasin.alertes.append("enseigne absente de la table")
    return None


def charger_enseignes(lignes, col_id="id_enseigne", col_nom="nom_enseigne"):
    resultat = []
    for ligne in lignes:
        ident = str(ligne.get(col_id) or "").strip()
        nom = str(ligne.get(col_nom) or "").strip()
        if ident and nom:
            resultat.append(Enseigne(id_enseigne=ident, nom_enseigne=nom))
    return resultat
