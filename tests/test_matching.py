import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.excel_import import lire_tableur
from outil_polage.core.matching import charger_codata, charger_poles, rapprocher_magasin
from outil_polage.core.models import Magasin
from outil_polage.core.scoring import noter_magasin
from outil_polage.core.thresholds import charger_seuils


class TestMatching(unittest.TestCase):
    def setUp(self):
        self.seuils = charger_seuils(RACINE / "config" / "seuils.json")
        _, lignes_c = lire_tableur(RACINE / "echantillon" / "codata.csv")
        _, lignes_p = lire_tableur(RACINE / "echantillon" / "poles.csv")
        self.codata = charger_codata(lignes_c, {})
        self.poles = charger_poles(lignes_p, {})

    def test_codata_prime_et_herite_sous_pole(self):
        magasin = Magasin(
            source="exemple",
            id_source="SRC-001",
            nom_magasin="Alpha Galerie",
            adresse="Galerie Nord",
            nom_enseigne="Enseigne Alpha",
            id_enseigne="ENS-ALPHA",
            lon=2.3602,
            lat=48.8601,
            precision_geocodage="rue",
            source_geocodage="BAN",
        )
        rapprocher_magasin(magasin, self.codata, self.poles, self.seuils)
        noter_magasin(magasin, self.seuils)
        self.assertEqual(magasin.id_codata, "COD-001")
        self.assertEqual(magasin.id_pole, "P-PE-01")
        self.assertEqual(magasin.id_ss_pole, "SP-PE-GAL")
        self.assertEqual(magasin.origine_rapprochement, "codata")
        self.assertTrue(magasin.livrable_complet())
        self.assertGreaterEqual(magasin.score, 60)

    def test_sans_codata_descend_au_sous_pole(self):
        magasin = Magasin(
            source="exemple",
            id_source="SRC-004",
            nom_magasin="Alpha Rue",
            adresse="8 rue Haute",
            id_enseigne="ENS-ALPHA",
            lon=2.3501,
            lat=48.8501,
            precision_geocodage="numero",
            source_geocodage="BAN",
        )
        rapprocher_magasin(magasin, self.codata, self.poles, self.seuils)
        self.assertEqual(magasin.origine_rapprochement, "nom_adresse")
        self.assertEqual(magasin.id_ss_pole, "SP-CV-RUE")
        self.assertEqual(magasin.type_pole, "Centre-ville")

    def test_sans_point_echec(self):
        magasin = Magasin(source="exemple", id_source="X")
        rapprocher_magasin(magasin, self.codata, self.poles, self.seuils)
        noter_magasin(magasin, self.seuils)
        self.assertFalse(magasin.livrable_complet())
        self.assertEqual(magasin.statut_relecture, "echec")


if __name__ == "__main__":
    unittest.main()
