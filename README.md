# outil_polage

Extension Qt pour QGIS 3 LTR. Elle rattache chaque magasin source à un couple `id_pole` + `id_ss_pole` et écrit uniquement une table de résultats.

## Installation

1. Installer QGIS 3 LTR (3.34 ou 3.40).
2. Copier le dossier `outil_polage` dans le répertoire des extensions Python du profil QGIS, par exemple :
   - Linux : `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
   - Windows : `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\`
3. Dans QGIS : **Extensions → Installer/Gérer les extensions → Installées**, activer **Outil de pôlage**.
4. Ouvrir l'outil par le menu **Outil de pôlage**.

Dépendances en général déjà présentes avec QGIS : `openpyxl` (Excel) et `psycopg2` (PostGIS).

## Configuration

Aucun identifiant ni nom de table réel n'est fourni dans le dépôt. Les noms seront donnés plus tard.

Dans l'onglet **Connexion** de l'outil, renseigner :

- hôte, port, base, utilisateur, mot de passe, schéma ;
- table enseigne ;
- table des points Codata ;
- table des points pôles / sous-pôles ;
- table de résultats.

Le mot de passe reste en mémoire de session. Ne pas le committer.

Les noms de colonnes attendus, modifiables dans `config/connexion.example.json` :

| Table | Colonnes |
| --- | --- |
| Enseigne | `id_enseigne`, `nom_enseigne` |
| Codata | `id_codata`, `id_enseigne`, `nom_magasin`, `adresse`, `id_pole`, `id_ss_pole`, `geom` |
| Pôles | `id_pole`, `id_ss_pole`, `nom_pole`, `nom_ss_pole`, `type_pole`, `type_ss_pole`, `geom` |

`type_pole` : Périphérie ou Centre-ville. `type_ss_pole` : rue, galerie, pac ou retail-park.

La table de résultats peut être créée par l'outil. Son schéma est dans `sql/creer_table_resultats.sql` (remplacer `SCHEMA` et `TABLE_RESULTATS`). Elle conserve les colonnes de travail et le livrable (`source`, `id_source`, `id_pole`, `id_ss_pole`, score et relecture).

Les seuils provisoires sont dans `config/seuils.json`.

## Utilisation

1. Configurer la connexion et les tables.
2. Importer un fichier Excel, une requête PostGIS (lecture seule) ou une table PostgreSQL.
3. Associer les colonnes : identifiant, nom du magasin, adresse, nom d'enseigne.
4. Contrôler l'import et rapprocher les enseignes.
5. Géocoder avec la BAN puis Nominatim public (OSM), avec limite de débit, cache, pause et reprise.
6. Afficher les couches et corriger un point sur la carte QGIS si besoin.
7. Lancer le rapprochement : Codata d'abord s'il est présent, sinon nom, adresse et points de sous-pôles.
8. Relire, valider ou corriger.
9. Écrire la table de résultats uniquement.

## Échantillon et tests

`echantillon/` contient un jeu fictif, sans donnée métier réelle.

```bash
python3 -m pytest -q tests
```
