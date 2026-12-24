"""Regional species lists from iNaturalist, downloaded once when a region is chosen."""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.inaturalist.org/v1/"
HEADERS = {"User-Agent": "wazo (https://github.com/Tomarok/wazo)"}
TOWNS = "https://geocoding-api.open-meteo.com/v1/search"
BIRDS = 3
MIN_OBSERVATIONS = 20
# Below this, the list says more about the lack of observers than about the birds.
MIN_SPECIES = 100
# Smallest share of all the bird records of the region for each level.
RARITY = (("very_common", 0.01), ("common", 0.0025), ("uncommon", 0.0005))
SMALL_WORDS = {
    "à",
    "au",
    "aux",
    "de",
    "des",
    "du",
    "en",
    "et",
    "la",
    "le",
    "les",
    "of",
    "the",
    "and",
}
RENAMED_FILE = Path(__file__).with_name("renamed.json")
NAMES_FILE = Path(__file__).with_name("names.json")
LANGUAGES = ("fr", "en")


def _get(path: str, **params) -> dict:
    return fetch(f"{API}{path}", **params)


def fetch(url: str, **params) -> dict:
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers=HEADERS,
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def towns(text: str, language: str) -> list[dict]:
    """Towns matching a name or a postcode, the largest first."""
    found = fetch(TOWNS, name=text, count=10, language=language).get("results", [])
    towns = []
    for place in found:
        if not place.get("feature_code", "").startswith("PPL"):
            continue
        around = dict.fromkeys(place.get(key) for key in ("admin2", "admin1", "country"))
        towns.append(
            {
                "name": place["name"],
                "detail": ", ".join(name for name in around if name and name != place["name"]),
                "latitude": place["latitude"],
                "longitude": place["longitude"],
            }
        )
    return towns[:6]


def title(name: str) -> str:
    """Same look for every name: "mésange à tête noire" becomes "Mésange à Tête Noire"."""

    def capital(word: str) -> str:
        start = 2 if re.match(r"[dl]['’].", word) else 0
        return word[:start] + word[start : start + 1].upper() + word[start + 1 :]

    if "Ã" in name:  # A few iNaturalist names were saved with the wrong encoding.
        name = name.encode("latin-1", "ignore").decode("utf-8", "ignore")
    first, *others = name.split() or [""]
    return " ".join([capital(first), *(w if w in SMALL_WORDS else capital(w) for w in others)])


def download(latitude: float, longitude: float, target: Path) -> dict:
    """Save the species of the smallest official area around a point with enough records.

    The number of records per species is saved next to it, to tell how rare a bird is.
    Returns the area used.
    """
    for place in _around(latitude, longitude):
        species, counts = _species(place["id"])
        if len(species) >= MIN_SPECIES:
            break
    else:
        raise ValueError("not enough bird records for this region")
    for path, content in ((counts_file(target), counts), (target, species)):
        partial = path.with_suffix(".part")
        partial.write_text(json.dumps(content, ensure_ascii=False))
        partial.rename(path)
    return {"id": place["id"], "name": place["name"]}


def most_seen(species: dict[str, dict], counts: dict[str, int], count: int = 5) -> list[str]:
    return sorted(species, key=lambda name: counts.get(name, 0), reverse=True)[:count]


def counts_file(region_file: Path) -> Path:
    return region_file.with_name("region_counts.json")


def rarity(species: str, counts: dict[str, int]) -> str | None:
    """How often a bird is recorded in the region, None when no region is set."""
    if not counts:
        return None
    count = counts.get(species, 0)
    if not count:
        return "unseen"
    share = count / sum(counts.values())
    if count < 5 or share < 0.00005:
        return "very_rare"
    for level, minimum in RARITY:
        if share >= minimum:
            return level
    return "rare"


def _around(latitude: float, longitude: float) -> list[dict]:
    """Official areas around a point, from the smallest to the largest."""
    nearby = _get(
        "places/nearby",
        nelat=latitude + 0.01,
        nelng=longitude + 0.01,
        swlat=latitude - 0.01,
        swlng=longitude - 0.01,
    )["results"]["standard"]
    return sorted(nearby, key=lambda area: area.get("bbox_area") or float("inf"))


def _species(region_id: int) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    species: dict[str, dict[str, str]] = {}
    counts: dict[str, int] = {}
    renamed = load(RENAMED_FILE)
    for language in LANGUAGES:
        first = language == LANGUAGES[0]
        page = 1
        while True:
            results = _get(
                "observations/species_counts",
                place_id=region_id,
                taxon_id=BIRDS,
                quality_grade="research",
                locale=language,
                per_page=500,
                page=page,
            )["results"]
            for row in results:
                taxon = row["taxon"]
                # The model may know the bird by a former name.
                key = renamed.get(taxon["name"], taxon["name"])
                if first:
                    counts[key] = counts.get(key, 0) + row["count"]
                if row["count"] >= MIN_OBSERVATIONS:
                    name = taxon.get("preferred_common_name") or taxon["name"]
                    species.setdefault(key, {})[language] = name
            if len(results) < 500 or (not first and results[-1]["count"] < MIN_OBSERVATIONS):
                break
            page += 1
    return species, counts


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}
