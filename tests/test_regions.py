import json

import pytest

from wazo import regions

PLACES = {
    1: {"id": 1, "display_name": "Country", "ancestor_place_ids": [1]},
    2: {"id": 2, "display_name": "County", "ancestor_place_ids": [1, 2]},
    3: {"id": 3, "display_name": "Town", "ancestor_place_ids": [1, 2, 3]},
}


def fake_api(species_by_place):
    def get(path, **params):
        if path.startswith("places/"):
            ids = map(int, path.removeprefix("places/").split(","))
            return {"results": [PLACES[i] for i in ids]}
        total = species_by_place[params["place_id"]]
        rows = [{"count": 50, "taxon": {"name": f"Avis {i}"}} for i in range(total)]
        start = (params["page"] - 1) * params["per_page"]
        return {"results": rows[start : start + params["per_page"]]}

    return get


def test_a_town_uses_the_closest_area_with_enough_birds(monkeypatch, tmp_path):
    monkeypatch.setattr(regions, "_get", fake_api({1: 400, 2: 150, 3: 4}))
    target = tmp_path / "region.json"
    assert regions.download(3, target) == (150, "County")
    assert len(json.loads(target.read_text())) == 150


def test_a_hand_drawn_area_uses_the_official_ones_around_it(monkeypatch, tmp_path):
    drawn = {"id": 9, "display_name": "Drawn", "location": "43.6,1.4"}
    official = [PLACES[1] | {"bbox_area": 90}, PLACES[2] | {"bbox_area": 2}]
    listing = fake_api({1: 400, 2: 150, 9: 4})

    def get(path, **params):
        if path == "places/9":
            return {"results": [drawn]}
        if path == "places/nearby":
            return {"results": {"standard": official}}
        return listing(path, **params)

    monkeypatch.setattr(regions, "_get", get)
    assert regions.download(9, tmp_path / "region.json") == (150, "County")


def test_renamed_birds_keep_the_name_known_by_the_model(monkeypatch, tmp_path):
    listing = fake_api({1: 150})

    def get(path, **params):
        answer = listing(path, **params)
        if "place_id" in params:
            answer["results"][0]["taxon"]["name"] = "Coloeus monedula"
        return answer

    monkeypatch.setattr(regions, "_get", get)
    regions.download(1, tmp_path / "region.json")
    assert "Corvus monedula" in regions.load(tmp_path / "region.json")
    assert regions.load(tmp_path / "region_counts.json")["Corvus monedula"] == 50


def test_rarity_levels():
    counts = {"a": 90_000, "b": 500, "c": 100, "d": 10, "e": 3}
    levels = [regions.rarity(name, counts) for name in "abcdex"]
    assert levels == ["very_common", "common", "uncommon", "rare", "very_rare", "unseen"]
    assert regions.rarity("a", {}) is None


def test_a_region_without_records_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(regions, "_get", fake_api({1: 0, 2: 0, 3: 0}))
    with pytest.raises(ValueError):
        regions.download(3, tmp_path / "region.json")
    assert not (tmp_path / "region.json").exists()


def test_names_are_written_in_title_case():
    assert regions.title("cardinal rouge") == "Cardinal Rouge"
    assert regions.title("Mésange à tête noire") == "Mésange à Tête Noire"
    assert regions.title("engoulevent d'Amérique") == "Engoulevent d'Amérique"
    assert regions.title("Garrot à oeil d'or") == "Garrot à Oeil d'Or"
    assert regions.title("pie-griÃ¨che grise") == "Pie-grièche Grise"
    assert regions.title("épervier de Cooper") == "Épervier de Cooper"


def test_french_names_are_bundled():
    names = regions.load(regions.NAMES_FILE)
    assert names["Cyanistes caeruleus"]["fr"] == "Mésange bleue"
    assert sum("fr" in found for found in names.values()) > 0.95 * len(names)
