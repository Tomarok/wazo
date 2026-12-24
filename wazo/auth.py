"""Passwords, sessions and login throttling."""

import hashlib
import hmac
import ipaddress
import secrets
import threading
import time

from .store import Store

SESSION_SECONDS = 90 * 86400
SCRYPT = {"n": 2**14, "r": 8, "p": 1}
MAX_FAILURES, FAILURE_WINDOW = 8, 300.0
RESET_SECONDS = 3600
# Each check takes 16 MB: many strangers at once must not fill the memory.
_hashing = threading.BoundedSemaphore(2)
# Without the characters that are easily mistaken for another one.
RESET_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _scrypt(password: str, salt: bytes) -> bytes:
    with _hashing:
        return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, expected = stored.split("$")
    digest = _scrypt(password, bytes.fromhex(salt))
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
    """Limits the attempts per client. Each one counts before the slow password check,
    so that many at once do not slip through."""

    def __init__(self):
        self._attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, address: str) -> bool:
        client, now = network(address), time.monotonic()
        with self._lock:
            for known, times in list(self._attempts.items()):
                if times[-1] < now - FAILURE_WINDOW:
                    del self._attempts[known]
            recent = [at for at in self._attempts.get(client, []) if at > now - FAILURE_WINDOW]
            if len(recent) >= MAX_FAILURES:
                return False
            self._attempts[client] = [*recent, now]
            return True

    def succeeded(self, address: str) -> None:
        with self._lock:
            self._attempts.pop(network(address), None)


def network(address: str) -> str:
    """One home owns a whole /64 in IPv6: changing address inside it must not reset the count."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)
