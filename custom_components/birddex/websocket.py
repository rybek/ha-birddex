"""Websocket API used by the Birddex panel (any logged-in user may use it)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import CONF_LANGUAGE, DOMAIN, FILES_URL, LANG_AUTO, VERSION


def _manager(hass: HomeAssistant):
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_data)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_mark_seen)


def _payload(m) -> dict[str, Any]:
    return {
        "version": VERSION,
        "files_url": FILES_URL,
        "language": m.cfg.get(CONF_LANGUAGE, LANG_AUTO),
        "dex": m.dex,
        "birds": m.birds,
        "seen": m.seen,
        "status": m.status,
        "is_admin": False,
    }


@websocket_api.websocket_command({vol.Required("type"): "birddex/data"})
@callback
def ws_data(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    m = _manager(hass)
    if m is None:
        connection.send_error(msg["id"], "not_loaded", "Birddex is not set up")
        return
    data = _payload(m)
    data["is_admin"] = bool(connection.user and connection.user.is_admin)
    connection.send_result(msg["id"], data)


@websocket_api.websocket_command({vol.Required("type"): "birddex/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Send a small 'changed' event whenever the collection, seen list or dex changes."""
    m = _manager(hass)
    if m is None:
        connection.send_error(msg["id"], "not_loaded", "Birddex is not set up")
        return

    @callback
    def changed() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"status": m.status}))

    connection.subscriptions[msg["id"]] = m.async_add_listener(changed)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({
    vol.Required("type"): "birddex/mark_seen",
    vol.Required("scientific_name"): str,
    vol.Optional("seen", default=True): bool,
    vol.Optional("date"): vol.Match(r"^\d{4}-\d{2}-\d{2}$"),
    vol.Optional("note", default=""): vol.All(str, vol.Length(max=200)),
})
@callback
def ws_mark_seen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    m = _manager(hass)
    if m is None:
        connection.send_error(msg["id"], "not_loaded", "Birddex is not set up")
        return
    if msg["seen"]:
        m.mark_seen(msg["scientific_name"], msg.get("date"), msg["note"])
    else:
        m.unmark_seen(msg["scientific_name"])
    connection.send_result(msg["id"])
