"""Fixtures for Birddex tests."""
import shutil

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def clean_files(hass):
    """Remove files the tests write into the shared testing config folder."""
    def wipe():
        for sub in ("birddex", "www"):
            shutil.rmtree(hass.config.path(sub), ignore_errors=True)
    wipe()
    yield
    wipe()


FAKE_DEX = {
    "generated": "2099-01-01T00:00:00",
    "area": None,  # filled in by the test so it matches the config
    "gbif_records": 100,
    "species": [
        {"no": 1, "scientific": "Cyanistes caeruleus", "birdnet_id": "BN1", "gbif_key": 2487879,
         "names": {"pl": "Modraszka zwyczajna", "en": "Eurasian Blue Tit"},
         "desc": {"pl": "Mała sikora.", "en": "Small tit."}, "wikipedia": {"pl": None, "en": None},
         "match_names": ["blue tit", "cyanistes caeruleus", "eurasian blue tit"],
         "order": "Passeriformes", "family": "Paridae", "image": None, "image_credit": {},
         "local_records": 700, "tier": "common", "feeder": True, "birda_url": None},
        {"no": 2, "scientific": "Parus major", "birdnet_id": "BN2", "gbif_key": 9705453,
         "names": {"pl": "Bogatka zwyczajna", "en": "Great Tit"},
         "desc": {"pl": "Duża sikora.", "en": "Big tit."}, "wikipedia": {"pl": None, "en": None},
         "match_names": ["great tit", "parus major"],
         "order": "Passeriformes", "family": "Paridae", "image": None, "image_credit": {},
         "local_records": 900, "tier": "common", "feeder": True, "birda_url": None},
        {"no": 3, "scientific": "Ardea cinerea", "birdnet_id": "BN3", "gbif_key": 1,
         "names": {"pl": "Czapla siwa", "en": "Grey Heron"},
         "desc": {"pl": None, "en": "A heron."}, "wikipedia": {"pl": None, "en": None},
         "match_names": ["ardea cinerea", "grey heron"],
         "order": "Pelecaniformes", "family": "Ardeidae", "image": None, "image_credit": {},
         "local_records": 50, "tier": "rare", "feeder": False, "birda_url": None},
    ],
    "not_found": [],
}
