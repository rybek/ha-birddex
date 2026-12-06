"""Species list builder against mocked GBIF and BirdNET+ APIs."""
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.birddex.const import BIRDNET_URL, GBIF_URL
from custom_components.birddex.dex import async_build_dex


async def test_build_dex(hass: HomeAssistant, aioclient_mock, tmp_path: Path):
    aioclient_mock.get(f"{GBIF_URL}/occurrence/search", json={
        "count": 1234, "facets": [{"field": "SPECIES_KEY", "counts": [
            {"name": "2487879", "count": 761},
            {"name": "9761484", "count": 820},
            {"name": "555", "count": 50},
            {"name": "1", "count": 1},  # below min_records
        ]}]})
    aioclient_mock.get(f"{GBIF_URL}/species/2487879", json={"canonicalName": "Cyanistes caeruleus"})
    aioclient_mock.get(f"{GBIF_URL}/species/9761484", json={"canonicalName": "Anas platyrhynchos"})
    aioclient_mock.get(f"{GBIF_URL}/species/555", json={"canonicalName": "Fakeus notfoundus"})
    aioclient_mock.get(f"{BIRDNET_URL}/api/species/Cyanistes%20caeruleus", json={
        "birdnet_id": "BN01234", "scientific_name": "Cyanistes caeruleus",
        "common_name": "Eurasian Blue Tit", "common_name_alt": "Blue Tit",
        "order": "Passeriformes", "family": "Paridae",
        "common_names": {"pl": "Modraszka zwyczajna", "en": "Eurasian Blue Tit"},
        "descriptions": {"pl": "Opis.", "en": "Description."},
        "wikipedia_urls": {"pl": "https://pl.wikipedia.org/wiki/Modraszka_zwyczajna"},
        "image": {"medium": "https://img.test/blue.jpg", "author": "A. Author",
                  "license": "cc-by", "source": "iNaturalist"}})
    aioclient_mock.get(f"{BIRDNET_URL}/api/species/Anas%20platyrhynchos", json={
        "birdnet_id": "BN00500", "scientific_name": "Anas platyrhynchos", "common_name": "Mallard",
        "order": "Anseriformes", "family": "Anatidae",
        "common_names": {"pl": "Krzyżówka", "en": "Mallard"}, "descriptions": {"en": "Duck."},
        "image": {}})
    aioclient_mock.get(f"{BIRDNET_URL}/api/species/Fakeus%20notfoundus", status=404)
    aioclient_mock.get("https://img.test/blue.jpg", content=b"JPG",
                       headers={"Content-Type": "image/jpeg"})

    progress = []
    dex = await async_build_dex(
        hass, async_get_clientsession(hass), lat=53.43, lng=14.55, radius=25, since=2015,
        min_records=3, ref_dir=tmp_path / "ref", progress=lambda d, t: progress.append((d, t)))

    sp = {s["scientific"]: s for s in dex["species"]}
    assert set(sp) == {"Cyanistes caeruleus", "Anas platyrhynchos"}
    assert dex["not_found"] == ["Fakeus notfoundus"]
    blue = sp["Cyanistes caeruleus"]
    assert blue["no"] == 1 and blue["feeder"]            # feeder birds numbered first
    assert blue["names"] == {"pl": "Modraszka zwyczajna", "en": "Eurasian Blue Tit"}
    assert "blue tit" in blue["match_names"]
    assert blue["image"] == "ref/BN01234.jpg"
    assert (tmp_path / "ref" / "BN01234.jpg").read_bytes() == b"JPG"
    assert sp["Anas platyrhynchos"]["image"] is None
    assert sp["Anas platyrhynchos"]["desc"]["pl"] is None
    assert progress[-1] == (3, 3)
