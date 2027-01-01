from .core.sql_guard import (
    identifiant_sur,
    qualifier,
    requete_lecture_seule,
    sql_creation_resultats,
    sql_upsert_resultat,
    valeurs_resultat,
)


class ConnexionPostgis:
    def __init__(self, config):
        self.config = config
        self._conn = None

    def connecter(self):
        try:
            import psycopg2
        except ImportError as exc:
            raise RuntimeError(
                "psycopg2 est requis pour lire et écrire PostGIS. "
                "Il est fourni avec QGIS dans la plupart des installations."
            ) from exc
        c = self.config.get("connexion") or {}
        self._conn = psycopg2.connect(
            host=c.get("hote") or "",
            port=int(c.get("port") or 5432),
            dbname=c.get("base") or "",
            user=c.get("utilisateur") or "",
            password=c.get("mot_de_passe") or "",
        )
        self._conn.autocommit = False
        return self

    def fermer(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _curseur(self):
        if self._conn is None:
            self.connecter()
        return self._conn.cursor()

    def lire_requete(self, sql):
        texte = requete_lecture_seule(sql)
        cur = self._curseur()
        cur.execute(texte)
        colonnes = [d[0] for d in cur.description]
        lignes = [dict(zip(colonnes, row)) for row in cur.fetchall()]
        self._conn.rollback()
        return colonnes, [_normaliser_ligne(l) for l in lignes]

    def lire_table(self, table, schema=None):
        schema = schema if schema is not None else (self.config.get("connexion") or {}).get("schema") or ""
        cible = qualifier(schema, table)
        return self.lire_requete(f"SELECT * FROM {cible}")

    def lire_points(self, table, col_geom, schema=None):
        schema = schema if schema is not None else (self.config.get("connexion") or {}).get("schema") or ""
        cible = qualifier(schema, table)
        geom = identifiant_sur(col_geom)
        sql = (
            f"SELECT *, ST_X(ST_Transform({geom}, 4326)) AS lon, "
            f"ST_Y(ST_Transform({geom}, 4326)) AS lat FROM {cible}"
        )
        return self.lire_requete(sql)

    def creer_table_resultats(self):
        schema, table = self._cible_resultats()
        cur = self._curseur()
        cur.execute(sql_creation_resultats(schema, table))
        self._conn.commit()

    def ecrire_resultats(self, magasins):
        schema, table = self._cible_resultats()
        sql = sql_upsert_resultat(schema, table)
        cur = self._curseur()
        for magasin in magasins:
            cur.execute(sql, valeurs_resultat(magasin))
        self._conn.commit()
        return len(magasins)

    def _cible_resultats(self):
        tables = self.config.get("tables") or {}
        table = (tables.get("resultats") or "").strip()
        if not table:
            raise ValueError("Le nom de la table de résultats n'est pas configuré.")
        schema = (self.config.get("connexion") or {}).get("schema") or ""
        identifiant_sur(table)
        if schema:
            identifiant_sur(schema)
        return schema, table


def _normaliser_ligne(ligne):
    propre = {}
    for cle, valeur in ligne.items():
        if hasattr(valeur, "isoformat"):
            propre[cle] = valeur.isoformat()
        else:
            propre[cle] = valeur
    return propre
