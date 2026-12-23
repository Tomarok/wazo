"""Rebuild wazo/names.json: common names of every species the model knows.

Usage: uv run python scripts/build_names.py path/to/inat_bird_labels.txt
"""

import json
import sys
import time
from pathlib import Path

from wazo.classifier import parse_label
from wazo.regions import BIRDS, LANGUAGES, _get

TARGET = Path(__file__).resolve().parent.parent / "wazo" / "names.json"


def main() -> None:
    lines = Path(sys.argv[1]).read_text().splitlines()
    wanted = {name for name, _ in map(parse_label, lines) if name not in ("", "background")}
    names: dict[str, dict[str, str]] = {name: {} for name in sorted(wanted)}

    def keep(taxon: dict, name: str, language: str) -> None:
        if common := taxon.get("preferred_common_name"):
            names[name][language] = common

    for language in LANGUAGES:
        for page in range(1, 30):
            rows = _get(
                "observations/species_counts",
                taxon_id=BIRDS,
                locale=language,
                per_page=500,
                page=page,
            )["results"]
            for row in rows:
                if row["taxon"]["name"] in names:
                    keep(row["taxon"], row["taxon"]["name"], language)
            if len(rows) < 500:
                break
            time.sleep(1)
        # Species renamed since the model was trained are found by their former name.
        for name in [name for name, found in names.items() if language not in found]:
            rows = _get("taxa", q=name, taxon_id=BIRDS, locale=language, per_page=1)["results"]
            if rows:
                keep(rows[0], name, language)
            time.sleep(1)

    TARGET.write_text(json.dumps(names, ensure_ascii=False, indent=0) + "\n")
    for language in LANGUAGES:
        print(language, sum(language in found for found in names.values()), "of", len(names))


if __name__ == "__main__":
    main()
