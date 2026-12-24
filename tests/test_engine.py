from pathlib import Path
from urllib.error import HTTPError

import numpy as np
import pytest
from PIL import Image, ImageFilter

from wazo.capture import Segment, redact, select_segments
from wazo.classifier import (
    MIN_REGIONAL_SHARE,
    Classifier,
    EuropeanModel,
    Prediction,
    crop_square,
    parse_label,
    pick_frames,
    rank,
    regional_share,
    sharpness,
    shows_bird,
)
from wazo.groq import identify
from wazo.motion import MotionDetector, VisitTracker
from wazo.processor import Processor
from wazo.store import Store


def scene(level=90, bird=None):
    rng = np.random.default_rng(1)
    frame = rng.integers(level - 4, level + 4, (180, 320)).astype(np.uint8)
    if bird:
        x, y = bird
        frame[y : y + 30, x : x + 30] = 220
    return frame


def play(frames, detector=None, tracker=None):
    detector, tracker = detector or MotionDetector(), tracker or VisitTracker()
    visits = []
    for index, frame in enumerate(frames):
        at = index / 5
        if visit := tracker.feed(detector.feed(frame, at), at):
            visits.append(visit)
    return visits


def test_bird_visit_is_reported_once_with_its_position():
    frames = [scene()] * 20 + [scene(bird=(100, 60))] * 25 + [scene()] * 40
    (visit,) = play(frames)
    assert 3.9 <= visit.started_at <= 4.3
    x0, y0, x1, y1 = visit.best(1)[0].box
    assert abs(x0 - 100 / 320) < 0.02 and abs(x1 - 130 / 320) < 0.02
    assert abs(y0 - 60 / 180) < 0.02 and abs(y1 - 90 / 180) < 0.02


def test_static_scene_and_exposure_change_are_ignored():
    assert play([scene()] * 60) == []
    assert play([scene()] * 20 + [scene(level=130)] * 60) == []


def test_a_new_scene_is_learned_at_once():
    """Night mode switch: most of the image changes, by very different amounts."""
    ramp = np.linspace(0, 1, 320)[None, :] * np.ones((180, 1))
    night = np.clip(scene() + 240 * ramp - 80, 0, 255).astype(np.uint8)
    assert play([scene()] * 20 + [night] * 400) == []
    bird = night.copy()
    bird[60:90, 100:130] = 255
    assert len(play([scene()] * 20 + [night] * 30 + [bird] * 25 + [night] * 40)) == 1


def test_single_flash_is_not_a_visit():
    assert play([scene()] * 20 + [scene(bird=(50, 50))] + [scene()] * 40) == []


def test_leaves_and_video_noise_are_not_a_visit():
    rng = np.random.default_rng(2)
    windy = []
    for _ in range(100):
        frame = scene()
        frame[rng.random(frame.shape) < 0.1] = 220
        windy.append(frame)
    assert play([scene()] * 20 + windy) == []


def test_empty_feeder_is_told_from_an_unknown_bird():
    labels = [("Parus major", "Great Tit"), ("Corvus corax", "Raven"), ("background", "background")]
    empty = [0.02, 0.05, 0.85]
    unsure = [0.2, 0.25, 0.1]
    assert not shows_bird(np.array([empty, empty]), labels)
    assert shows_bird(np.array([empty, unsure]), labels)


def test_perched_bird_stays_detected():
    visits = play([scene()] * 20 + [scene(bird=(100, 60))] * 200 + [scene()] * 40)
    assert len(visits) == 1
    assert visits[0].ended_at - visits[0].started_at > 38


def test_lasting_change_is_absorbed():
    visits = play([scene()] * 20 + [scene(bird=(100, 60))] * 900)
    assert len(visits) == 2  # One full-length visit, then the end of the absorption period.


def test_clip_includes_the_seconds_before_arrival():
    segments = [Segment(Path(f"seg_{t}.ts"), t) for t in range(100, 120, 2)]
    chosen = select_segments(segments, start=105, end=111)
    assert [s.started_at for s in chosen] == [104, 106, 108, 110]


def test_ranking_keeps_only_regional_species():
    labels = [
        parse_label(x)
        for x in (
            "Spinus psaltria (Lesser Goldfinch)",
            "Cyanistes caeruleus (Eurasian Blue Tit)",
            "background",
        )
    ]
    scores = np.array([0.6, 0.3, 0.1])
    assert rank(scores, labels)[0].common == "Lesser Goldfinch"
    best = rank(scores, labels, {"Cyanistes caeruleus"})
    assert [(p.common, p.score) for p in best] == [("Eurasian Blue Tit", 1.0)]
    assert rank(scores, labels, {"Unknown species"}) == []


def european(answer):
    model = EuropeanModel(Path("unused"), 8, 0.5, 0.5)
    model.labels = [("Parus major", "Parus major"), ("Nannus troglodytes", "Wren")]
    model.scores = lambda images: np.array([answer] * len(images))
    return model


def models(world, europe, expert=(0.5, 0.5)):
    """Classifier whose models always answer the same thing."""
    model = Classifier.__new__(Classifier)
    model.labels = [("Parus major", "Great Tit"), ("Cardinalis cardinalis", "Cardinal")]
    model.scores = lambda image: np.array(world)
    model.europe, model.expert = european(europe), european(expert)
    return model


def test_the_european_models_name_the_birds_of_a_european_region():
    image, region = Image.new("RGB", (64, 64)), {"Parus major", "Nannus troglodytes"}
    # Unknown to the worldwide model, which takes the wren for a foreign bird.
    found, _, local = models([0.01, 0.9], [0.04, 0.96]).classify([image], region)
    assert (found[0].scientific, local) == ("Nannus troglodytes", True)
    # A real foreign bird: the European models hesitate.
    found, _, local = models([0.01, 0.9], [0.2, 0.7]).classify([image], region)
    assert (found[0].scientific, local) == ("Cardinalis cardinalis", False)
    # Another continent: only the worldwide model is used.
    found, _, local = models([0.01, 0.9], [0.0, 1.0]).classify([image], {"Cardinalis cardinalis"})
    assert (found[0].scientific, local) == ("Cardinalis cardinalis", True)


def test_the_heavy_model_is_only_asked_when_in_doubt():
    image, region = Image.new("RGB", (64, 64)), {"Parus major", "Nannus troglodytes"}
    found, _, _ = models([0.9, 0.0], [0.85, 0.15], expert=(0.0, 1.0)).classify([image], region)
    assert found[0].scientific == "Parus major"
    found, _, _ = models([0.9, 0.0], [0.75, 0.25], expert=(0.0, 1.0)).classify([image], region)
    assert found[0].scientific == "Nannus troglodytes"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (("Troglodytes troglodytes", 0.9), ("Nannus troglodytes", 0.9, True)),
        (("Nannus troglodytes", 0.7), ("Parus major", 0.5, True)),  # Not sure enough.
        (("Parus major", 0.7), ("Parus major", 0.7, True)),  # Agrees with the local models.
        (("Cardinalis cardinalis", 1.0), ("Parus major", 0.5, True)),  # Not in the region.
        (None, ("Parus major", 0.5, True)),
    ],
)
def test_groq_is_believed_only_when_sure_or_in_agreement(tmp_path, monkeypatch, answer, expected):
    store = Store(tmp_path)
    region = {"Parus major", "Nannus troglodytes"}
    processor = Processor(store, tmp_path, None, lambda: region)
    asked = []
    monkeypatch.setattr("wazo.groq.identify", lambda *args: asked.append(args) or answer)
    guess = [Prediction("Parus major", "Great Tit", 0.5)]
    image = Image.new("RGB", (64, 64))
    assert processor.ask_online(image, guess, True) == (guess, True) and not asked
    store.save_settings({"groq_key": "gsk_good", "region": {"id": 1, "name": "France"}})
    found, local = processor.ask_online(image, guess, True)
    assert (found[0].scientific, found[0].score, local) == expected
    assert asked[0][0] == "gsk_good" and asked[0][2] == "France"


def test_a_groq_failure_never_loses_the_visit(monkeypatch):
    image = Image.new("RGB", (2000, 1000))
    reply = {"choices": [{"message": {"content": '{"species": "Parus major", "confidence": 0.9}'}}]}
    monkeypatch.setattr("wazo.groq._call", lambda *args, **kwargs: reply)
    assert identify("key", image) == ("Parus major", 0.9)
    for content in ('{"species": null, "confidence": 0}', "no idea", "[]", "{}"):
        reply["choices"][0]["message"]["content"] = content
        assert identify("key", image) is None
    for error in (TimeoutError(), HTTPError("", 429, "", {}, None)):

        def fail(*args, error=error, **kwargs):
            raise error

        monkeypatch.setattr("wazo.groq._call", fail)
        assert identify("key", image) is None


def test_a_bird_from_elsewhere_is_not_forced_into_the_region():
    labels = [("Cyanocitta cristata", "Blue Jay"), ("Columba livia", "Rock Pigeon")]
    france = {"Columba livia"}
    assert regional_share(np.array([0.95, 0.01]), labels, france) < MIN_REGIONAL_SHARE
    assert regional_share(np.array([0.3, 0.6]), labels, france) > MIN_REGIONAL_SHARE
    assert regional_share(np.array([0.95, 0.01]), labels, None) == 1.0


def test_conclusive_frames_are_preferred():
    labels = [("a", "A"), ("b", "B"), ("background", "background")]
    scores = np.array([[0.1, 0.1, 0.8], [0.9, 0.0, 0.1], [0.3, 0.2, 0.0]])
    order, _ = pick_frames(scores, labels, count=2)
    assert list(order) == [1, 2]


def test_sharpness_drops_with_blur():
    noise = np.random.default_rng(1).integers(0, 255, (300, 300), dtype=np.uint8)
    image = Image.fromarray(noise)
    assert sharpness(image) > 5 * sharpness(image.filter(ImageFilter.GaussianBlur(3)))


def test_crop_stays_square_and_inside_the_image():
    crop = crop_square(Image.new("RGB", (2560, 1440)), (0.9, 0.9, 1.0, 1.0))
    assert crop.width == crop.height
    assert 0 < crop.width <= 1440


def test_credentials_are_redacted():
    assert (
        redact("rtsp://user:secret@10.1.1.1/stream1 failed") == "rtsp://***@10.1.1.1/stream1 failed"
    )
