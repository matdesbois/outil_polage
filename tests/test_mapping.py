import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.excel_import import lire_tableur
from outil_polage.core.mapping import (
    appliquer_mapping,
    controler_import,
    mapping_complet,
    proposer_mapping,
)


class TestMapping(unittest.TestCase):
    def test_proposition_alias(self):
        mapping = proposer_mapping(["id", "nom_magasin", "adresse", "enseigne"])
        self.assertEqual(mapping["id_source"], "id")
        self.assertEqual(mapping["nom_enseigne"], "enseigne")
        self.assertTrue(mapping_complet(mapping))

    def test_import_echantillon(self):
        colonnes, lignes = lire_tableur(RACINE / "echantillon" / "magasins.csv")
        mapping = proposer_mapping(colonnes)
        magasins = appliquer_mapping(lignes, mapping, "exemple")
        self.assertEqual(len(magasins), 5)
        self.assertEqual(magasins[0].id_source, "SRC-001")
        alertes = controler_import(magasins)
        ids = {a["id_source"] for a in alertes}
        self.assertIn("SRC-005", ids)


if __name__ == "__main__":
    unittest.main()
