"""Passwords, sessions and login throttling."""

import hashlib
import hmac
import secrets
import time

from .store import Store

SESSION_SECONDS = 90 * 86400
SCRYPT = {"n": 2**14, "r": 8, "p": 1}
MAX_FAILURES, FAILURE_WINDOW = 8, 300.0
RESET_SECONDS = 3600
# Without the characters that are easily mistaken for another one.
RESET_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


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


def set_password(store: Store, user_id: int, password: str) -> None:
    """Also signs the user out everywhere: the old password may be known to someone."""
    store.execute("UPDATE users SET password = ? WHERE id = ?", hash_password(password), user_id)
    store.execute("DELETE FROM sessions WHERE user_id = ?", user_id)
    store.execute("DELETE FROM password_resets WHERE user_id = ?", user_id)


def new_reset_code(store: Store, user_id: int) -> str:
    """Code that lets a user choose a new password, once. Replaces the previous one."""
    code = "".join(secrets.choice(RESET_ALPHABET) for _ in range(8))
    store.execute(
        "INSERT OR REPLACE INTO password_resets VALUES (?, ?, ?)",
        user_id,
        _hash_token(code),
        time.time() + RESET_SECONDS,
    )
    return f"{code[:4]}-{code[4:]}"


def reset_user(store: Store, code: str) -> dict | None:
    typed = "".join(char for char in code.upper() if char.isalnum())
    rows = store.query(
        "SELECT users.* FROM password_resets JOIN users ON users.id = password_resets.user_id "
        "WHERE code_hash = ? AND expires_at > ?",
        _hash_token(typed),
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
