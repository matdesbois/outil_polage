import re

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_INTERDIT = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|execute|call|merge)\b",
    re.IGNORECASE,
)


def identifiant_sur(nom: str) -> str:
    if not nom or not _IDENT.match(nom):
        raise ValueError(f"Identifiant SQL refusé : {nom!r}")
    return nom


def qualifier(schema: str, table: str) -> str:
    table_ok = identifiant_sur(table)
    if schema:
        return f"{identifiant_sur(schema)}.{table_ok}"
    return table_ok


def requete_lecture_seule(sql: str) -> str:
    texte = (sql or "").strip().rstrip(";")
    if not texte:
        raise ValueError("Requête vide.")
    if ";" in texte:
        raise ValueError("Une seule requête SELECT est autorisée.")
    debut = texte.lstrip().split(None, 1)[0].lower()
    if debut not in {"select", "with"}:
        raise ValueError("Seules les requêtes SELECT sont autorisées.")
    if _INTERDIT.search(texte):
        raise ValueError("La requête contient une instruction d'écriture ou de DDL.")
    return texte


COLONNES_RESULTAT = (
    "source",
    "id_source",
    "nom_magasin",
    "adresse",
    "nom_enseigne",
    "id_enseigne",
    "lon",
    "lat",
    "source_geocodage",
    "precision_geocodage",
    "point_corrige",
    "id_codata",
    "id_pole",
    "id_ss_pole",
    "type_pole",
    "type_ss_pole",
    "origine_rapprochement",
    "conflit",
    "score",
    "motif_score",
    "statut_relecture",
)


def sql_creation_resultats(schema: str, table: str) -> str:
    cible = qualifier(schema, table)
    return f"""
CREATE TABLE IF NOT EXISTS {cible} (
    source text NOT NULL,
    id_source text NOT NULL,
    nom_magasin text,
    adresse text,
    nom_enseigne text,
    id_enseigne text,
    lon double precision,
    lat double precision,
    geom geometry(Point, 4326),
    source_geocodage text,
    precision_geocodage text,
    point_corrige boolean DEFAULT false,
    id_codata text,
    id_pole text,
    id_ss_pole text,
    type_pole text,
    type_ss_pole text,
    origine_rapprochement text,
    conflit text,
    score integer,
    motif_score text,
    statut_relecture text,
    PRIMARY KEY (source, id_source)
)
""".strip()


def sql_upsert_resultat(schema: str, table: str) -> str:
    cible = qualifier(schema, table)
    colonnes = ", ".join(COLONNES_RESULTAT)
    placeholders = ", ".join(["%s"] * len(COLONNES_RESULTAT))
    maj = ", ".join(
        f"{c} = EXCLUDED.{c}" for c in COLONNES_RESULTAT if c not in {"source", "id_source"}
    )
    return (
        f"INSERT INTO {cible} ({colonnes}, geom) "
        f"VALUES ({placeholders}, CASE WHEN %s IS NULL OR %s IS NULL THEN NULL "
        f"ELSE ST_SetSRID(ST_MakePoint(%s, %s), 4326) END) "
        f"ON CONFLICT (source, id_source) DO UPDATE SET {maj}, "
        f"geom = EXCLUDED.geom"
    )


def valeurs_resultat(magasin) -> tuple:
    vals = [getattr(magasin, c) for c in COLONNES_RESULTAT]
    lon, lat = magasin.lon, magasin.lat
    return tuple(vals + [lon, lat, lon, lat])
