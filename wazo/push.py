"""Web Push notifications, following each user's preferences."""

import base64
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid
from pywebpush import WebPushException, webpush

from .store import Store

log = logging.getLogger("wazo.push")

CONTACT = "https://github.com/Tomarok/wazo"
# Subscriptions come from browsers: any other host would let a user probe the network.
PUSH_HOSTS = (
    "fcm.googleapis.com",
    "push.services.mozilla.com",
    "push.apple.com",
    "notify.windows.com",
)


def allowed_endpoint(url: str) -> bool:
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and any(
        host == known or host.endswith("." + known) for known in PUSH_HOSTS
    )


def in_quiet_hours(now: str, start: str | None, end: str | None) -> bool:
    """Times are HH:MM. The range may cross midnight."""
    if not start or not end or start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end


def wants(preferences: dict, species: str | None, is_new: bool) -> bool:
    mode = preferences.get("mode", "new_species")
    if mode == "all":
        return True
    if mode == "new_species":
        return is_new
    if mode == "selected":
        return species is not None and species in preferences.get("species", [])
    return False


class Notifier:
    def __init__(self, store: Store, directory: Path):
        self.store = store
        self._key = directory / "vapid.pem"
        if not self._key.exists():
            vapid = Vapid()
            vapid.generate_keys()
            vapid.save_key(str(self._key))
            self._key.chmod(0o600)
        point = Vapid.from_file(str(self._key)).public_key.public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint
        )
        self.public_key = base64.urlsafe_b64encode(point).rstrip(b"=").decode()
        self._last_sent: dict[int, float] = {}

    def recipients(self, species: str | None, is_new: bool) -> list[dict]:
        clock, now = datetime.now().strftime("%H:%M"), time.time()
        chosen = []
        for user in self.store.query("SELECT id, notify FROM users"):
            preferences = json.loads(user["notify"])
            if not wants(preferences, species, is_new):
                continue
            if in_quiet_hours(clock, preferences.get("quiet_from"), preferences.get("quiet_to")):
                continue
            gap = preferences.get("min_gap_minutes", 0) * 60
            if now - self._last_sent.get(user["id"], 0) < gap:
                continue
            chosen.append({"id": user["id"], "language": preferences.get("language", "fr")})
        return chosen

    def notify(self, visit: dict, is_new: bool, name_for) -> None:
        for user in self.recipients(visit["species"], is_new):
            french = user["language"] == "fr"
            name = name_for(visit["species"], user["language"]) if visit["species"] else None
            if is_new:
                title = "Nouvelle espèce" if french else "New species"
            else:
                title = "À la mangeoire" if french else "At the feeder"
            unknown = "Un oiseau non reconnu" if french else "An unidentified bird"
            payload = {"title": title, "body": name or unknown, "visit": visit["id"]}
            if self.send(user["id"], payload):
                self._last_sent[user["id"]] = time.time()

    def send(self, user_id: int, payload: dict) -> int:
        sent = 0
        rows = self.store.query("SELECT * FROM subscriptions WHERE user_id = ?", user_id)
        for row in rows:
            try:
                webpush(
                    json.loads(row["data"]),
                    json.dumps(payload),
                    vapid_private_key=str(self._key),
                    vapid_claims={"sub": CONTACT},
                    ttl=3600,
                    timeout=10,
                )
                sent += 1
            except WebPushException as error:
                status = getattr(error.response, "status_code", None)
                if status in (404, 410):
                    self.store.execute(
                        "DELETE FROM subscriptions WHERE endpoint = ?", row["endpoint"]
                    )
                else:
                    log.warning("push refused with status %s", status)
            except OSError as error:
                log.warning("push service unreachable: %s", type(error).__name__)
        return sent
