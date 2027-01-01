import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outil_polage.core.geocode import (
    CacheGeocodage,
    MoteurGeocodage,
    appliquer_geocodage,
    corriger_point,
    geocoder_ban,
)
from outil_polage.core.models import Magasin
from outil_polage.core.thresholds import charger_seuils
from outil_polage.settings import charger_config_locale


class TestGeocode(unittest.TestCase):
    def test_ban_parse(self):
        def faux(url, user_agent):
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [2.35, 48.85]},
                        "properties": {
                            "label": "12 rue Haute",
                            "score": 0.9,
                            "type": "housenumber",
                        },
                    }
                ]
            }

        resultat = geocoder_ban("12 rue Haute", "https://example.test/search/", "test", http_get=faux)
        self.assertTrue(resultat.ok)
        self.assertEqual(resultat.precision, "numero")
        self.assertAlmostEqual(resultat.lon, 2.35)

    def test_cache_evite_second_appel(self):
        appels = {"n": 0}

        def faux(url, user_agent):
            appels["n"] += 1
            if "nominatim" in url or "openstreetmap" in url:
                return [{"lon": "2.36", "lat": "48.86", "type": "shop", "display_name": "x"}]
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [2.36, 48.86]},
                        "properties": {"label": "Galerie", "score": 0.8, "type": "street"},
                    }
                ]
            }

        with tempfile.TemporaryDirectory() as tmp:
            cache = CacheGeocodage(Path(tmp) / "cache.sqlite")
            moteur = MoteurGeocodage(
                charger_config_locale(), charger_seuils(), cache, http_get=faux
            )
            magasin = Magasin(
                source="exemple",
                id_source="1",
                nom_magasin="Alpha",
                adresse="Galerie Nord",
                nom_enseigne="Enseigne Alpha",
            )
            r1 = moteur.geocoder_magasin(magasin)
            r2 = moteur.geocoder_magasin(magasin)
            cache.fermer()
        self.assertTrue(r1.ok)
        self.assertTrue(r2.ok)
        self.assertEqual(appels["n"], 1)

    def test_point_corrige_prime(self):
        magasin = Magasin(source="exemple", id_source="1", adresse="x")
        corriger_point(magasin, 2.1, 48.1)
        appliquer_geocodage(
            magasin,
            type("R", (), {"ok": True, "lon": 1, "lat": 1, "source": "BAN", "precision": "rue", "erreur": ""})(),
        )
        self.assertTrue(magasin.point_corrige)
        self.assertEqual(magasin.lon, 2.1)
        self.assertEqual(magasin.source_geocodage, "manuel")


if __name__ == "__main__":
    unittest.main()
