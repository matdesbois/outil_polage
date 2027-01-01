import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.sql_guard import (
    identifiant_sur,
    requete_lecture_seule,
    sql_creation_resultats,
    sql_upsert_resultat,
)


class TestSqlGuard(unittest.TestCase):
    def test_select_ok(self):
        self.assertTrue(requete_lecture_seule("SELECT id FROM source_lot").startswith("SELECT"))

    def test_refuse_ecriture(self):
        with self.assertRaises(ValueError):
            requete_lecture_seule("DELETE FROM source_lot")
        with self.assertRaises(ValueError):
            requete_lecture_seule("SELECT 1; DROP TABLE x")

    def test_identifiant(self):
        self.assertEqual(identifiant_sur("table_ok"), "table_ok")
        with self.assertRaises(ValueError):
            identifiant_sur("table;drop")

    def test_sql_resultats_cible_unique(self):
        creation = sql_creation_resultats("travail", "sorties_lot")
        upsert = sql_upsert_resultat("travail", "sorties_lot")
        self.assertIn("travail.sorties_lot", creation)
        self.assertIn("INSERT INTO travail.sorties_lot", upsert)
        self.assertIn("INSERT INTO travail.sorties_lot", upsert)
        self.assertNotIn("INSERT INTO travail.codata", upsert.lower())


if __name__ == "__main__":
    unittest.main()
