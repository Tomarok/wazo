import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from wazo.app import create_app, main
from wazo.auth import Throttle, new_reset_code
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
    open_routes = {"/api/session", "/api/setup", "/api/login", "/api/logout", "/api/reset"}
    open_routes.add("/api/{path:path}")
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
        ("PUT", "/api/region", {"name": "x", "latitude": 1, "longitude": 1}),
        ("GET", "/api/towns?q=paris", None),
        ("POST", "/api/users/1/reset", None),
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
    small = viewer.get(f"/api/visits/{visit_id}/photo", params={"size": "light"}).content
    assert Image.open(io.BytesIO(small)).size == (480, 270)
    assert len(small) < len(full) / 8
    square = viewer.get(f"/api/visits/{visit_id}/photo", params={"size": "square"}).content
    assert Image.open(io.BytesIO(square)).size == (480, 480)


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


def test_a_reset_code_works_once_and_signs_out_everywhere(app, admin, viewer):
    user_id = viewer.get("/api/session").json()["user"]["id"]
    code = admin.post(f"/api/users/{user_id}/reset").json()["code"]
    phone = TestClient(app)
    assert phone.post("/api/reset", json={"code": "AAAA-AAAA"}).status_code == 410
    # Looking up the name does not use the code. Case and dash do not matter.
    typed = code.lower().replace("-", " ")
    assert phone.post("/api/reset", json={"code": typed}).json() == {"name": "Vic"}
    assert phone.post("/api/reset", json={"code": code, "password": "short"}).status_code == 422
    new = {"code": code, "password": "a brand new one"}
    assert phone.post("/api/reset", json=new).status_code == 200
    assert phone.get("/api/session").json()["user"]["name"] == "Vic"
    assert viewer.get("/api/visits").status_code == 401
    assert phone.post("/api/reset", json=new).status_code == 410
    assert TestClient(app).post("/api/login", json=VIEWER).status_code == 401


def test_reset_codes_expire_and_cannot_be_guessed(app, admin):
    store = app.state.engine.store
    code = new_reset_code(store, 1)
    store.execute("UPDATE password_resets SET expires_at = ?", time.time() - 1)
    client = TestClient(app)
    for _ in range(8):
        assert client.post("/api/reset", json={"code": code}).status_code == 410
    assert client.post("/api/reset", json={"code": code}).status_code == 429


def test_a_lost_administrator_password_is_reset_from_the_server(app, admin, monkeypatch, capsys):
    monkeypatch.setenv("WAZO_DATA", str(app.state.engine.store.directory))
    monkeypatch.setattr("sys.argv", ["wazo", "reset-password"])
    main()
    code = capsys.readouterr().out.strip().rsplit("/", 1)[1]
    assert TestClient(app).post("/api/reset", json={"code": code}).json() == {"name": "Ada"}


def test_changing_a_password_needs_the_current_one(app, viewer):
    body = {"current": "wrong", "password": "a brand new one"}
    assert viewer.put("/api/password", json=body).status_code == 403
    body["current"] = VIEWER["password"]
    assert viewer.put("/api/password", json=body).status_code == 204
    assert viewer.get("/api/visits").status_code == 200
    login = {"name": "Vic", "password": body["password"]}
    assert TestClient(app).post("/api/login", json=login).status_code == 200


def test_choosing_a_town_loads_the_birds_around_it(app, admin, monkeypatch):
    areas = [
        {"id": 1, "name": "France", "bbox_area": 145},
        {"id": 2, "name": "Haute-Garonne", "bbox_area": 2},
    ]

    def get(path, **params):
        if path == "places/nearby":
            return {"results": {"standard": areas}}
        size = 5 if params["place_id"] == 2 else 120  # Too few records in the small one.
        rows = [
            {
                "count": 1000 - i,
                "taxon": {"name": f"Bird {i}", "preferred_common_name": f"bird {i}"},
            }
            for i in range(size)
        ]
        return {"results": rows}

    monkeypatch.setattr("wazo.regions._get", get)
    town = {"name": "Toulouse", "latitude": 43.6, "longitude": 1.44}
    saved = admin.put("/api/region", json=town).json()
    assert (saved["name"], saved["area"], saved["species"]) == ("Toulouse", "France", 120)
    assert saved["common"][0]["fr"] == "Bird 0" and len(saved["common"]) == 5
    assert admin.get("/api/settings").json()["region"] == saved


ARTICLE = """Le Pinson du Nord est une espèce d'oiseaux. C'est la plus nordique du genre.


== Description ==


=== Mensurations ===
Cette espèce mesure 15 à 16 cm de longueur, comme T. m. Merula par exemple.


== Répartition des sous-espèces ==
Ce paragraphe ne parle pas de l'endroit où il vit.


== Habitat ==
Le pinson du nord fréquente les bois
de bouleaux de la Scandinavie.
"""


def test_a_species_portrait_is_fetched_once(app, admin, viewer, monkeypatch):
    calls = []
    lead = {}

    def fetch(url, **params):
        calls.append(url)
        if params.get("prop") == "pageimages":
            return {"query": {"pages": [{"pageimage": "Bird.jpg"} if lead else {}]}}
        if params.get("prop") == "imageinfo":
            return {"query": {"pages": [{"imageinfo": [lead]}]}}
        if "wikipedia" in url:
            page = {"extract": ARTICLE, "fullurl": "https://fr.wikipedia.org/wiki/x"}
            return {"query": {"pages": [page]}}
        if url.endswith("/taxa"):
            return {"results": [{"id": 7, "name": params["q"]}]}
        photo = {"id": 1, "url": "https://x/1/square.jpg", "attribution": "(c) Ada, some rights"}
        size = {"width": 2000, "height": 1500}
        kept = photo | {"id": 2, "license_code": "cc-by-nc", "original_dimensions": size}
        refused = photo | {"license_code": "cc-by-nc-nd", "original_dimensions": size}
        return {
            "results": [
                {
                    "taxon_photos": [
                        {"photo": photo | {"license_code": None}},
                        {"photo": refused},
                        {"photo": kept},
                    ]
                }
            ]
        }

    original = io.BytesIO()
    Image.new("RGB", (2400, 1200)).save(original, "PNG")

    def urlopen(request, timeout):
        assert request.full_url in ("https://x/1/original.jpg", "https://commons/1920.jpg")
        return io.BytesIO(original.getvalue())

    monkeypatch.setattr("wazo.regions.fetch", fetch)
    monkeypatch.setattr("wazo.about.urllib.request.urlopen", urlopen)
    path = "/api/species/Fringilla montifringilla/about"
    assert viewer.get(f"{path}/photo").status_code == 404
    found = viewer.get(path).json()
    assert found["text"].endswith("C'est la plus nordique du genre.")
    assert [detail["topic"] for detail in found["details"]] == ["looks", "habitat"]
    assert found["details"][1]["text"].endswith("les bois de bouleaux de la Scandinavie.")
    assert "T. m. Merula par exemple." in found["details"][0]["text"]
    assert found["photo"] == {
        "author": "Ada",
        "site": "iNaturalist",
        "box": None,
        "license": "CC BY-NC",
        "source": "https://www.inaturalist.org/photos/2",
    }
    photo = Image.open(io.BytesIO(viewer.get(f"{path}/photo").content))
    assert (photo.format, photo.size) == ("WEBP", (1920, 960))
    light = viewer.get(f"{path}/photo", params={"size": "light"}).content
    assert Image.open(io.BytesIO(light)).size == (480, 240)
    count = len(calls)
    assert viewer.get(path).json() == found and len(calls) == count
    lead.update(width=3000, height=2000, mime="image/jpeg", thumburl="https://commons/1920.jpg")
    lead["extmetadata"] = {"Artist": {"value": "<a href='x'>Zo&eacute;</a>"}}
    other = viewer.get("/api/species/Parus major/about").json()["photo"]
    assert (other["author"], other["site"]) == ("Zoé", "Wikimedia Commons")
    assert viewer.get("/api/species/..%2Fwazo/about").status_code == 404
    assert viewer.get("/api/species/Unknown bird/about").status_code == 404


def test_a_portrait_failure_is_not_kept(app, viewer, monkeypatch):
    def fetch(url, **params):
        raise OSError("offline")

    monkeypatch.setattr("wazo.regions.fetch", fetch)
    assert viewer.get("/api/species/Parus major/about").status_code == 502
    assert not list((app.state.engine.store.directory).glob("portraits/*"))


def test_attempts_are_counted_per_home_and_before_the_check():
    throttle = Throttle()
    # The same home, with another IPv6 address each time.
    allowed = [throttle.allow(f"2a01:e0a:1:2::{i:x}") for i in range(10)]
    assert allowed == [True] * 8 + [False] * 2
    assert throttle.allow("2a01:e0a:1:3::1") and throttle.allow("203.0.113.7")
    throttle.succeeded("2a01:e0a:1:2::1")
    assert throttle.allow("2a01:e0a:1:2::2")


def test_answers_are_private_and_protected(app, admin):
    page = admin.get("/api/session")
    assert page.headers["cache-control"] == "private, no-cache"
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["x-robots-tag"] == "noindex, nofollow"
    # Also when the answer is an error.
    assert TestClient(app).get("/api/visits").headers["x-frame-options"] == "DENY"


def test_the_cookie_is_secure_behind_https(app, admin):
    login = {"name": "Ada", "password": ADMIN["password"]}
    client = TestClient(app, base_url="https://wazo.example")
    assert "; Secure" in client.post("/api/login", json=login).headers["set-cookie"]


def test_a_device_can_stop_its_notifications(app, admin):
    device = {
        "endpoint": "https://web.push.apple.com/abc",
        "keys": {"p256dh": "key", "auth": "secret"},
    }
    assert admin.post("/api/notifications/subscribe", json=device).status_code == 204
    store = app.state.engine.store
    # Another account cannot remove it.
    admin.post("/api/users", json={"name": "Bob", "password": "long enough", "role": "viewer"})
    other = TestClient(app)
    other.post("/api/login", json={"name": "Bob", "password": "long enough"})
    body = {"endpoint": device["endpoint"]}
    other.post("/api/notifications/unsubscribe", json=body)
    assert len(store.query("SELECT * FROM subscriptions")) == 1
    assert admin.post("/api/notifications/unsubscribe", json=body).status_code == 204
    assert store.query("SELECT * FROM subscriptions") == []
