"""End-to-end tests for Birddex in a real Home Assistant test instance."""
import copy
from pathlib import Path
from unittest.mock import patch

from homeassistant.components.image import Image
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.birddex.const import DOMAIN

from .conftest import FAKE_DEX

EVENT = "event.ogrod_u_wlodka_bird_visit"
IMAGE = "image.ogrod_u_wlodka_last_visit_photo"


def _fake_build():
    async def build(hass, session, *, lat, lng, radius, since, min_records, ref_dir, progress=None):
        if progress:
            progress(3, 3)
        return copy.deepcopy(FAKE_DEX)
    return build


async def _setup(hass: HomeAssistant, options=None):
    hass.states.async_set(EVENT, "2026-12-06T10:00:00+00:00", {"species_en": "Great Tit"})
    hass.states.async_set(IMAGE, "2026-12-06T10:00:00+00:00")
    entry = MockConfigEntry(domain=DOMAIN, title="Birddex", data={
        "event_entities": [EVENT], "language": "pl", "latitude": 53.43, "longitude": 14.55,
        "radius": 25}, options=options or {})
    entry.add_to_hass(hass)
    with patch("custom_components.birddex.manager.async_build_dex", side_effect=_fake_build()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def _visit(hass, ts, species_en, species_pl, conf=0.9, photo=b"JPEGDATA"):
    with patch("custom_components.birddex.manager.async_get_image",
               return_value=Image("image/jpeg", photo)):
        hass.states.async_set(EVENT, ts, {"species_en": species_en, "species": species_pl,
                                          "confidence": conf})
        await hass.async_block_till_done()
        # the camera publishes the photo a moment later
        hass.states.async_set(IMAGE, ts)
        await hass.async_block_till_done(wait_background_tasks=True)


async def test_config_flow(hass: HomeAssistant):
    hass.states.async_set(EVENT, "x")
    hass.states.async_set(IMAGE, "x")
    hass.states.async_set("event.other", "x")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    # an event without a matching image entity is rejected
    result2 = await hass.config_entries.flow.async_configure(result["flow_id"], {
        "event_entities": ["event.other"], "language": "en", "latitude": 53.4,
        "longitude": 14.5, "radius": 25})
    assert result2["errors"] == {"event_entities": "no_image_entity"}
    with patch("custom_components.birddex.manager.async_build_dex", side_effect=_fake_build()):
        result3 = await hass.config_entries.flow.async_configure(result["flow_id"], {
            "event_entities": [EVENT], "language": "pl", "latitude": 53.4,
            "longitude": 14.5, "radius": 25})
        await hass.async_block_till_done()
    assert result3["type"] is FlowResultType.CREATE_ENTRY
    assert result3["data"]["language"] == "pl"


async def test_visits_accumulate_and_photos_saved(hass: HomeAssistant):
    entry = await _setup(hass)
    m = entry.runtime_data
    assert len(m.dex["species"]) == 3
    # restored state at setup is not a visit
    assert m.birds == {}

    new_species = []
    hass.bus.async_listen("birddex_new_species", lambda e: new_species.append(e.data["name"]))

    await _visit(hass, "2026-12-06T11:00:00+00:00", "Eurasian Blue Tit", "Modraszka")
    await _visit(hass, "2026-12-06T11:05:00+00:00", "Great Tit", "Bogatka")
    await _visit(hass, "2026-12-06T11:10:00+00:00", "Eurasian Blue Tit", "Modraszka")

    assert set(m.birds) == {"Eurasian Blue Tit", "Great Tit"}  # the YAML bug: second wiped first
    assert m.birds["Eurasian Blue Tit"]["count"] == 2
    assert m.birds["Eurasian Blue Tit"]["scientific"] == "Cyanistes caeruleus"
    assert m.birds["Great Tit"]["photo"] == "photos/great_tit.jpg"
    assert new_species == ["Eurasian Blue Tit", "Great Tit"]

    photo = Path(hass.config.path("birddex/photos/eurasian_blue_tit.jpg"))
    assert photo.read_bytes() == b"JPEGDATA"
    assert len(list(Path(hass.config.path("birddex/archive/eurasian_blue_tit")).glob("*.jpg"))) >= 1

    caught = hass.states.get("sensor.birddex_species_caught")
    assert caught.state == "2"
    assert caught.attributes["feeder_collected"] == 2
    assert caught.attributes["total_visits"] == 3
    birds = caught.attributes["birds"]
    assert list(birds) == ["Eurasian Blue Tit", "Great Tit"]  # newest visit first
    blue = birds["Eurasian Blue Tit"]
    assert blue["name_pl"] == "Modraszka zwyczajna" and blue["count"] == 2
    assert blue["photo"].startswith("/birddex_files/photos/eurasian_blue_tit.jpg?v=")


async def test_filters(hass: HomeAssistant):
    entry = await _setup(hass)
    m = entry.runtime_data
    await _visit(hass, "2026-12-06T12:00:00+00:00", "Bird", "Ptak")           # generic label
    await _visit(hass, "2026-12-06T12:01:00+00:00", "Great Tit", "B", conf=40)  # 0-100 scale, 0.4
    assert m.birds == {}
    await _visit(hass, "2026-12-06T12:02:00+00:00", "Great Tit", "B", conf=85)  # 0.85
    assert m.birds["Great Tit"]["count"] == 1
    # unavailable -> same timestamp again (e.g. Birdfy reconnect) is not a new visit
    hass.states.async_set(EVENT, "unavailable")
    await _visit(hass, "2026-12-06T12:02:00+00:00", "Great Tit", "B", conf=85)
    assert m.birds["Great Tit"]["count"] == 1


async def test_persistence_across_reload(hass: HomeAssistant, hass_storage):
    entry = await _setup(hass)
    await _visit(hass, "2026-12-06T11:00:00+00:00", "Great Tit", "Bogatka")
    entry.runtime_data.mark_seen("Ardea cinerea", "2026-12-01", "nad Odrą")
    with patch("custom_components.birddex.manager.async_build_dex", side_effect=_fake_build()) as b:
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    m = entry.runtime_data
    assert m.birds["Great Tit"]["count"] == 1
    assert m.seen["Ardea cinerea"]["note"] == "nad Odrą"
    assert not b.called  # dex loaded from storage, no rebuild needed


async def test_websocket_and_seen(hass: HomeAssistant, hass_ws_client):
    entry = await _setup(hass)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "birddex/subscribe"})
    assert (await client.receive_json())["success"]

    await client.send_json({"id": 2, "type": "birddex/mark_seen",
                            "scientific_name": "Ardea cinerea", "date": "2026-12-01", "note": "Zalew"})
    msgs = [await client.receive_json(), await client.receive_json()]
    assert any(x.get("type") == "event" and x["id"] == 1 for x in msgs)
    assert any(x.get("type") == "result" and x["id"] == 2 and x["success"] for x in msgs)

    await client.send_json({"id": 3, "type": "birddex/data"})
    while True:
        res = await client.receive_json()
        if res["id"] == 3:
            break
    data = res["result"]
    assert data["language"] == "pl"
    assert data["seen"]["Ardea cinerea"]["note"] == "Zalew"
    assert len(data["dex"]["species"]) == 3
    assert hass.states.get("sensor.birddex_species_seen").state == "1"

    # service removes it again
    await hass.services.async_call(DOMAIN, "mark_seen",
                                   {"scientific_name": "Ardea cinerea", "seen": False}, blocking=True)
    assert entry.runtime_data.seen == {}


async def test_import_legacy(hass: HomeAssistant):
    entry = await _setup(hass)
    # old YAML sensors
    hass.states.async_set("sensor.birddex", "1", {"birds": {"Eurasian Blue Tit": {
        "name": "Eurasian Blue Tit", "name_local": "Modraszka", "first_seen": "2026-12-06T09:00:00+01:00",
        "last_seen": "2026-12-06T09:30:00+01:00", "count": 2, "img": "/local/images/eurasian_blue_tit.jpg"}}})
    hass.states.async_set("sensor.birddex_seen", "1", {"seen": {"Ardea cinerea": {
        "name": "Czapla siwa", "date": "2026-12-01", "note": ""}}})
    # old archive: great tit wiped from the sensor by the bug, but its photos survive
    images = Path(hass.config.path("www/images"))

    def make():
        (images / "archive" / "great_tit").mkdir(parents=True)
        for ts in ("20261206_100000", "20261206_120000", "20261206_140000"):
            (images / "archive" / "great_tit" / f"{ts}.jpg").write_bytes(b"x")
        (images / "eurasian_blue_tit.jpg").write_bytes(b"blue")
    await hass.async_add_executor_job(make)

    res = await hass.services.async_call(DOMAIN, "import_legacy", {
        "archive_folder": str(images / "archive"), "photos_folder": str(images)},
        blocking=True, return_response=True)
    m = entry.runtime_data
    assert res["species_from_archive"] == 1 and res["birds_from_sensor"] == 1 and res["seen"] == 1
    assert m.birds["Great Tit"]["count"] == 3
    assert m.birds["Great Tit"]["scientific"] == "Parus major"
    assert m.birds["Eurasian Blue Tit"]["photo"] == "photos/eurasian_blue_tit.jpg"
    assert Path(hass.config.path("birddex/photos/great_tit.jpg")).exists()
    assert "Ardea cinerea" in m.seen


async def test_panel_and_static_files(hass: HomeAssistant, hass_client):
    await _setup(hass)
    assert "birddex" in hass.data["frontend_panels"]
    client = await hass_client()
    resp = await client.get("/birddex_frontend/birddex-panel.js")
    assert resp.status == 200
    resp = await client.get("/birddex_frontend/birddex-card.js")
    assert resp.status == 200
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
    assert any("birddex-card.js" in u for u in hass.data[DATA_EXTRA_MODULE_URL].urls)
