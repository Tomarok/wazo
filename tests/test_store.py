import sqlite3
import time

import pytest

from wazo.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)


def add(store, age_days, favorite=0, size=0):
    at = time.time() - age_days * 86400
    visit_id = store.add_visit(at, at + 5)
    store.execute(
        "UPDATE visits SET favorite = ?, bytes = ? WHERE id = ?", favorite, size, visit_id
    )
    store.clip_path(visit_id).write_bytes(b"clip")
    return visit_id


def test_retention_deletes_old_visits_but_never_favorites(store):
    recent, old, favorite = add(store, 1), add(store, 40), add(store, 40, favorite=1)
    assert store.apply_retention() == 1
    assert [row["id"] for row in store.query("SELECT id FROM visits ORDER BY id")] == [
        recent,
        favorite,
    ]
    assert not store.clip_path(old).exists()
    assert store.clip_path(favorite).exists()


def test_unlimited_retention_keeps_everything(store):
    store.save_settings({"retention_days": None})
    add(store, 4000)
    assert store.apply_retention() == 0


def test_disk_limit_removes_the_oldest_first(store):
    store.save_settings({"retention_days": None, "max_gigabytes": 2})
    favorite = add(store, 9, favorite=1, size=1_000_000_000)
    oldest, newest = add(store, 8, size=1_000_000_000), add(store, 1, size=1_000_000_000)
    assert store.expired_visits(None, 2) == [oldest]
    store.apply_retention()
    assert store.visit(favorite) and store.visit(newest) and not store.visit(oldest)


def test_unknown_setting_is_rejected(store):
    with pytest.raises(KeyError):
        store.save_settings({"typo": 1})


def test_a_visit_number_is_never_used_again(tmp_path):
    store = Store(tmp_path)
    first = store.add_visit(1_800_000_000.5, 1_800_000_009)
    second = store.add_visit(1_800_000_000.9, 1_800_000_009)
    assert second > first
    store.delete_visit(first)
    store.delete_visit(second)
    assert store.add_visit(1_800_000_060, 1_800_000_070) > second


def test_an_older_database_gets_the_place_of_the_bird(tmp_path):
    db = sqlite3.connect(tmp_path / "wazo.db")
    db.execute(
        "CREATE TABLE visits (id INTEGER PRIMARY KEY, started_at REAL, ended_at REAL, "
        "species TEXT, score REAL, suggestions TEXT DEFAULT '[]', corrected INTEGER DEFAULT 0, "
        "favorite INTEGER DEFAULT 0, bytes INTEGER DEFAULT 0)"
    )
    db.execute("INSERT INTO visits (id, started_at, ended_at) VALUES (7, 1, 2)")
    db.commit()
    db.close()
    assert Store(tmp_path).visit(7)["box"] is None
    assert Store(tmp_path).visit(7)["started_at"] == 1
