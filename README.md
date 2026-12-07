# Birddex 🐦

Collect the birds visiting your **Birdfy** feeder camera in Home Assistant.

Birddex builds the list of bird species recorded around your home and turns it into a
collection: every bird your feeder camera catches gets **your own feeder photo**, birds you
see through binoculars can be marked as **seen**, and the rest wait, greyed out, to be caught.

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rybek&repository=ha-birddex&category=integration)

> Unofficial project, not affiliated with Birdfy / Netvue.

## Features

- **Sidebar panel** with all local species: Feeder / All / Caught / Seen / To catch tabs,
  search, sorting, rarity tiers (common → legendary), progress bar.
- **Automatic capture**: every visit is counted and the visit photo is saved per species
  (latest photo + a timestamped archive).
- **👁 "I saw it" button** for birds seen without the camera (date + note).
- **Local species list** from [GBIF](https://www.gbif.org) records around you (includes eBird,
  iNaturalist, Birda and observation.org data), refreshed monthly.
- **Names, descriptions and reference photos** from
  [BirdNET+ Taxonomy](https://birdnet.cornell.edu/taxonomy), in **Polish and English**.
- **Sensors** for dashboards and automations, and a `birddex_new_species` event
  (e.g. "New bird caught!" notifications).

## Requirements

- Home Assistant 2025.6 or newer
- A Birdfy feeder camera set up with the [ha-birdfy](https://github.com/adkulik/ha-birdfy)
  integration, providing `event.<camera>_bird_visit` and a visit photo `image` entity.

## Installation

1. Click the button above, or in HACS → ⋮ → *Custom repositories* add
   `https://github.com/rybek/ha-birddex` as *Integration*.
2. Install **Birddex** and restart Home Assistant.
3. Settings → Devices & services → **Add integration** → *Birddex*.
4. Pick your Birdfy visit event(s), the language and your area. That's it.

Birddex then downloads the species list in the background (a few minutes; progress is
shown in the panel and in `sensor.birddex_species_list`). **Birddex** appears in the sidebar.

## Configuration

| Option | Default | |
|---|---|---|
| Birdfy visit events | all `event.*_bird_visit` | one or more cameras; the photo entity is found automatically |
| Language | Automatic | Polski / English / Automatic (follows each user's HA language) |
| Latitude, longitude | your HA home | centre of the local species list |
| Area radius | 25 km | |
| Minimum confidence *(options)* | 0.6 | visits recognised with lower confidence are ignored |
| Records since year *(options)* | 2015 | |
| Minimum records per species *(options)* | 3 | drops one-off vagrants |

Change them later under the integration's **Configure** button.

## Dashboard card

Birddex adds a `custom:birddex-card` to every dashboard automatically (no resource to add).
Find it as **Birddex** in the card picker, or in YAML:

```yaml
type: custom:birddex-card
show: caught        # caught | collected (caught + seen) | seen | feeder (all feeder birds, uncaught greyed out)
sort: recent        # recent | visits | number
limit: 9
columns: 3
title: Birddex      # optional
show_header: true
```

Clicking the card opens the Birddex panel.

## Entities and events

| Entity | |
|---|---|
| `sensor.birddex_species_caught` | species caught by the camera; attributes: species in area, collected, feeder progress, last visitor, last new species, total visits, and `birds` (each caught bird with names, visits, first/last visit and photo URL, newest first; not stored in history) |
| `sensor.birddex_species_seen` | species marked as seen |
| `sensor.birddex_species_list` | `idle` / `building` / `error`, with progress and area |

Events: `birddex_visit` (every counted visit) and `birddex_new_species` (first visit of a species).

```yaml
# Example: phone notification for a new species
triggers:
  - trigger: event
    event_type: birddex_new_species
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "New bird in the Birddex!"
      message: "{{ trigger.event.data.name_local }}"
```

## Services

| Service | |
|---|---|
| `birddex.mark_seen` | mark (or unmark with `seen: false`) a species as seen |
| `birddex.rebuild_species_list` | download the species list again |
| `birddex.set_birda_link` | link a species to its [Birda](https://app.birda.org) species guide page |
| `birddex.import_legacy` | one-time import of history (see below) |

## Importing history

If you used the earlier YAML version of Birddex, or have a folder of archived visit photos
(`<archive>/<species_slug>/YYYYMMDD_HHMMSS.jpg`), run once in Developer tools → Actions:

```yaml
action: birddex.import_legacy
data:
  sensor: sensor.birddex              # old YAML visits sensor (optional)
  seen_sensor: sensor.birddex_seen    # old YAML "seen" sensor (optional)
  archive_folder: /config/www/images/archive
  photos_folder: /config/www/images
```

It merges visits, counts and first/last visit dates, copies photos, and returns a summary.
Afterwards you can remove the old YAML template sensors, script and automation.

## Where files are stored

- Collection and species list: `/config/.storage/birddex.*`
- Photos: `/config/birddex/photos/`, archive `/config/birddex/archive/`, reference photos `/config/birddex/ref/`

Photos are served at `/birddex_files/…` without login (like `/local/`), so the panel can show
them. If your Home Assistant is reachable from the internet, so are these photos for anyone who
knows the address.

## Data and credits

- Occurrence data: GBIF.org (downloaded by your Home Assistant, cited per GBIF terms).
- Names, descriptions, reference photo links: BirdNET+ Taxonomy, CC BY-SA 4.0.
  Each reference photo keeps its own author and licence, shown in the panel.
- Feeder-bird list and rarity tiers: Birddex.

No bird data is stored in this repository; each installation downloads it.

## Icon

The integration icon ships in `custom_components/birddex/brand/` and shows in Home Assistant 2026.3 and newer.

## Development

```sh
pip install -r requirements_test.txt
pytest
```

## License

MIT
