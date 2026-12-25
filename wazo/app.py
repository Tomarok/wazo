"""HTTP API and lifecycle of the capture engine."""

import io
import json
import logging
import mimetypes
import os
import sqlite3
import subprocess
import sys
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from . import about, auth, regions
from .capture import SEGMENT_PATTERN, Capture, redact
from .classifier import Classifier, crop_square, parse_label
from .headers import SecurityHeaders
from .locator import Locator
from .models import LABELS_FILE, download_models
from .motion import Box
from .processor import Processor
from .push import Notifier, allowed_endpoint
from .store import Store

log = logging.getLogger("wazo")

COOKIE = "wazo_session"
NEW_FOR = 48 * 3600  # A species is marked as new this long, or until the user opens it.
CAMERA_PATTERN = r"^rtsps?://[^\s]+$"
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Credentials(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=10, max_length=200)


class Login(BaseModel):
    name: str = Field(max_length=40)
    password: str = Field(max_length=200)


class NewUser(Credentials):
    role: Literal["admin", "viewer"] = "viewer"


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    password: str = Field(min_length=10, max_length=200)


class PasswordReset(BaseModel):
    code: str = Field(max_length=20)
    password: str | None = Field(None, min_length=10, max_length=200)


class Town(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class SettingsUpdate(BaseModel):
    min_score: float | None = Field(None, ge=0.1, le=0.99)
    retention_days: int | None = Field(None, ge=1, le=36500)
    max_gigabytes: float | None = Field(None, ge=0.5, le=100000)


class CameraUrl(BaseModel):
    url: str = Field(pattern=CAMERA_PATTERN, max_length=500)


class VisitUpdate(BaseModel):
    species: str | None = None
    favorite: bool | None = None


class NotifyPreferences(BaseModel):
    mode: Literal["never", "new_species", "selected", "all"] = "new_species"
    species: list[str] = Field(default=[], max_length=500)
    quiet_from: Clock | None = None
    quiet_to: Clock | None = None
    min_gap_minutes: int = Field(0, ge=0, le=1440)
    language: Literal["fr", "en"] = "fr"


class Device(BaseModel):
    endpoint: str = Field(max_length=1000)


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class Subscription(BaseModel):
    endpoint: str = Field(max_length=1000)
    keys: SubscriptionKeys


class Engine:
    """Owns the background work and restarts capture when the camera changes."""

    def __init__(self, directory: Path, enabled: bool = True):
        self.enabled = enabled
        self.store = Store(directory)
        self.buffer = directory / "buffer"
        self.models = Path(os.environ.get("WAZO_MODELS", directory / "models"))
        self.region_file = directory / "region.json"
        self.region = regions.load(self.region_file)
        self.region_counts = regions.load(regions.counts_file(self.region_file))
        self.common_names = regions.load(regions.NAMES_FILE)
        self.notifier = Notifier(self.store, directory)
        self.locator = Locator(self.models)
        self.labels: dict[str, str] = {}
        self.capture: Capture | None = None
        self.processor: Processor | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def start(self) -> None:
        if not self.enabled:
            return
        download_models(self.models)
        self.load_labels()
        self.processor = Processor(
            self.store, self.buffer, Classifier(self.models), self.allowed, self.visit_done
        )
        self.processor.start()
        self.restart_capture()
        threading.Thread(target=self._retention, name="retention", daemon=True).start()
        threading.Thread(target=self.locate_birds, name="locator", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        if self.capture:
            self.capture.stop()
        if self.processor:
            self.processor.stop()

    def load_labels(self) -> None:
        lines = (self.models / LABELS_FILE).read_text().splitlines()
        self.labels = {name: common for name, common in map(parse_label, lines) if name}
        self.labels.pop("background", None)

    def restart_capture(self) -> None:
        with self._lock:
            if self.capture:
                self.capture.stop()
                self.capture = None
            url = self.store.settings()["camera_url"]
            if url and self.processor:
                self.capture = Capture(url, self.buffer, self.processor.submit)
                self.capture.start()

    def allowed(self) -> set[str] | None:
        return set(self.region) or None

    def names(self) -> dict[str, dict[str, str]]:
        known = {name: {"en": common} for name, common in self.labels.items()}
        for source in (self.common_names, self.region):
            for species, names in source.items():
                known[species] = known.get(species, {}) | names
        return {
            species: {language: regions.title(name) for language, name in names.items()}
            for species, names in known.items()
        }

    def name_for(self, species: str, language: str) -> str:
        names = self.names().get(species, {})
        return names.get(language) or names.get("en") or species

    def locate_birds(self) -> None:
        """Finds the bird in the photos where it was not looked for yet, a few at a time."""
        while not self._stop.is_set():
            rows = self.store.query(
                "SELECT id FROM visits WHERE box IS NULL AND bytes > 0 ORDER BY id DESC LIMIT 20"
            )
            if not rows:
                return
            try:
                images = []
                for row in rows:
                    path = self.store.photo_path(row["id"])
                    images.append(Image.open(path).convert("RGB") if path.exists() else None)
                boxes = iter(self.locator.find([image for image in images if image]))
            except Exception:
                log.exception("birds could not be located")
                return
            self.store.save_boxes(
                {
                    row["id"]: next(boxes) if image else None
                    for row, image in zip(rows, images, strict=True)
                }
            )

    def visit_done(self, visit: dict) -> None:
        self.locate_birds()
        species = visit["species"]
        is_new = bool(species) and self.store.is_new_species(species, visit["id"])
        self.notifier.notify(visit, is_new, self.name_for)

    def _retention(self) -> None:
        while True:
            try:
                self.store.apply_retention()
            except Exception:
                log.exception("retention failed")
            if self._stop.wait(3600):
                return


def light(path: Path, width: int = 480) -> bytes:
    """Whole photo, shown while the original loads."""
    with Image.open(path) as image:
        image.draft("RGB", (width, width))
        image.thumbnail((width, width))
        output = io.BytesIO()
        image.convert("RGB").save(output, "JPEG", quality=80)
    return output.getvalue()


def thumbnail(path: Path, box: Box | None, side: int = 480) -> bytes:
    """Square photo for the lists, centred on the bird, about ten times lighter."""
    with Image.open(path) as image:
        crop = crop_square(
            image, box or (0.5, 0.5, 0.5, 0.5), margin=1.35, smallest=0.45 if box else 1
        )
        crop.thumbnail((side, side))
        output = io.BytesIO()
        crop.convert("RGB").save(output, "JPEG", quality=80)
    return output.getvalue()


def probe_camera(url: str) -> dict:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-timeout", "8000000",
             "-show_entries", "stream=codec_type,codec_name,width,height", "-of", "json", url],
            check=False, capture_output=True, timeout=20,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout"}
    streams = json.loads(result.stdout or b"{}").get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    if not video:
        message = redact(result.stderr.decode(errors="replace").strip())
        return {"ok": False, "error": message.splitlines()[-1] if message else "no video"}
    return {
        "ok": True,
        "width": video["width"],
        "height": video["height"],
        "codec": video["codec_name"],
        "audio": any(s["codec_type"] == "audio" for s in streams),
    }


def create_app(directory: Path, static: Path | None = None, engine_enabled: bool = True) -> FastAPI:
    directory.mkdir(parents=True, exist_ok=True)
    engine = Engine(directory, engine_enabled)
    store = engine.store
    throttle = auth.Throttle()
    setup_lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine.start()
        yield
        engine.stop()

    app = FastAPI(title="Wazo", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SecurityHeaders)
    app.state.engine = engine

    def current_user(wazo_session: Annotated[str | None, Cookie()] = None) -> dict:
        user = auth.session_user(store, wazo_session)
        if not user:
            raise HTTPException(401, "login required")
        return user

    User = Annotated[dict, Depends(current_user)]

    def current_admin(user: User) -> dict:
        if user["role"] != "admin":
            raise HTTPException(403, "administrator only")
        return user

    Admin = Annotated[dict, Depends(current_admin)]

    def sign_in(request: Request, response: Response, user_id: int) -> None:
        response.set_cookie(
            COOKIE,
            auth.open_session(store, user_id),
            max_age=auth.SESSION_SECONDS,
            httponly=True,
            samesite="lax",
            secure=request.url.scheme == "https",
        )

    def create_user(name: str, password: str, role: str) -> int:
        try:
            return store.execute(
                "INSERT INTO users (name, password, role, created_at) "
                "VALUES (?, ?, ?, unixepoch('subsec'))",
                name.strip(),
                auth.hash_password(password),
                role,
            ).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "name already used") from None

    def public_user(user: dict) -> dict:
        return {"id": user["id"], "name": user["name"], "role": user["role"]}

    def bird_box(visit: dict | None) -> list[float] | None:
        return json.loads(visit["box"]) if visit and visit["box"] else None

    def present(visit: dict) -> dict:
        return visit | {
            "suggestions": json.loads(visit["suggestions"]),
            "box": bird_box(visit),
            "corrected": bool(visit["corrected"]),
            "favorite": bool(visit["favorite"]),
        }

    def find_visit(visit_id: int) -> dict:
        visit = store.visit(visit_id)
        if not visit:
            raise HTTPException(404, "visit not found")
        return visit

    # Accounts

    @app.get("/api/session")
    def session(wazo_session: Annotated[str | None, Cookie()] = None):
        user = auth.session_user(store, wazo_session)
        return {
            "setup": not store.query("SELECT 1 FROM users LIMIT 1"),
            "user": public_user(user) if user else None,
        }

    @app.post("/api/setup")
    def setup(body: Credentials, request: Request, response: Response):
        with setup_lock:
            if store.query("SELECT 1 FROM users LIMIT 1"):
                raise HTTPException(409, "already set up")
            user_id = create_user(body.name, body.password, "admin")
        sign_in(request, response, user_id)
        return {"id": user_id, "name": body.name.strip(), "role": "admin"}

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        client = request.client.host if request.client else ""
        if not throttle.allow(client):
            raise HTTPException(429, "too many attempts")
        rows = store.query("SELECT * FROM users WHERE name = ?", body.name.strip())
        valid = auth.verify_password(
            body.password, rows[0]["password"] if rows else auth.DUMMY_HASH
        )
        if not rows or not valid:
            raise HTTPException(401, "wrong name or password")
        throttle.succeeded(client)
        sign_in(request, response, rows[0]["id"])
        return public_user(rows[0])

    @app.post("/api/reset")
    def reset_password(body: PasswordReset, request: Request, response: Response):
        """Name of the account a code belongs to, then its new password."""
        client = request.client.host if request.client else ""
        if not throttle.allow(client):
            raise HTTPException(429, "too many attempts")
        user = auth.reset_user(store, body.code)
        if not user:
            raise HTTPException(410, "unknown or expired code")
        if body.password:
            auth.set_password(store, user["id"], body.password)
            throttle.succeeded(client)
            sign_in(request, response, user["id"])
        return {"name": user["name"]}

    @app.put("/api/password", status_code=204)
    def change_password(body: PasswordChange, user: User, request: Request, response: Response):
        client = request.client.host if request.client else ""
        if not throttle.allow(client):
            raise HTTPException(429, "too many attempts")
        if not auth.verify_password(body.current, user["password"]):
            raise HTTPException(403, "wrong password")
        throttle.succeeded(client)
        auth.set_password(store, user["id"], body.password)
        sign_in(request, response, user["id"])

    @app.post("/api/logout", status_code=204)
    def logout(response: Response, wazo_session: Annotated[str | None, Cookie()] = None):
        if wazo_session:
            auth.close_session(store, wazo_session)
        response.delete_cookie(COOKIE)

    @app.get("/api/users")
    def list_users(_: Admin):
        return store.query("SELECT id, name, role FROM users ORDER BY id")

    @app.post("/api/users", status_code=201)
    def add_user(body: NewUser, _: Admin):
        user_id = create_user(body.name, body.password, body.role)
        return {"id": user_id, "name": body.name.strip(), "role": body.role}

    @app.post("/api/users/{user_id}/reset")
    def reset_code(user_id: int, _: Admin):
        if not store.query("SELECT 1 FROM users WHERE id = ?", user_id):
            raise HTTPException(404, "user not found")
        return {"code": auth.new_reset_code(store, user_id)}

    @app.delete("/api/users/{user_id}", status_code=204)
    def delete_user(user_id: int, admin: Admin):
        if user_id == admin["id"]:
            raise HTTPException(409, "you cannot delete your own account")
        store.execute("DELETE FROM users WHERE id = ?", user_id)

    # Camera

    @app.get("/api/status")
    def status(_: User):
        capture = engine.capture
        return {
            "configured": bool(store.settings()["camera_url"]),
            "online": bool(capture and capture.online),
            "live": (engine.buffer / "live.m3u8").exists(),
        }

    @app.post("/api/camera/test")
    def test_camera(body: CameraUrl, _: Admin):
        return probe_camera(body.url)

    @app.put("/api/camera", status_code=204)
    def save_camera(body: CameraUrl, _: Admin):
        store.save_settings({"camera_url": body.url})
        engine.restart_capture()

    @app.get("/live/{name}")
    def live(name: str, _: User):
        path = engine.buffer / name
        if not (name == "live.m3u8" or SEGMENT_PATTERN.match(name)) or not path.is_file():
            raise HTTPException(404, "not available")
        if name.endswith(".m3u8"):
            return FileResponse(
                path,
                media_type="application/vnd.apple.mpegurl",
                headers={"Cache-Control": "no-store"},
            )
        return FileResponse(path, media_type="video/mp2t")

    # Settings

    def used_bytes() -> int:
        return store.query("SELECT COALESCE(SUM(bytes), 0) AS total FROM visits")[0]["total"]

    def region_summary() -> dict | None:
        """The chosen town, the area its birds come from, and a few of them as a check."""
        region = store.settings()["region"]
        if not region:
            return None
        names = engine.names()
        common = regions.most_seen(engine.region, engine.region_counts)
        return {
            "name": region["name"],
            "area": region.get("area", ""),
            "species": len(engine.region),
            "common": [names.get(species, {"en": species}) for species in common],
        }

    @app.get("/api/settings")
    def get_settings(admin: Admin):
        values = store.settings()
        url = values.pop("camera_url")
        capture = engine.capture
        return values | {
            "region": region_summary(),
            "camera": redact(url),
            "camera_error": capture.last_error if capture and not capture.online else "",
            "used_bytes": used_bytes(),
        }

    @app.post("/api/settings/preview")
    def preview_settings(body: SettingsUpdate, _: Admin):
        """Visits that a retention change would delete, before it is saved."""
        expired = store.expired_visits(body.retention_days, body.max_gigabytes)
        freed = sum(store.visit(visit_id)["bytes"] for visit_id in expired)
        return {"visits": len(expired), "freed_bytes": freed, "used_bytes": used_bytes()}

    @app.put("/api/settings", status_code=204)
    def save_settings(body: SettingsUpdate, _: Admin):
        values = body.model_dump(exclude_unset=True)
        if values.get("min_score", 0) is None:
            raise HTTPException(422, "min_score is required")
        store.save_settings(values)
        store.apply_retention()

    @app.get("/api/towns")
    def find_towns(q: str, _: Admin, language: Literal["fr", "en"] = "fr"):
        if len(q.strip()) < 2:
            return []
        try:
            return regions.towns(q.strip(), language)
        except OSError:
            raise HTTPException(502, "the town search is unreachable") from None

    @app.put("/api/region")
    def save_region(body: Town, _: Admin):
        try:
            area = regions.download(body.latitude, body.longitude, engine.region_file)
        except OSError:
            raise HTTPException(502, "iNaturalist is unreachable") from None
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        engine.region = regions.load(engine.region_file)
        engine.region_counts = regions.load(regions.counts_file(engine.region_file))
        store.save_settings({"region": {"id": area["id"], "name": body.name, "area": area["name"]}})
        return region_summary()

    # Visits and species

    @app.get("/api/names")
    def names(_: User):
        return engine.names()

    @app.get("/api/visits")
    def visits(
        _: User,
        before: float | None = None,
        species: str | None = None,
        favorite: bool = False,
        limit: int = 40,
    ):
        where, args = ["bytes > 0"], []
        if before is not None:
            where.append("started_at < ?")
            args.append(before)
        if species == "unknown":
            where.append("species IS NULL")
        elif species:
            where.append("species = ?")
            args.append(species)
        if favorite:
            where.append("favorite = 1")
        rows = store.query(
            f"SELECT * FROM visits WHERE {' AND '.join(where)} ORDER BY started_at DESC LIMIT ?",
            *args,
            min(max(limit, 1), 100),
        )
        return [present(row) for row in rows]

    @app.get("/api/day")
    def day(_: User, since: float):
        """Summary of the visits since a moment, the user's own midnight for the home screen."""
        rows = store.query(
            "SELECT id, started_at, species, score FROM visits "
            "WHERE started_at >= ? AND bytes > 0 ORDER BY started_at",
            since,
        )
        named = [row for row in rows if row["species"]]
        counts = Counter(row["species"] for row in named)
        bird = None
        if counts:
            species = counts.most_common(1)[0][0]
            best = max(
                (row for row in named if row["species"] == species),
                key=lambda row: row["score"] or 0,
            )
            bird = {"species": species, "visit": best["id"]}
        return {
            "visits": len(rows),
            "species": len(counts),
            "starts": [row["started_at"] for row in rows],
            "bird": bird,
        }

    @app.get("/api/visits/{visit_id}")
    def visit(visit_id: int, _: User):
        return present(find_visit(visit_id))

    @app.patch("/api/visits/{visit_id}")
    def update_visit(visit_id: int, body: VisitUpdate, _: User):
        find_visit(visit_id)
        if "species" in body.model_fields_set:
            if body.species is not None and body.species not in engine.names():
                raise HTTPException(422, "unknown species")
            store.execute(
                "UPDATE visits SET species = ?, corrected = 1 WHERE id = ?", body.species, visit_id
            )
        if body.favorite is not None:
            store.execute("UPDATE visits SET favorite = ? WHERE id = ?", body.favorite, visit_id)
        return present(find_visit(visit_id))

    @app.delete("/api/visits/{visit_id}", status_code=204)
    def delete_visit(visit_id: int, _: Admin):
        find_visit(visit_id)
        store.delete_visit(visit_id)

    @app.get("/api/visits/{visit_id}/clip")
    def clip(visit_id: int, _: User):
        path = store.clip_path(visit_id)
        if not path.exists():
            raise HTTPException(404, "clip not found")
        return FileResponse(path, media_type="video/mp4")

    @app.get("/api/visits/{visit_id}/photo")
    def photo(visit_id: int, _: User, size: Literal["full", "light", "square"] = "full"):
        path = store.photo_path(visit_id)
        if not path.exists():
            raise HTTPException(404, "photo not found")
        headers = {"Cache-Control": "private, max-age=86400"}
        if size == "light":
            return Response(light(path), media_type="image/jpeg", headers=headers)
        if size == "square":
            square = thumbnail(path, bird_box(store.visit(visit_id)))
            return Response(square, media_type="image/jpeg", headers=headers)
        return FileResponse(path, media_type="image/jpeg", headers=headers)

    @app.get("/api/species")
    def species(user: User):
        """Journal: one row per species, with its most confident photo."""
        rows = store.query(
            "SELECT species, COUNT(*) AS visits, MIN(started_at) AS first_at, "
            "MAX(started_at) AS last_at, "
            "(SELECT id FROM visits AS v WHERE v.species = visits.species AND v.bytes > 0 "
            " ORDER BY favorite DESC, corrected DESC, score DESC LIMIT 1) AS photo_visit "
            "FROM visits WHERE species IS NOT NULL AND bytes > 0 "
            "GROUP BY species ORDER BY last_at DESC"
        )
        counts = engine.region_counts
        opened = store.query("SELECT species FROM seen_species WHERE user_id = ?", user["id"])
        seen = {row["species"] for row in opened}
        recent = time.time() - NEW_FOR
        return [
            row
            | {
                "rarity": regions.rarity(row["species"], counts),
                "photo_box": bird_box(store.visit(row["photo_visit"])),
                "new": row["first_at"] > recent and row["species"] not in seen,
            }
            for row in rows
        ]

    portraits = store.directory / "portraits"

    def known(name: str) -> str:
        # A bird seen before a change of region is still in the album.
        seen = store.query("SELECT 1 FROM visits WHERE species = ? LIMIT 1", name)
        if not seen and name not in engine.names():
            raise HTTPException(404, "species not found")
        return name

    @app.get("/api/species/{name}/about")
    def species_about(name: str, _: User, language: Literal["fr", "en"] = "fr"):
        try:
            return about.portrait(known(name), language, portraits, engine.locator.find)
        except OSError:
            raise HTTPException(502, "Wikipedia or iNaturalist is unreachable") from None
        except LookupError:
            raise HTTPException(404, "nothing found about this species") from None

    @app.get("/api/species/{name}/about/photo")
    def species_photo(name: str, _: User, size: Literal["full", "light"] = "full"):
        path = about.photo_file(known(name), portraits, size == "light")
        if not path.exists():
            raise HTTPException(404, "photo not found")
        headers = {"Cache-Control": "private, max-age=86400"}
        return FileResponse(path, media_type="image/webp", headers=headers)

    @app.put("/api/species/{name}/seen", status_code=204)
    def species_seen(name: str, user: User):
        """The user opened this species: it is no longer new to them, on any device."""
        store.execute(
            "INSERT OR IGNORE INTO seen_species SELECT ?, species FROM visits "
            "WHERE species = ? LIMIT 1",
            user["id"],
            name,
        )

    # Notifications

    @app.get("/api/notifications")
    def get_notifications(user: User):
        preferences = NotifyPreferences(**json.loads(user["notify"]))
        return {"preferences": preferences, "public_key": engine.notifier.public_key}

    @app.put("/api/notifications", status_code=204)
    def save_notifications(body: NotifyPreferences, user: User):
        store.execute(
            "UPDATE users SET notify = ? WHERE id = ?", body.model_dump_json(), user["id"]
        )

    @app.post("/api/notifications/subscribe", status_code=204)
    def subscribe(body: Subscription, user: User):
        if not allowed_endpoint(body.endpoint):
            raise HTTPException(422, "unknown push service")
        store.execute(
            "INSERT INTO subscriptions VALUES (?, ?, ?) "
            "ON CONFLICT(endpoint) DO UPDATE SET user_id = excluded.user_id, data = excluded.data",
            body.endpoint,
            user["id"],
            body.model_dump_json(),
        )

    @app.post("/api/notifications/unsubscribe", status_code=204)
    def unsubscribe(body: Device, user: User):
        store.execute(
            "DELETE FROM subscriptions WHERE endpoint = ? AND user_id = ?",
            body.endpoint,
            user["id"],
        )

    @app.post("/api/notifications/test")
    def test_notification(user: User):
        payload = {"title": "Wazo", "body": "Les notifications fonctionnent / Notifications work"}
        return {"sent": engine.notifier.send(user["id"], payload)}

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def unknown_api(path: str):
        raise HTTPException(404, "not found")

    if static and static.is_dir():
        # Unknown to Python on a system without a list of file types, as in the image.
        mimetypes.add_type("image/webp", ".webp")
        app.mount("/", StaticFiles(directory=static, html=True), name="static")
    return app


def print_reset_code(name: str | None) -> None:
    """For an administrator who lost the password: run on the server itself."""
    store = Store(Path(os.environ.get("WAZO_DATA", "data")))
    if name:
        users = store.query("SELECT * FROM users WHERE name = ?", name)
    else:
        users = store.query("SELECT * FROM users WHERE role = 'admin' ORDER BY id LIMIT 1")
    if not users:
        sys.exit("No such account.")
    code = auth.new_reset_code(store, users[0]["id"])
    print(f"Code for {users[0]['name']}, valid for one hour and one use: {code}")
    print(f"Enter it in Wazo, or add this to the address of Wazo: /#reset/{code}")


def main() -> None:
    if sys.argv[1:2] == ["reset-password"]:
        return print_reset_code(" ".join(sys.argv[2:]) or None)

    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    default_static = Path(__file__).resolve().parent.parent / "web" / "dist"
    uvicorn.run(
        create_app(
            Path(os.environ.get("WAZO_DATA", "data")),
            Path(os.environ.get("WAZO_STATIC", default_static)),
        ),
        host=os.environ.get("WAZO_HOST", "0.0.0.0"),
        port=int(os.environ.get("WAZO_PORT", "8080")),
        proxy_headers=True,
        forwarded_allow_ips=os.environ.get("WAZO_TRUSTED_PROXIES", "127.0.0.1"),
    )


if __name__ == "__main__":
    main()
