import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.enseigne import charger_enseignes, indexer_enseignes, rapprocher_enseigne
from outil_polage.core.excel_import import lire_tableur
from outil_polage.core.models import Magasin


class TestEnseigne(unittest.TestCase):
    def setUp(self):
        _, lignes = lire_tableur(RACINE / "echantillon" / "enseignes.csv")
        self.enseignes = charger_enseignes(lignes)
        self.index = indexer_enseignes(self.enseignes)

    def test_nom_exact_normalise(self):
        magasin = Magasin(source="exemple", id_source="1", nom_enseigne="ENSEIGNE ALPHA")
        trouve = rapprocher_enseigne(magasin, self.index, self.enseignes)
        self.assertIsNotNone(trouve)
        self.assertEqual(magasin.id_enseigne, "ENS-ALPHA")

    def test_enseigne_absente(self):
        magasin = Magasin(source="exemple", id_source="2", nom_enseigne="Inconnue")
        trouve = rapprocher_enseigne(magasin, self.index, self.enseignes)
        self.assertIsNone(trouve)
        self.assertIsNone(magasin.id_enseigne)


if __name__ == "__main__":
    unittest.main()
