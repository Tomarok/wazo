import json

import pytest

from wazo import regions

AREAS = [
    {"id": 1, "name": "Country", "bbox_area": 90},
    {"id": 2, "name": "County", "bbox_area": 2},
    {"id": 3, "name": "Town", "bbox_area": 0.1},
]


def fake_api(species_by_place):
    def get(path, **params):
        if path == "places/nearby":
            areas = [area for area in AREAS if area["id"] in species_by_place]
            return {"results": {"standard": areas}}
        total = species_by_place[params["place_id"]]
        rows = [{"count": 50, "taxon": {"name": f"Avis {i}"}} for i in range(total)]
        start = (params["page"] - 1) * params["per_page"]
        return {"results": rows[start : start + params["per_page"]]}

    return get


def test_a_town_uses_the_closest_area_with_enough_birds(monkeypatch, tmp_path):
    monkeypatch.setattr(regions, "_get", fake_api({1: 400, 2: 150, 3: 4}))
    target = tmp_path / "region.json"
    assert regions.download(43.6, 1.4, target) == {"id": 2, "name": "County"}
    assert len(json.loads(target.read_text())) == 150


def test_only_towns_are_suggested(monkeypatch):
    town = {
        "name": "Toulouse",
        "feature_code": "PPLA",
        "latitude": 43.6,
        "longitude": 1.4,
        "admin1": "Occitanie",
        "admin2": "Haute-Garonne",
        "country": "France",
    }
    airport = town | {"feature_code": "AIRP"}
    monkeypatch.setattr(regions, "_fetch", lambda url, **params: {"results": [airport, town]})
    assert regions.towns("toul", "fr") == [
        {
            "name": "Toulouse",
            "detail": "Haute-Garonne, Occitanie, France",
            "latitude": 43.6,
            "longitude": 1.4,
        }
    ]


def test_renamed_birds_keep_the_name_known_by_the_model(monkeypatch, tmp_path):
    listing = fake_api({1: 150})

    def get(path, **params):
        answer = listing(path, **params)
        if "place_id" in params:
            answer["results"][0]["taxon"]["name"] = "Coloeus monedula"
        return answer

    monkeypatch.setattr(regions, "_get", get)
    regions.download(43.6, 1.4, tmp_path / "region.json")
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
        regions.download(43.6, 1.4, tmp_path / "region.json")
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
