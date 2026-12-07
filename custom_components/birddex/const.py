"""Constants for Birddex."""

DOMAIN = "birddex"
VERSION = "0.1.2"

# config keys
CONF_EVENT_ENTITIES = "event_entities"
CONF_LANGUAGE = "language"
CONF_RADIUS = "radius"
CONF_SINCE = "since"
CONF_MIN_RECORDS = "min_records"
CONF_MIN_CONFIDENCE = "min_confidence"

LANG_AUTO = "auto"
LANGUAGES = [LANG_AUTO, "pl", "en"]

DEFAULT_RADIUS = 25
DEFAULT_SINCE = 2015
DEFAULT_MIN_RECORDS = 3
DEFAULT_MIN_CONFIDENCE = 0.6

# storage / urls
STORAGE_VERSION = 1
STORAGE_COLLECTION = f"{DOMAIN}.collection"
STORAGE_DEX = f"{DOMAIN}.dex"
DATA_DIR = "birddex"  # under /config
FILES_URL = "/birddex_files"
FRONTEND_URL = "/birddex_frontend"
PANEL_URL = "birddex"
PANEL_COMPONENT = "birddex-panel"

DEX_MAX_AGE_DAYS = 30
PHOTO_WAIT_SECONDS = 60

EVENT_NEW_SPECIES = f"{DOMAIN}_new_species"
EVENT_VISIT = f"{DOMAIN}_visit"

GBIF_URL = "https://api.gbif.org/v1"
BIRDNET_URL = "https://birdnet.cornell.edu/taxonomy"
USER_AGENT = f"ha-birddex/{VERSION} (Home Assistant integration; github.com/rybek/ha-birddex)"

# Birds that realistically come to a feeder or garden in Central Europe.
FEEDER_SPECIES = {
    "Cyanistes caeruleus", "Parus major", "Periparus ater", "Poecile palustris",
    "Poecile montanus", "Lophophanes cristatus", "Aegithalos caudatus",
    "Sitta europaea", "Certhia familiaris", "Certhia brachydactyla",
    "Dendrocopos major", "Dryobates minor", "Dendrocoptes medius",
    "Passer domesticus", "Passer montanus", "Fringilla coelebs",
    "Fringilla montifringilla", "Chloris chloris", "Carduelis carduelis",
    "Spinus spinus", "Pyrrhula pyrrhula", "Coccothraustes coccothraustes",
    "Linaria cannabina", "Acanthis flammea", "Serinus serinus",
    "Emberiza citrinella", "Erithacus rubecula", "Turdus merula",
    "Turdus pilaris", "Turdus philomelos", "Turdus iliacus", "Prunella modularis",
    "Troglodytes troglodytes", "Garrulus glandarius", "Pica pica",
    "Coloeus monedula", "Columba palumbus", "Streptopelia decaocto",
    "Sturnus vulgaris", "Bombycilla garrulus", "Phoenicurus ochruros",
    "Accipiter nisus",
}

TIERS = [(0.25, "common"), (0.60, "uncommon"), (0.85, "rare"), (1.01, "legendary")]
