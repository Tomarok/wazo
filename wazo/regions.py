"""Regional species lists from iNaturalist, downloaded once when a region is chosen."""

import json
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.inaturalist.org/v1/"
BIRDS = 3
MIN_OBSERVATIONS = 20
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


def download(region_id: int, target: Path) -> int:
    """Save {scientific name: {language: common name}} for a region."""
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
    if not species:
        raise ValueError("no bird species known for this region")
    partial = target.with_suffix(".part")
    partial.write_text(json.dumps(species, ensure_ascii=False))
    partial.rename(target)
    return len(species)


def load(path: Path) -> dict[str, dict[str, str]]:
    return json.loads(path.read_text()) if path.exists() else {}
