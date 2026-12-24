"""SQLite storage. One connection guarded by a lock: Wazo is a single process."""

import json
import sqlite3
import threading
import time
from pathlib import Path

from .motion import Box

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin', 'viewer')),
  notify TEXT NOT NULL DEFAULT '{"mode": "new_species"}',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS password_resets (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  code_hash TEXT NOT NULL,
  expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS subscriptions (
  endpoint TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS seen_species (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  species TEXT NOT NULL,
  PRIMARY KEY (user_id, species)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY,
  started_at REAL NOT NULL,
  ended_at REAL NOT NULL,
  species TEXT,
  score REAL,
  suggestions TEXT NOT NULL DEFAULT '[]',
  corrected INTEGER NOT NULL DEFAULT 0,
  favorite INTEGER NOT NULL DEFAULT 0,
  bytes INTEGER NOT NULL DEFAULT 0,
  box TEXT  -- Where the bird is in the photo. NULL until it was looked for.
);
CREATE INDEX IF NOT EXISTS visits_started ON visits(started_at);
CREATE INDEX IF NOT EXISTS visits_species ON visits(species, started_at);
"""

DEFAULTS = {
    "camera_url": "",
    "region": None,
    "min_score": 0.6,
    "retention_days": 30,  # None keeps everything.
    "max_gigabytes": None,
}


class Store:
    def __init__(self, directory: Path):
        self.directory = directory
        self.media = directory / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(directory / "wazo.db", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)
        if "box" not in {row["name"] for row in self.query("PRAGMA table_info(visits)")}:
            self.execute("ALTER TABLE visits ADD COLUMN box TEXT")

    def query(self, sql: str, *args) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self._db.execute(sql, args)]

    def execute(self, sql: str, *args) -> sqlite3.Cursor:
        with self._lock, self._db:
            return self._db.execute(sql, args)

    # Settings

    def settings(self) -> dict:
        saved = {
            row["key"]: json.loads(row["value"]) for row in self.query("SELECT * FROM settings")
        }
        return DEFAULTS | {key: value for key, value in saved.items() if key in DEFAULTS}

    def save_settings(self, values: dict) -> None:
        unknown = values.keys() - DEFAULTS.keys()
        if unknown:
            raise KeyError(f"unknown settings: {sorted(unknown)}")
        with self._lock, self._db:
            self._db.executemany(
                "INSERT INTO settings VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                [(key, json.dumps(value)) for key, value in values.items()],
            )

    # Visits

    def clip_path(self, visit_id: int) -> Path:
        return self.media / f"{visit_id}.mp4"

    def photo_path(self, visit_id: int) -> Path:
        return self.media / f"{visit_id}.jpg"

    def add_visit(self, started_at: float, ended_at: float) -> int:
        # Numbered by time, so that a number is never used again after a deletion: phones
        # keep the photos of a visit for a day, and notifications link to its number.
        cursor = self.execute(
            "INSERT INTO visits (id, started_at, ended_at) "
            "SELECT max(?, coalesce(max(id), 0) + 1), ?, ? FROM visits",
            int(started_at),
            started_at,
            ended_at,
        )
        return cursor.lastrowid

    def visit(self, visit_id: int) -> dict | None:
        rows = self.query("SELECT * FROM visits WHERE id = ?", visit_id)
        return rows[0] if rows else None

    def save_boxes(self, boxes: dict[int, Box | None]) -> None:
        """Where the bird is in the photo of each visit, or None when it was not found."""
        with self._lock, self._db:
            self._db.executemany(
                "UPDATE visits SET box = ? WHERE id = ?",
                [(json.dumps(box), visit_id) for visit_id, box in boxes.items()],
            )

    def is_new_species(self, species: str, visit_id: int) -> bool:
        return not self.query(
            "SELECT 1 FROM visits WHERE species = ? AND id != ? LIMIT 1", species, visit_id
        )

    def delete_visit(self, visit_id: int) -> None:
        self.clip_path(visit_id).unlink(missing_ok=True)
        self.photo_path(visit_id).unlink(missing_ok=True)
        self.execute("DELETE FROM visits WHERE id = ?", visit_id)

    def expired_visits(self, days: int | None, gigabytes: float | None) -> list[int]:
        """Visits to delete under the given limits. Favorites are never listed."""
        expired: list[int] = []
        if days is not None:
            limit = time.time() - days * 86400
            rows = self.query("SELECT id FROM visits WHERE favorite = 0 AND ended_at < ?", limit)
            expired = [row["id"] for row in rows]
        if gigabytes is not None:
            gone = set(expired)
            rows = self.query("SELECT id, bytes, favorite FROM visits ORDER BY started_at")
            used = sum(row["bytes"] for row in rows if row["id"] not in gone)
            for row in rows:
                if used <= gigabytes * 1e9:
                    break
                if row["favorite"] or row["id"] in gone:
                    continue
                expired.append(row["id"])
                used -= row["bytes"]
        return expired

    def apply_retention(self) -> int:
        settings = self.settings()
        expired = self.expired_visits(settings["retention_days"], settings["max_gigabytes"])
        for visit_id in expired:
            self.delete_visit(visit_id)
        return len(expired)
