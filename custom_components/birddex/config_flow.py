"""Config flow for Birddex."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_EVENT_ENTITIES, CONF_LANGUAGE, CONF_MIN_CONFIDENCE, CONF_MIN_RECORDS, CONF_RADIUS,
    CONF_SINCE, DEFAULT_MIN_CONFIDENCE, DEFAULT_MIN_RECORDS, DEFAULT_RADIUS, DEFAULT_SINCE,
    DOMAIN, LANGUAGES,
)
from .manager import find_image_entity


def _guess_events(hass: HomeAssistant) -> list[str]:
    return [s.entity_id for s in hass.states.async_all("event") if s.entity_id.endswith("_bird_visit")]


def _schema(hass: HomeAssistant, d: dict[str, Any], advanced: bool) -> vol.Schema:
    lang = d.get(CONF_LANGUAGE) or ("pl" if (hass.config.language or "").startswith("pl") else "auto")
    fields: dict = {
        vol.Required(CONF_EVENT_ENTITIES, default=d.get(CONF_EVENT_ENTITIES) or _guess_events(hass)):
            selector.EntitySelector(selector.EntitySelectorConfig(domain="event", multiple=True)),
        vol.Required(CONF_LANGUAGE, default=lang): selector.SelectSelector(
            selector.SelectSelectorConfig(options=LANGUAGES, translation_key="language",
                                          mode=selector.SelectSelectorMode.LIST)),
        vol.Required("latitude", default=d.get("latitude", hass.config.latitude)):
            selector.NumberSelector(selector.NumberSelectorConfig(
                min=-90, max=90, step="any", mode=selector.NumberSelectorMode.BOX)),
        vol.Required("longitude", default=d.get("longitude", hass.config.longitude)):
            selector.NumberSelector(selector.NumberSelectorConfig(
                min=-180, max=180, step="any", mode=selector.NumberSelectorMode.BOX)),
        vol.Required(CONF_RADIUS, default=d.get(CONF_RADIUS, DEFAULT_RADIUS)):
            selector.NumberSelector(selector.NumberSelectorConfig(
                min=1, max=200, step=1, unit_of_measurement="km",
                mode=selector.NumberSelectorMode.SLIDER)),
    }
    if advanced:
        fields.update({
            vol.Required(CONF_MIN_CONFIDENCE, default=d.get(CONF_MIN_CONFIDENCE, DEFAULT_MIN_CONFIDENCE)):
                selector.NumberSelector(selector.NumberSelectorConfig(
                    min=0, max=1, step=0.05, mode=selector.NumberSelectorMode.SLIDER)),
            vol.Required(CONF_SINCE, default=d.get(CONF_SINCE, DEFAULT_SINCE)):
                selector.NumberSelector(selector.NumberSelectorConfig(
                    min=1980, max=2100, step=1, mode=selector.NumberSelectorMode.BOX)),
            vol.Required(CONF_MIN_RECORDS, default=d.get(CONF_MIN_RECORDS, DEFAULT_MIN_RECORDS)):
                selector.NumberSelector(selector.NumberSelectorConfig(
                    min=1, max=100, step=1, mode=selector.NumberSelectorMode.BOX)),
        })
    return vol.Schema(fields)


def _validate(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    events = user_input.get(CONF_EVENT_ENTITIES) or []
    if not events:
        errors[CONF_EVENT_ENTITIES] = "no_events"
    elif any(find_image_entity(hass, e) is None for e in events):
        errors[CONF_EVENT_ENTITIES] = "no_image_entity"
    return errors


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    out = dict(user_input)
    for k in (CONF_SINCE, CONF_MIN_RECORDS):
        if k in out:
            out[k] = int(out[k])
    return out


class BirddexConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title="Birddex", data=_clean(user_input))
        return self.async_show_form(
            step_id="user", data_schema=_schema(self.hass, user_input or {}, advanced=False),
            errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return BirddexOptionsFlow()


class BirddexOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data=_clean(user_input))
        current = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        return self.async_show_form(
            step_id="init", data_schema=_schema(self.hass, current, advanced=True), errors=errors)
