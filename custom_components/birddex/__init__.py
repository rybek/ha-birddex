"""Birddex: a bird collection for Home Assistant and Birdfy feeder cameras."""
from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    DATA_DIR, DOMAIN, FILES_URL, FRONTEND_URL, PANEL_COMPONENT, PANEL_URL, VERSION,
)
from .manager import Birddex
from .websocket import async_register_websocket

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type BirddexConfigEntry = ConfigEntry[Birddex]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register static paths, websocket commands and services once."""
    data_dir = Path(hass.config.path(DATA_DIR))
    await hass.async_add_executor_job(lambda: data_dir.mkdir(exist_ok=True))
    await hass.http.async_register_static_paths([
        StaticPathConfig(FRONTEND_URL, str(Path(__file__).parent / "frontend"), True),
        # photos change under the same name; the panel adds ?v=... itself
        StaticPathConfig(FILES_URL, str(data_dir), False),
    ])
    # the dashboard card loads on every dashboard, no manual resource needed
    frontend.add_extra_js_url(hass, f"{FRONTEND_URL}/birddex-card.js?v={VERSION}")
    async_register_websocket(hass)
    _register_services(hass)
    return True


def _manager(hass: HomeAssistant) -> Birddex:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("Birddex is not set up")
    return entries[0].runtime_data


def _register_services(hass: HomeAssistant) -> None:
    async def mark_seen(call: ServiceCall) -> None:
        m = _manager(hass)
        sci = call.data["scientific_name"]
        if call.data.get("seen", True):
            m.mark_seen(sci, call.data.get("date"), call.data.get("note", ""))
        else:
            m.unmark_seen(sci)

    async def rebuild(call: ServiceCall) -> None:
        _manager(hass).async_start_build()

    async def set_birda(call: ServiceCall) -> None:
        _manager(hass).set_birda_url(call.data["scientific_name"], call.data.get("url"))

    async def import_legacy(call: ServiceCall) -> ServiceResponse:
        for key in ("archive_folder", "photos_folder"):
            path = call.data.get(key)
            if path and not Path(path).resolve().is_relative_to(Path(hass.config.config_dir).resolve()) \
                    and not hass.config.is_allowed_path(path):
                raise ServiceValidationError(f"{key}: {path} is not inside the config folder or an allowed directory")
        return await _manager(hass).async_import_legacy(
            call.data.get("sensor"), call.data.get("seen_sensor"),
            call.data.get("archive_folder"), call.data.get("photos_folder"))

    hass.services.async_register(DOMAIN, "mark_seen", mark_seen, vol.Schema({
        vol.Required("scientific_name"): cv.string,
        vol.Optional("seen", default=True): cv.boolean,
        vol.Optional("date"): cv.date,
        vol.Optional("note", default=""): cv.string,
    }))
    hass.services.async_register(DOMAIN, "rebuild_species_list", rebuild)
    hass.services.async_register(DOMAIN, "set_birda_link", set_birda, vol.Schema({
        vol.Required("scientific_name"): cv.string,
        vol.Optional("url"): vol.Any(cv.url, ""),
    }))
    hass.services.async_register(
        DOMAIN, "import_legacy", import_legacy, vol.Schema({
            vol.Optional("sensor", default="sensor.birddex"): cv.string,
            vol.Optional("seen_sensor", default="sensor.birddex_seen"): cv.string,
            vol.Optional("archive_folder", default="/config/www/images/archive"): cv.string,
            vol.Optional("photos_folder", default="/config/www/images"): cv.string,
        }), supports_response=SupportsResponse.OPTIONAL)


async def async_setup_entry(hass: HomeAssistant, entry: BirddexConfigEntry) -> bool:
    manager = Birddex(hass, entry)
    await manager.async_setup()
    entry.runtime_data = manager

    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title="Birddex",
        sidebar_icon="mdi:bird",
        module_url=f"{FRONTEND_URL}/birddex-panel.js?v={VERSION}",
        require_admin=False,
        config={},
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: BirddexConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: BirddexConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_unload()
        frontend.async_remove_panel(hass, PANEL_URL)
    return ok
