"""Birddex sensors: species caught, species seen, species list status."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, VERSION
from .manager import Birddex


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    m: Birddex = entry.runtime_data
    async_add_entities([CaughtSensor(m), SeenSensor(m), StatusSensor(m)])


class _Base(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, m: Birddex, key: str) -> None:
        self.m = m
        self._attr_unique_id = f"{m.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, m.entry.entry_id)}, name="Birddex",
            entry_type=DeviceEntryType.SERVICE, sw_version=VERSION,
            configuration_url="homeassistant://birddex")

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.m.async_add_listener(self._update))

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()

    def _dex_sci(self) -> dict[str, dict]:
        return {s["scientific"]: s for s in self.m.dex.get("species", [])}


class CaughtSensor(_Base):
    """Number of species caught by the feeder camera."""

    _attr_icon = "mdi:bird"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "species"

    def __init__(self, m: Birddex) -> None:
        super().__init__(m, "species_caught")

    @property
    def native_value(self) -> int:
        return len(self.m.birds)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        dex = self._dex_sci()
        caught_sci = {b.get("scientific") for b in self.m.birds.values()} | set(self.m.seen)
        feeders = [s for s in dex if dex[s]["feeder"]]
        return {
            "species_in_area": len(dex),
            "collected_in_area": len(caught_sci & set(dex)),
            "feeder_species": len(feeders),
            "feeder_collected": len(caught_sci & set(feeders)),
            "last_visitor": self.m.last_visitor,
            "last_new_species": self.m.last_new,
            "total_visits": sum(int(b.get("count", 0)) for b in self.m.birds.values()),
        }


class SeenSensor(_Base):
    """Number of species marked as seen (binoculars)."""

    _attr_icon = "mdi:binoculars"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "species"

    def __init__(self, m: Birddex) -> None:
        super().__init__(m, "species_seen")

    @property
    def native_value(self) -> int:
        return len(self.m.seen)


class StatusSensor(_Base):
    """Species list (dex) status."""

    _attr_icon = "mdi:book-open-variant"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "building", "error"]

    def __init__(self, m: Birddex) -> None:
        super().__init__(m, "species_list")

    @property
    def native_value(self) -> str:
        return self.m.status.get("state", "idle")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "species": len(self.m.dex.get("species", [])),
            "generated": self.m.dex.get("generated"),
            "progress": f"{self.m.status.get('done', 0)}/{self.m.status.get('total', 0)}",
            "error": self.m.status.get("error"),
            "area": self.m.dex.get("area"),
        }
