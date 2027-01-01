from qgis.core import (
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant


NOM_COUCHE_SOURCE = "Polage — magasins source"


def _champ(nom, type_):
    return QgsField(nom, type_)


def couche_magasins(magasins):
    couche = QgsVectorLayer("Point?crs=EPSG:4326", NOM_COUCHE_SOURCE, "memory")
    provider = couche.dataProvider()
    provider.addAttributes(
        [
            _champ("id_source", QVariant.String),
            _champ("nom_magasin", QVariant.String),
            _champ("id_pole", QVariant.String),
            _champ("id_ss_pole", QVariant.String),
            _champ("score", QVariant.Int),
            _champ("statut_relecture", QVariant.String),
            _champ("point_corrige", QVariant.Bool),
        ]
    )
    couche.updateFields()
    feats = []
    for magasin in magasins:
        if not magasin.a_un_point():
            continue
        feat = QgsFeature(couche.fields())
        feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(magasin.lon, magasin.lat)))
        feat.setAttributes(
            [
                magasin.id_source,
                magasin.nom_magasin,
                magasin.id_pole or "",
                magasin.id_ss_pole or "",
                magasin.score if magasin.score is not None else None,
                magasin.statut_relecture,
                magasin.point_corrige,
            ]
        )
        feats.append(feat)
    provider.addFeatures(feats)
    couche.updateExtents()
    return couche


def remplacer_couche_source(magasins):
    projet = QgsProject.instance()
    for couche in projet.mapLayersByName(NOM_COUCHE_SOURCE):
        projet.removeMapLayer(couche.id())
    couche = couche_magasins(magasins)
    projet.addMapLayer(couche)
    return couche


def charger_couche_postgis(config, table, geom, nom):
    from qgis.core import QgsDataSourceUri

    c = config.get("connexion") or {}
    uri = QgsDataSourceUri()
    uri.setConnection(
        c.get("hote") or "",
        str(c.get("port") or 5432),
        c.get("base") or "",
        c.get("utilisateur") or "",
        c.get("mot_de_passe") or "",
    )
    uri.setDataSource(c.get("schema") or "public", table, geom)
    couche = QgsVectorLayer(uri.uri(False), nom, "postgres")
    if couche.isValid():
        QgsProject.instance().addMapLayer(couche)
    return couche
