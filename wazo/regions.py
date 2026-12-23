"""Regional species lists from iNaturalist, downloaded once when a region is chosen."""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.inaturalist.org/v1/"
BIRDS = 3
MIN_OBSERVATIONS = 20
# Below this, the list says more about the lack of observers than about the birds.
MIN_SPECIES = 100
# Common visitors of European feeders, offered in the album before their first visit.
FEEDER_BIRDS = (
    "Erithacus rubecula",
    "Parus major",
    "Cyanistes caeruleus",
    "Sitta europaea",
    "Fringilla coelebs",
    "Carduelis carduelis",
    "Chloris chloris",
    "Turdus merula",
    "Passer domesticus",
    "Dendrocopos major",
    "Garrulus glandarius",
    "Streptopelia decaocto",
    "Periparus ater",
    "Prunella modularis",
    "Sturnus vulgaris",
    "Spinus spinus",
    "Pyrrhula pyrrhula",
    "Aegithalos caudatus",
)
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
NAMES_FILE = Path(__file__).with_name("names.json")
LANGUAGES = ("fr", "en")


def _get(path: str, **params) -> dict:
    request = urllib.request.Request(
        f"{API}{path}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": "wazo (https://github.com/Tomarok/wazo)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def search(text: str) -> list[dict]:
    found = _get("places/autocomplete", q=text, per_page=10)["results"]
    return [{"id": place["id"], "name": place["display_name"]} for place in found]


def title(name: str) -> str:
    """Same look for every name: "mésange à tête noire" becomes "Mésange à Tête Noire"."""

    def capital(word: str) -> str:
        start = 2 if re.match(r"[dl]['’].", word) else 0
        return word[:start] + word[start : start + 1].upper() + word[start + 1 :]

    if "Ã" in name:  # A few iNaturalist names were saved with the wrong encoding.
        name = name.encode("latin-1", "ignore").decode("utf-8", "ignore")
    first, *others = name.split() or [""]
    return " ".join([capital(first), *(w if w in SMALL_WORDS else capital(w) for w in others)])


def download(region_id: int, target: Path) -> tuple[int, str]:
    """Save the species of a region, or of the closest larger one with enough records.

    Returns the number of species and the name of the area really used.
    """
    for place in _with_parents(region_id):
        species = _species(place["id"])
        if len(species) >= MIN_SPECIES:
            break
    else:
        raise ValueError("not enough bird records for this region")
    partial = target.with_suffix(".part")
    partial.write_text(json.dumps(species, ensure_ascii=False))
    partial.rename(target)
    return len(species), place["display_name"]


def _with_parents(region_id: int) -> list[dict]:
    """The place, then the ones containing it, from the smallest to the largest."""
    place = _get(f"places/{region_id}")["results"][0]
    parents = [i for i in place.get("ancestor_place_ids") or [] if i != region_id]
    if not parents:
        return [place, *_around(place)]
    found = {p["id"]: p for p in _get("places/" + ",".join(map(str, parents)))["results"]}
    return [place] + [found[i] for i in reversed(parents) if i in found]


def _around(place: dict) -> list[dict]:
    """Official areas around a place drawn by a user, from the smallest to the largest."""
    if not place.get("location"):
        return []
    latitude, longitude = map(float, place["location"].split(","))
    nearby = _get(
        "places/nearby",
        nelat=latitude + 0.01,
        nelng=longitude + 0.01,
        swlat=latitude - 0.01,
        swlng=longitude - 0.01,
    )["results"]["standard"]
    return sorted(nearby, key=lambda area: area.get("bbox_area") or float("inf"))


def _species(region_id: int) -> dict[str, dict[str, str]]:
    species: dict[str, dict[str, str]] = {}
    for language in LANGUAGES:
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
                if row["count"] >= MIN_OBSERVATIONS:
                    taxon = row["taxon"]
                    name = taxon.get("preferred_common_name") or taxon["name"]
                    species.setdefault(taxon["name"], {})[language] = name
            if len(results) < 500 or results[-1]["count"] < MIN_OBSERVATIONS:
                break
            page += 1
    return species


def load(path: Path) -> dict[str, dict[str, str]]:
    return json.loads(path.read_text()) if path.exists() else {}
