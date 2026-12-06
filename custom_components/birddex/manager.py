"""Birddex runtime: collection storage, visit capture, seen marks, dex builds."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from pathlib import Path
import shutil
from typing import Any

from homeassistant.components.image import async_get_image
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    CONF_EVENT_ENTITIES, CONF_MIN_CONFIDENCE, CONF_MIN_RECORDS, CONF_RADIUS, CONF_SINCE,
    DATA_DIR, DEFAULT_MIN_CONFIDENCE, DEFAULT_MIN_RECORDS, DEFAULT_RADIUS, DEFAULT_SINCE,
    DEX_MAX_AGE_DAYS, EVENT_NEW_SPECIES, EVENT_VISIT, FILES_URL, PHOTO_WAIT_SECONDS,
    STORAGE_COLLECTION, STORAGE_DEX, STORAGE_VERSION,
)
from .dex import DexBuildError, async_build_dex

_LOGGER = logging.getLogger(__name__)
IGNORED_SPECIES = {"", "bird", "unknown", "none"}


def find_image_entity(hass: HomeAssistant, event_entity_id: str) -> str | None:
    """Find the visit photo image entity that belongs to a Birdfy visit event entity."""
    reg = er.async_get(hass)
    ev = reg.async_get(event_entity_id)
    if ev and ev.device_id:
        imgs = [e.entity_id for e in er.async_entries_for_device(reg, ev.device_id)
                if e.domain == "image" and not e.disabled_by]
        visit = [i for i in imgs if "visit" in i]
        if visit or imgs:
            return (visit or imgs)[0]
    guess = event_entity_id.replace("event.", "image.", 1).replace("_bird_visit", "_last_visit_photo")
    if hass.states.get(guess) or reg.async_get(guess):
        return guess
    return None


class Birddex:
    """One Birddex per Home Assistant."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.dir = Path(hass.config.path(DATA_DIR))
        self._coll_store: Store = Store(hass, STORAGE_VERSION, STORAGE_COLLECTION)
        self._dex_store: Store = Store(hass, STORAGE_VERSION, STORAGE_DEX)
        self.birds: dict[str, dict[str, Any]] = {}
        self.seen: dict[str, dict[str, Any]] = {}
        self.dex: dict[str, Any] = {}
        self.status: dict[str, Any] = {"state": "idle", "done": 0, "total": 0, "error": None}
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._index: dict[str, dict] = {}
        self._build_task: asyncio.Task | None = None
        self.last_visitor: str | None = None
        self.last_new: str | None = None
        self._last_event: dict[str, str] = {}

    # ---------------------------------------------------------------- config
    @property
    def cfg(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    @property
    def area(self) -> dict[str, Any]:
        c = self.cfg
        return {
            "lat": round(float(c.get("latitude", self.hass.config.latitude)), 4),
            "lng": round(float(c.get("longitude", self.hass.config.longitude)), 4),
            "radius_km": float(c.get(CONF_RADIUS, DEFAULT_RADIUS)),
            "since": int(c.get(CONF_SINCE, DEFAULT_SINCE)),
            "min_records": int(c.get(CONF_MIN_RECORDS, DEFAULT_MIN_RECORDS)),
        }

    # ----------------------------------------------------------------- setup
    async def async_setup(self) -> None:
        coll = await self._coll_store.async_load() or {}
        self.birds = coll.get("birds", {})
        self.seen = coll.get("seen", {})
        self.last_new = coll.get("last_new")
        self._last_event = coll.get("last_event", {})
        self.last_visitor = coll.get("last_visitor")
        self.dex = await self._dex_store.async_load() or {}
        self._reindex()
        await self.hass.async_add_executor_job(self._make_dirs)

        entities = self.cfg.get(CONF_EVENT_ENTITIES, [])
        self._unsubs.append(async_track_state_change_event(self.hass, entities, self._on_visit))
        self._unsubs.append(async_track_time_interval(
            self.hass, self._check_dex_age, timedelta(hours=24)))
        self._check_dex_age()

    def _make_dirs(self) -> None:
        for sub in ("photos", "archive", "ref"):
            (self.dir / sub).mkdir(parents=True, exist_ok=True)

    async def async_unload(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        if self._build_task and not self._build_task.done():
            self._build_task.cancel()
        await self._coll_store.async_save(self._coll_data())

    # ------------------------------------------------------------- listeners
    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb) if cb in self._listeners else None

    @callback
    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    def _coll_data(self) -> dict[str, Any]:
        return {"birds": self.birds, "seen": self.seen, "last_new": self.last_new,
                "last_visitor": self.last_visitor, "last_event": self._last_event}

    @callback
    def _changed(self) -> None:
        self._coll_store.async_delay_save(self._coll_data, 2)
        self._notify()

    # ------------------------------------------------------------- dex index
    def _reindex(self) -> None:
        self._index = {}
        for s in self.dex.get("species", []):
            for n in s.get("match_names", []):
                self._index[n] = s
            self._index[slugify(s["scientific"])] = s
            for n in s.get("match_names", []):
                self._index.setdefault(slugify(n), s)

    def lookup(self, name: str | None) -> dict | None:
        if not name:
            return None
        return self._index.get(name.strip().lower()) or self._index.get(slugify(name))

    # ---------------------------------------------------------------- visits
    @callback
    def _on_visit(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        old = event.data["old_state"]
        if new is None or new.state in ("unavailable", "unknown"):
            return
        if old is None or old.state == new.state:
            return  # entity just added/restored, or attribute-only update
        # after a restart the event entity may come back from "unavailable"
        # with its old timestamp: that is not a new visit
        if self._last_event.get(new.entity_id) == new.state:
            return
        self._last_event[new.entity_id] = new.state
        attrs = new.attributes
        name_en = str(attrs.get("species_en") or "").strip()
        if name_en.lower() in IGNORED_SPECIES:
            return
        try:
            conf = float(attrs.get("confidence"))
            conf = conf / 100 if conf > 1 else conf
        except (TypeError, ValueError):
            conf = 1.0
        if conf < float(self.cfg.get(CONF_MIN_CONFIDENCE, DEFAULT_MIN_CONFIDENCE)):
            return
        self.record_visit(name_en, attrs.get("species"), new.entity_id, conf)

    @callback
    def record_visit(self, name_en: str, name_local: str | None, camera: str,
                     confidence: float = 1.0, when: datetime | None = None) -> None:
        now = (when or dt_util.now()).isoformat()
        prev = self.birds.get(name_en, {})
        sp = self.lookup(name_en)
        is_new = not prev
        self.birds[name_en] = {
            "name": name_en,
            "name_local": name_local or prev.get("name_local") or name_en,
            "scientific": sp["scientific"] if sp else prev.get("scientific"),
            "first_seen": prev.get("first_seen", now),
            "last_seen": now,
            "count": int(prev.get("count", 0)) + 1,
            "photo": prev.get("photo"),
            "photo_ts": prev.get("photo_ts"),
            "camera": camera,
        }
        self.last_visitor = name_en
        if is_new:
            self.last_new = name_en
            self.hass.bus.async_fire(EVENT_NEW_SPECIES, {
                "name": name_en, "name_local": self.birds[name_en]["name_local"],
                "scientific": self.birds[name_en]["scientific"], "camera": camera})
        self.hass.bus.async_fire(EVENT_VISIT, {
            "name": name_en, "camera": camera, "confidence": confidence, "new_species": is_new})
        self._changed()
        if image := find_image_entity(self.hass, camera):
            self.entry.async_create_background_task(
                self.hass, self._capture_photo(name_en, image), f"birddex photo {name_en}")

    async def _capture_photo(self, name_en: str, image_entity: str) -> None:
        """Wait for the camera's visit photo to refresh, then keep a copy."""
        changed = asyncio.Event()
        unsub = async_track_state_change_event(
            self.hass, [image_entity], lambda _e: changed.set())
        try:
            await asyncio.wait_for(changed.wait(), PHOTO_WAIT_SECONDS)
        except TimeoutError:
            _LOGGER.debug("No new photo from %s within %ss, using current one",
                          image_entity, PHOTO_WAIT_SECONDS)
        finally:
            unsub()
        try:
            img = await async_get_image(self.hass, image_entity)
        except HomeAssistantError as err:
            _LOGGER.warning("Birddex: could not get photo from %s: %s", image_entity, err)
            return
        slug = slugify(name_en)
        ts = dt_util.now()
        await self.hass.async_add_executor_job(self._write_photo, slug, ts, img.content)
        entry = self.birds.get(name_en)
        if entry:
            entry["photo"] = f"photos/{slug}.jpg"
            entry["photo_ts"] = ts.isoformat()
            self._changed()

    def _write_photo(self, slug: str, ts: datetime, content: bytes) -> None:
        (self.dir / "photos" / f"{slug}.jpg").write_bytes(content)
        arch = self.dir / "archive" / slug
        arch.mkdir(parents=True, exist_ok=True)
        (arch / f"{ts.strftime('%Y%m%d_%H%M%S')}.jpg").write_bytes(content)

    # ------------------------------------------------------------------ seen
    @callback
    def mark_seen(self, scientific: str, date: str | None = None, note: str = "") -> None:
        sp = next((s for s in self.dex.get("species", []) if s["scientific"] == scientific), None)
        self.seen[scientific] = {
            "date": date or dt_util.now().date().isoformat(),
            "note": note or "",
            "name": (sp or {}).get("names", {}).get("pl") or (sp or {}).get("names", {}).get("en") or scientific,
            "added": dt_util.now().isoformat(),
        }
        self._changed()

    @callback
    def unmark_seen(self, scientific: str) -> None:
        if self.seen.pop(scientific, None) is not None:
            self._changed()

    # ------------------------------------------------------------------- dex
    @callback
    def _check_dex_age(self, _now=None) -> None:
        gen = self.dex.get("generated")
        stale = True
        if gen:
            try:
                stale = datetime.now() - datetime.fromisoformat(gen) > timedelta(days=DEX_MAX_AGE_DAYS)
            except ValueError:
                stale = True
        area_changed = {k: v for k, v in (self.dex.get("area") or {}).items()} != self.area
        if (stale or area_changed or not self.dex.get("species")) and not self.building:
            self.async_start_build()

    @property
    def building(self) -> bool:
        return bool(self._build_task and not self._build_task.done())

    @callback
    def async_start_build(self) -> None:
        if self.building:
            return
        self._build_task = self.entry.async_create_background_task(
            self.hass, self._build(), "birddex dex build")

    async def _build(self) -> None:
        self.status = {"state": "building", "done": 0, "total": 0, "error": None}
        self._notify()

        def progress(done: int, total: int) -> None:
            self.status.update(done=done, total=total)
            if done % 10 == 0 or done == total:
                self._notify()

        try:
            a = self.area
            dex = await async_build_dex(
                self.hass, async_get_clientsession(self.hass),
                lat=a["lat"], lng=a["lng"], radius=a["radius_km"], since=a["since"],
                min_records=a["min_records"], ref_dir=self.dir / "ref", progress=progress)
            dex["area"] = a
            # keep Birda links the user added
            old = {s["scientific"]: s for s in self.dex.get("species", [])}
            for s in dex["species"]:
                if (o := old.get(s["scientific"])) and o.get("birda_url"):
                    s["birda_url"] = o["birda_url"]
            self.dex = dex
            self._reindex()
            for b in self.birds.values():  # attach scientific names to old visits
                if not b.get("scientific") and (sp := self.lookup(b["name"])):
                    b["scientific"] = sp["scientific"]
            await self._dex_store.async_save(dex)
            self.status = {"state": "idle", "done": len(dex["species"]),
                           "total": len(dex["species"]), "error": None,
                           "finished": dt_util.now().isoformat()}
            self._changed()
        except DexBuildError as err:
            _LOGGER.error("Birddex: building species list failed: %s", err)
            self.status = {"state": "error", "done": 0, "total": 0, "error": str(err)}
            self._notify()

    @callback
    def set_birda_url(self, scientific: str, url: str | None) -> None:
        for s in self.dex.get("species", []):
            if s["scientific"] == scientific:
                s["birda_url"] = url or None
                self._dex_store.async_delay_save(lambda: self.dex, 2)
                self._notify()
                return
        raise HomeAssistantError(f"{scientific} is not in the species list")

    # --------------------------------------------------------------- import
    async def async_import_legacy(
        self, sensor: str | None, seen_sensor: str | None,
        archive_dir: str | None, photos_dir: str | None,
    ) -> dict[str, int]:
        """Import data from the YAML version of Birddex and/or an archive folder."""
        result = {"birds_from_sensor": 0, "species_from_archive": 0, "seen": 0, "photos": 0}

        def merge(name: str, first: str, last: str, count: int, local: str | None = None):
            cur = self.birds.get(name)
            sp = self.lookup(name)
            if cur:
                cur["first_seen"] = min(cur["first_seen"], first)
                cur["last_seen"] = max(cur["last_seen"], last)
                cur["count"] = max(int(cur["count"]), count)
                if local and cur.get("name_local") == name:
                    cur["name_local"] = local
            else:
                self.birds[name] = {
                    "name": name, "name_local": local or name,
                    "scientific": sp["scientific"] if sp else None,
                    "first_seen": first, "last_seen": last, "count": count,
                    "photo": None, "photo_ts": None, "camera": None}

        if sensor and (st := self.hass.states.get(sensor)):
            for name, b in (st.attributes.get("birds") or {}).items():
                merge(b.get("name") or name, b.get("first_seen") or b.get("last_seen"),
                      b.get("last_seen"), int(b.get("count", 1)), b.get("name_local"))
                result["birds_from_sensor"] += 1

        if seen_sensor and (st := self.hass.states.get(seen_sensor)):
            for sci, s in (st.attributes.get("seen") or {}).items():
                self.seen.setdefault(sci, {"date": s.get("date"), "note": s.get("note", ""),
                                           "name": s.get("name", sci),
                                           "added": s.get("added") or dt_util.now().isoformat()})
                result["seen"] += 1

        slug_to_name = {slugify(n): n for n in self.birds}

        def scan() -> tuple[dict, dict]:
            arch: dict[str, list[str]] = {}
            if archive_dir and Path(archive_dir).is_dir():
                for d in Path(archive_dir).iterdir():
                    if d.is_dir():
                        files = sorted(f.stem for f in d.glob("*.jpg"))
                        if files:
                            arch[d.name] = files
                        dest = self.dir / "archive" / d.name
                        dest.mkdir(parents=True, exist_ok=True)
                        for f in d.glob("*.jpg"):
                            if not (dest / f.name).exists():
                                shutil.copy2(f, dest / f.name)
            photos = {}
            for slug in set(arch) | set(slug_to_name):
                src = None
                if photos_dir and (Path(photos_dir) / f"{slug}.jpg").is_file():
                    src = Path(photos_dir) / f"{slug}.jpg"
                elif slug in arch:
                    src = self.dir / "archive" / slug / f"{arch[slug][-1]}.jpg"
                if src:
                    shutil.copy2(src, self.dir / "photos" / f"{slug}.jpg")
                    photos[slug] = True
            return arch, photos

        arch, photos = await self.hass.async_add_executor_job(scan)
        tz = dt_util.get_default_time_zone()
        for slug, stamps in arch.items():
            try:
                times = [datetime.strptime(s, "%Y%m%d_%H%M%S").replace(tzinfo=tz).isoformat()
                         for s in stamps]
            except ValueError:
                continue
            sp = self.lookup(slug)
            name = slug_to_name.get(slug) or (sp["names"]["en"] if sp else slug.replace("_", " ").title())
            merge(name, times[0], times[-1], len(times))
            slug_to_name[slug] = name
            result["species_from_archive"] += 1
        for slug in photos:
            if (name := slug_to_name.get(slug)) and name in self.birds:
                self.birds[name]["photo"] = f"photos/{slug}.jpg"
                self.birds[name]["photo_ts"] = self.birds[name]["last_seen"]
                result["photos"] += 1
        self._changed()
        return result

    # ---------------------------------------------------------------- export
    def files_url(self, rel: str | None) -> str | None:
        return f"{FILES_URL}/{rel}" if rel else None
