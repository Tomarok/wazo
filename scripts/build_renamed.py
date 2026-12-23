"""Rebuild wazo/renamed.json: {name used by iNaturalist today: name known by the model}.

Usage: uv run python scripts/build_renamed.py path/to/inat_bird_labels.txt
"""

import json
import sys
import time
from pathlib import Path

from wazo.classifier import parse_label
from wazo.regions import BIRDS, RENAMED_FILE, _get

# Moved to another genus with a new spelling, which the search does not match exactly.
MANUAL = {"Ardea ibis": "Bubulcus ibis"}


def main() -> None:
    lines = Path(sys.argv[1]).read_text().splitlines()
    known = {name for name, _ in map(parse_label, lines) if name not in ("", "background")}
    current: set[str] = set()
    for page in range(1, 21):
        rows = _get("observations/species_counts", taxon_id=BIRDS, per_page=500, page=page)
        current |= {row["taxon"]["name"] for row in rows["results"]}
        if len(rows["results"]) < 500:
            break
        time.sleep(1)

    renamed: dict[str, str] = {}
    for name in sorted(known - current):
        rows = _get("taxa", q=name, taxon_id=BIRDS, rank="species", per_page=10)["results"]
        # Only an exact former name counts: a similar one may be another bird.
        found = [r for r in rows if r.get("matched_term") == name and r["name"] not in known]
        if found:
            renamed[max(found, key=lambda r: r["observations_count"])["name"]] = name
        else:
            print("no current name for", name)
        time.sleep(1)
    renamed |= MANUAL
    RENAMED_FILE.write_text(json.dumps(renamed, ensure_ascii=False, indent=0) + "\n")
    print(len(renamed), "renamed species")


if __name__ == "__main__":
    main()
