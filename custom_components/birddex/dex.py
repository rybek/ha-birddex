"""Build the local species list (the "dex").

GBIF          -> which bird species were recorded around the home, how often
BirdNET+      -> Polish/English names, descriptions, reference photo + credits
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
import logging
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import quote

import aiohttp

from .const import BIRDNET_URL, FEEDER_SPECIES, GBIF_URL, TIERS, USER_AGENT

_LOGGER = logging.getLogger(__name__)

HEADERS = {"User-Agent": USER_AGENT}
TIMEOUT = aiohttp.ClientTimeout(total=60)


class DexBuildError(Exception):
    """Raised when the species list cannot be built."""


async def _get_json(session: aiohttp.ClientSession, url: str, params=None, retries=3):
    for attempt in range(retries):
        try:
            async with session.get(url, params=params, headers=HEADERS, timeout=TIMEOUT) as r:
                if r.status == 404:
                    return None
                r.raise_for_status()
                return await r.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            if attempt == retries - 1:
                raise DexBuildError(f"{url}: {err}") from err
            await asyncio.sleep(2 * (attempt + 1))
    return None


async def _get_bytes(session: aiohttp.ClientSession, url: str):
    try:
        async with session.get(url, headers=HEADERS, timeout=TIMEOUT) as r:
            if r.status != 200:
                return None, None
            return await r.read(), r.headers.get("Content-Type", "")
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return None, None


def tier_for(rank: int, total: int) -> str:
    share = (rank + 1) / max(total, 1)
    for limit, name in TIERS:
        if share <= limit:
            return name
    return "legendary"


async def async_build_dex(
    hass,
    session: aiohttp.ClientSession,
    *,
    lat: float,
    lng: float,
    radius: float,
    since: int,
    min_records: int,
    ref_dir: Path,
    progress: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Return the dex dict. Reference photos are written to ref_dir."""
    data = await _get_json(session, f"{GBIF_URL}/occurrence/search", {
        "taxonKey": 212,  # Aves
        "geoDistance": f"{lat},{lng},{radius}km",
        "year": f"{since},{datetime.now().year}",
        "occurrenceStatus": "PRESENT",
        "hasGeospatialIssue": "false",
        "limit": 0,
        "facet": "speciesKey",
        "facetLimit": 1000,
    })
    if not data:
        raise DexBuildError("GBIF returned no data")
    counts = data["facets"][0]["counts"] if data.get("facets") else []
    species = sorted(
        ((int(c["name"]), int(c["count"])) for c in counts if int(c["count"]) >= min_records),
        key=lambda s: -s[1],
    )
    total = len(species)
    _LOGGER.info("Birddex: GBIF %s records, %s species kept", data.get("count"), total)

    await hass.async_add_executor_job(lambda: ref_dir.mkdir(parents=True, exist_ok=True))
    sem = asyncio.Semaphore(4)
    done = 0
    missing: list[str] = []

    async def one(rank: int, key: int, count: int):
        nonlocal done
        async with sem:
            try:
                g = await _get_json(session, f"{GBIF_URL}/species/{key}") or {}
                sci = g.get("canonicalName") or g.get("species")
                if not sci:
                    return None
                rec = await _get_json(
                    session, f"{BIRDNET_URL}/api/species/{quote(sci)}",
                    {"locale": "pl,en", "fallback": "false",
                     "exclude": "models,audioset_path,audioset_id,parent"},
                )
                if not rec or rec.get("found") is False:
                    missing.append(sci)
                    return None
                return await _entry(hass, session, rec, sci, key, count, rank, total, ref_dir)
            finally:
                done += 1
                if progress:
                    progress(done, total)

    results = await asyncio.gather(*(one(i, k, c) for i, (k, c) in enumerate(species)))
    entries = [e for e in results if e]
    entries.sort(key=lambda e: (not e["feeder"], e["order"] or "", e["family"] or "", e["scientific"]))
    for i, e in enumerate(entries, 1):
        e["no"] = i

    return {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "area": {"lat": lat, "lng": lng, "radius_km": radius, "since": since,
                 "min_records": min_records},
        "gbif_records": data.get("count"),
        "species": entries,
        "not_found": sorted(missing),
    }


async def _entry(hass, session, rec, sci, key, count, rank, total, ref_dir: Path):
    names = rec.get("common_names") or {}
    descs = rec.get("descriptions") or {}
    img = rec.get("image") or {}
    canonical = rec.get("scientific_name") or sci
    bn_id = rec.get("birdnet_id") or canonical.replace(" ", "_")
    en_names = {n for n in (rec.get("common_name"), rec.get("common_name_alt"), names.get("en")) if n}
    en_names |= set(rec.get("common_name_aliases") or [])

    image = None
    if url := img.get("medium"):
        body, ctype = await _get_bytes(session, url)
        if body:
            ext = mimetypes.guess_extension((ctype or "").split(";")[0].strip()) or ".jpg"
            ext = ".jpg" if ext in (".jpe", ".jpeg") else ext
            fname = f"{bn_id}{ext}"
            await hass.async_add_executor_job((ref_dir / fname).write_bytes, body)
            image = f"ref/{fname}"

    wiki = rec.get("wikipedia_urls") or {}
    return {
        "no": 0,
        "scientific": canonical,
        "birdnet_id": bn_id,
        "gbif_key": key,
        "names": {"pl": names.get("pl"), "en": rec.get("common_name") or names.get("en")},
        "desc": {"pl": descs.get("pl"), "en": descs.get("en")},
        "wikipedia": {"pl": wiki.get("pl"), "en": wiki.get("en")},
        "match_names": sorted({n.strip().lower() for n in en_names | {canonical}}),
        "order": rec.get("order"),
        "family": rec.get("family"),
        "image": image,
        "image_credit": {k: img.get(k) for k in ("author", "license", "source")},
        "local_records": count,
        "tier": tier_for(rank, total),
        "feeder": canonical in FEEDER_SPECIES or sci in FEEDER_SPECIES,
        "birda_url": None,
    }
