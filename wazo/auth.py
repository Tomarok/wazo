"""Passwords, sessions and login throttling."""

import hashlib
import hmac
import secrets
import time

from .store import Store

SESSION_SECONDS = 90 * 86400
SCRYPT = {"n": 2**14, "r": 8, "p": 1}
MAX_FAILURES, FAILURE_WINDOW = 8, 300.0


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, expected = stored.split("$")
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(digest.hex(), expected)


# Checked when the user is unknown, so response times do not reveal valid names.
DUMMY_HASH = hash_password(secrets.token_hex(16))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def open_session(store: Store, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    store.execute("DELETE FROM sessions WHERE expires_at < ?", now)
    store.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)", _hash_token(token), user_id, now + SESSION_SECONDS
    )
    return token


def close_session(store: Store, token: str) -> None:
    store.execute("DELETE FROM sessions WHERE token_hash = ?", _hash_token(token))


def session_user(store: Store, token: str | None) -> dict | None:
    if not token:
        return None
    rows = store.query(
        "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id "
        "WHERE token_hash = ? AND expires_at > ?",
        _hash_token(token),
        time.time(),
    )
    return rows[0] if rows else None


class Throttle:
    """Limits failed logins per client address."""

    def __init__(self):
        self._failures: dict[str, list[float]] = {}

    def blocked(self, client: str) -> bool:
        limit = time.monotonic() - FAILURE_WINDOW
        recent = [at for at in self._failures.get(client, []) if at > limit]
        if recent:
            self._failures[client] = recent
        else:
            self._failures.pop(client, None)
        return len(recent) >= MAX_FAILURES

    def failed(self, client: str) -> None:
        self._failures.setdefault(client, []).append(time.monotonic())

    def succeeded(self, client: str) -> None:
        self._failures.pop(client, None)
