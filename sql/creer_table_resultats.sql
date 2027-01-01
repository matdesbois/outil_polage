-- Création de la table de résultats uniquement.
-- Remplacer SCHEMA et TABLE_RESULTATS par les noms fournis plus tard.
-- L'outil n'écrit dans aucune autre table.

CREATE TABLE IF NOT EXISTS SCHEMA.TABLE_RESULTATS (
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
);
