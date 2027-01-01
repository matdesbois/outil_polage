import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.excel_import import lire_tableur
from outil_polage.core.mapping import appliquer_mapping, proposer_mapping


class TestExcel(unittest.TestCase):
    def test_xlsx_echantillon(self):
        colonnes, lignes = lire_tableur(RACINE / "echantillon" / "magasins.xlsx")
        self.assertEqual(colonnes, ["id", "nom_magasin", "adresse", "enseigne"])
        mapping = proposer_mapping(colonnes)
        magasins = appliquer_mapping(lignes, mapping, "exemple")
        self.assertEqual(magasins[1].nom_enseigne, "Enseigne Beta")
        self.assertEqual(len(magasins), 5)


if __name__ == "__main__":
    unittest.main()
