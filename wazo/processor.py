"""Turns a finished visit into a clip, a photo and a species."""

import json
import logging
import queue
import threading
import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from . import groq, regions
from .capture import list_segments, read_frame, select_segments, write_clip
from .classifier import DOUBT, Classifier, Prediction, crop_square
from .motion import Visit
from .store import Store

log = logging.getLogger("wazo.processor")

BEFORE, AFTER = 5.0, 3.0


class Processor:
    def __init__(
        self,
        store: Store,
        buffer: Path,
        classifier: Classifier,
        allowed: Callable[[], set[str] | None] = lambda: None,
        on_visit: Callable[[dict], None] = lambda visit: None,
    ):
        self.store = store
        self.buffer = buffer
        self.classifier = classifier
        self.allowed = allowed
        self.on_visit = on_visit
        self._queue: queue.Queue[Visit | None] = queue.Queue(maxsize=20)
        self._thread = threading.Thread(target=self._run, name="processor", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._queue.put(None)
        self._thread.join(timeout=30)

    def submit(self, visit: Visit) -> None:
        try:
            self._queue.put_nowait(visit)
        except queue.Full:
            log.warning("visit dropped, processing is too slow")

    def _run(self) -> None:
        while visit := self._queue.get():
            try:
                self.process(visit)
            except Exception:
                log.exception("visit could not be processed")

    def process(self, visit: Visit) -> dict | None:
        start, end = visit.started_at - BEFORE, visit.ended_at + AFTER
        segments = self._wait_for_segments(start, end)
        if not segments:
            log.warning("no video in the buffer for this visit")
            return None

        visit_id = self.store.add_visit(visit.started_at, visit.ended_at)
        clip, photo = self.store.clip_path(visit_id), self.store.photo_path(visit_id)
        try:
            write_clip(segments, clip)
            origin = segments[0].started_at
            frames, crops = [], []
            for sample in visit.best():
                if frame := read_frame(clip, sample.at - origin):
                    frames.append(frame)
                    crops.append(crop_square(frame, sample.box))
            found, best, local = self.classifier.classify(crops, self.allowed())
            if frames and not found:
                log.info("nothing but scenery, visit dropped")
                self.store.delete_visit(visit_id)
                return None
            if frames:
                frames[best].save(photo, quality=88)
                if not local or found[0].score < DOUBT:
                    found, local = self.ask_online(crops[best], found, local)
        except Exception:
            self.store.delete_visit(visit_id)
            raise

        confident = local and bool(found) and found[0].score >= self.store.settings()["min_score"]
        self.store.execute(
            "UPDATE visits SET species = ?, score = ?, suggestions = ?, bytes = ? WHERE id = ?",
            found[0].scientific if confident else None,
            found[0].score if found else None,
            json.dumps([[p.scientific, p.common, round(p.score, 3)] for p in found]),
            sum(path.stat().st_size for path in (clip, photo) if path.exists()),
            visit_id,
        )
        saved = self.store.visit(visit_id)
        self.on_visit(saved)
        return saved

    def ask_online(
        self, crop: Image.Image, found: list[Prediction], local: bool
    ) -> tuple[list[Prediction], bool]:
        """Opinion of Groq, kept only if it is sure of itself or agrees with the local models."""
        settings = self.store.settings()
        if not settings["groq_key"]:
            return found, local
        place = (settings["region"] or {}).get("name", "")
        answer = groq.identify(settings["groq_key"], crop, place)
        if not answer:
            return found, local
        known = self.allowed() or {name for name, _ in self.classifier.labels}
        name, score = regions.known_name(answer[0], known), answer[1]
        log.info("Groq: %s, %.2f", answer[0], score)
        if not name:
            return found, local
        if local and found[0].scientific == name:
            score = max(score, found[0].score)
        elif score < DOUBT:
            return found, local
        others = [p for p in found if p.scientific != name]
        return [Prediction(name, name, score), *others][:5], True

    def _wait_for_segments(self, start: float, end: float, patience: float = 12.0):
        """The last useful segment is complete once a later one exists."""
        deadline = time.monotonic() + patience
        while time.monotonic() < deadline:
            segments = list_segments(self.buffer)
            if segments and segments[-1].started_at >= end:
                break
            time.sleep(0.5)
        # The newest file may still be growing, so it is never used.
        return select_segments(list_segments(self.buffer)[:-1], start, end)
