import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from wazo.app import create_app
from wazo.push import allowed_endpoint, in_quiet_hours, wants

SECRET = "rtsp://cam:hunter2@192.0.2.1/stream1"
ADMIN = {"name": "Ada", "password": "correct horse"}
VIEWER = {"name": "Vic", "password": "battery staple"}


@pytest.fixture
def app(tmp_path):
    app = create_app(tmp_path, engine_enabled=False)
    app.state.engine.labels = {"Erithacus rubecula": "European Robin", "Parus major": "Great Tit"}
    return app


@pytest.fixture
def admin(app):
    client = TestClient(app)
    assert client.post("/api/setup", json=ADMIN).status_code == 200
    return client


@pytest.fixture
def viewer(app, admin):
    assert admin.post("/api/users", json=VIEWER).status_code == 201
    client = TestClient(app)
    assert client.post("/api/login", json=VIEWER).status_code == 200
    return client


def add_visit(app, species="Parus major", age=0.0):
    store = app.state.engine.store
    at = time.time() - age
    visit_id = store.add_visit(at, at + 5)
    store.execute("UPDATE visits SET species = ?, bytes = 10 WHERE id = ?", species, visit_id)
    store.clip_path(visit_id).write_bytes(b"0123456789")
    return visit_id


def test_everything_requires_a_login(app):
    open_routes = {"/api/session", "/api/setup", "/api/login", "/api/logout", "/api/{path:path}"}
    client = TestClient(app)
    checked = 0
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith(("/api", "/live")) or path in open_routes:
            continue
        url = path.replace("{visit_id}", "1").replace("{user_id}", "1").replace("{name}", "x")
        for method in route.methods - {"HEAD"}:
            assert client.request(method, url).status_code == 401, (method, path)
            checked += 1
    assert checked > 20


def test_setup_works_only_once(app, admin):
    assert TestClient(app).post("/api/setup", json=VIEWER).status_code == 409


def test_viewer_cannot_change_camera_settings_or_accounts(app, viewer):
    visit_id = add_visit(app)
    calls = [
        ("PUT", "/api/camera", {"url": SECRET}),
        ("POST", "/api/camera/test", {"url": SECRET}),
        ("GET", "/api/settings", None),
        ("PUT", "/api/settings", {"retention_days": 1}),
        ("PUT", "/api/region", {"id": 1, "name": "x"}),
        ("PUT", "/api/groq", {"key": ""}),
        ("POST", "/api/users", VIEWER),
        ("GET", "/api/users", None),
        ("DELETE", "/api/users/1", None),
        ("DELETE", f"/api/visits/{visit_id}", None),
    ]
    for method, url, body in calls:
        assert viewer.request(method, url, json=body).status_code == 403, url


def test_camera_credentials_never_reach_the_browser(admin):
    assert admin.put("/api/camera", json={"url": SECRET}).status_code == 204
    for url in ("/api/settings", "/api/status", "/api/session"):
        assert "hunter2" not in admin.get(url).text
    assert admin.get("/api/settings").json()["camera"] == "rtsp://***@192.0.2.1/stream1"


def test_camera_url_must_be_rtsp(admin):
    for url in ("file:///etc/passwd", "http://localhost/", "concat:/etc/passwd"):
        assert admin.put("/api/camera", json={"url": url}).status_code == 422


def test_correction_and_favorite_are_kept(app, viewer):
    visit_id = add_visit(app)
    body = {"species": "Erithacus rubecula", "favorite": True}
    assert viewer.patch(f"/api/visits/{visit_id}", json=body).status_code == 200
    saved = viewer.get(f"/api/visits/{visit_id}").json()
    assert (saved["species"], saved["corrected"], saved["favorite"]) == (
        body["species"],
        True,
        True,
    )
    viewer.patch(f"/api/visits/{visit_id}", json={"favorite": False})
    assert viewer.get(f"/api/visits/{visit_id}").json()["species"] == body["species"]
    assert viewer.patch(f"/api/visits/{visit_id}", json={"species": "Dodo"}).status_code == 422


def test_species_journal_and_paging(app, viewer):
    for age in (30, 20, 10):
        add_visit(app, age=age)
    add_visit(app, "Erithacus rubecula")
    journal = viewer.get("/api/species").json()
    assert [(row["species"], row["visits"]) for row in journal] == [
        ("Erithacus rubecula", 1),
        ("Parus major", 3),
    ]
    first = viewer.get("/api/visits", params={"limit": 2}).json()
    rest = viewer.get("/api/visits", params={"before": first[-1]["started_at"]}).json()
    assert len(first) == 2 and len(rest) == 2


def test_day_summary_and_bird_of_the_day(app, viewer):
    midnight = time.time() - 3600
    assert viewer.get("/api/day", params={"since": midnight}).json()["bird"] is None
    add_visit(app, "Erithacus rubecula", age=7200)  # Yesterday.
    add_visit(app, "Erithacus rubecula", age=600)
    add_visit(app, None, age=500)
    add_visit(app, "Parus major", age=400)
    best = add_visit(app, "Parus major", age=300)
    app.state.engine.store.execute("UPDATE visits SET score = 0.9 WHERE id = ?", best)
    day = viewer.get("/api/day", params={"since": midnight}).json()
    assert (day["visits"], day["species"], len(day["starts"])) == (4, 2, 4)
    assert day["bird"] == {"species": "Parus major", "visit": best}


def test_album_tells_how_rare_a_species_is(app, viewer):
    add_visit(app, "Parus major")
    assert viewer.get("/api/species").json()[0]["rarity"] is None
    app.state.engine.region_counts = {"Parus major": 900, "Erithacus rubecula": 100}
    assert viewer.get("/api/species").json()[0]["rarity"] == "very_common"


def test_lists_get_a_light_photo(app, viewer):
    visit_id = add_visit(app)
    path = app.state.engine.store.photo_path(visit_id)
    Image.effect_noise((1920, 1080), 60).convert("RGB").save(path)
    full = viewer.get(f"/api/visits/{visit_id}/photo").content
    small = viewer.get(f"/api/visits/{visit_id}/photo", params={"small": True}).content
    assert Image.open(io.BytesIO(small)).size == (480, 270)
    assert len(small) < len(full) / 8


def test_clip_supports_range_requests(app, viewer):
    visit_id = add_visit(app)
    reply = viewer.get(f"/api/visits/{visit_id}/clip", headers={"Range": "bytes=2-4"})
    assert (reply.status_code, reply.content) == (206, b"234")


def test_retention_preview_then_unlimited(app, admin):
    add_visit(app, age=40 * 86400)
    preview = admin.post("/api/settings/preview", json={"retention_days": 30}).json()
    assert preview["visits"] == 1
    assert admin.put("/api/settings", json={"retention_days": None}).status_code == 204
    assert admin.get("/api/settings").json()["retention_days"] is None
    assert len(admin.get("/api/visits").json()) == 1


def test_failed_logins_are_throttled(app, admin):
    client = TestClient(app)
    wrong = ADMIN | {"password": "not the password"}
    codes = [client.post("/api/login", json=wrong).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_users_have_their_own_notifications(app, admin, viewer):
    admin.put("/api/notifications", json={"mode": "all"})
    viewer.put("/api/notifications", json={"mode": "selected", "species": ["Parus major"]})
    notifier = app.state.engine.notifier
    assert [u["id"] for u in notifier.recipients("Erithacus rubecula", False)] == [1]
    assert [u["id"] for u in notifier.recipients("Parus major", False)] == [1, 2]


def test_notification_rules():
    assert wants({"mode": "new_species"}, "Parus major", True)
    assert not wants({"mode": "new_species"}, "Parus major", False)
    assert not wants({"mode": "never"}, "Parus major", True)
    assert in_quiet_hours("23:30", "22:00", "07:00") and in_quiet_hours("06:59", "22:00", "07:00")
    assert not in_quiet_hours("12:00", "22:00", "07:00")


def test_push_endpoints_are_limited_to_browser_services():
    assert allowed_endpoint("https://web.push.apple.com/abc")
    assert not allowed_endpoint("https://192.168.1.1/")
    assert not allowed_endpoint("https://push.apple.com.evil.test/")
    assert not allowed_endpoint("http://fcm.googleapis.com/x")


def test_a_species_is_new_until_the_user_opens_it(app, admin, viewer):
    add_visit(app, "Parus major", age=3 * 86400)
    add_visit(app, "Erithacus rubecula")

    def new(client):
        return {row["species"] for row in client.get("/api/species").json() if row["new"]}

    assert new(viewer) == new(admin) == {"Erithacus rubecula"}
    for _ in range(2):
        assert viewer.put("/api/species/Erithacus rubecula/seen").status_code == 204
    assert (new(viewer), new(admin)) == (set(), {"Erithacus rubecula"})
    # Later visits of a known species change nothing; an unknown name is not stored.
    add_visit(app, "Erithacus rubecula")
    assert new(viewer) == set()
    viewer.put("/api/species/Dodo/seen")
    assert len(app.state.engine.store.query("SELECT * FROM seen_species")) == 1


def test_groq_key_is_checked_and_never_shown(app, admin, monkeypatch):
    monkeypatch.setattr("wazo.groq.key_works", lambda key: key == "gsk_good")
    assert admin.put("/api/groq", json={"key": "gsk_bad"}).status_code == 422
    assert admin.get("/api/settings").json()["groq"] is False
    assert admin.put("/api/groq", json={"key": "gsk_good"}).status_code == 204
    answer = admin.get("/api/settings")
    assert answer.json()["groq"] is True and "gsk_good" not in answer.text
    assert admin.put("/api/groq", json={"key": ""}).status_code == 204
    assert app.state.engine.store.settings()["groq_key"] == ""
