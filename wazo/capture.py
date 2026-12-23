"""Camera capture: one ffmpeg process feeds the live view, the buffer and detection."""

import io
import logging
import re
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .motion import MotionDetector, Visit, VisitTracker

log = logging.getLogger("wazo.capture")

WIDTH, HEIGHT, FPS = 320, 180, 5
SEGMENT_SECONDS = 2
BUFFER_SEGMENTS = 60
SEGMENT_PATTERN = re.compile(r"^seg_(\d+)\.ts$")
CREDENTIALS_PATTERN = re.compile(r"//[^/@\s]+@")


def redact(text: str) -> str:
    """Hide the user name and password of a stream URL."""
    return CREDENTIALS_PATTERN.sub("//***@", text)


def capture_command(source: str, buffer: Path) -> list[str]:
    options = ["-rtsp_transport", "tcp", "-timeout", "10000000"]
    if not source.startswith("rtsp"):
        options = ["-re", "-stream_loop", "-1"]  # Local file, for development and tests.
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *options, "-i", source,
        "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy", "-c:a", "aac", "-ac", "1",
        "-f", "hls", "-hls_time", str(SEGMENT_SECONDS), "-hls_list_size", "5",
        "-hls_delete_threshold", str(BUFFER_SEGMENTS),
        "-hls_flags", "delete_segments+omit_endlist+temp_file",
        "-strftime", "1", "-hls_segment_filename", str(buffer / "seg_%s.ts"),
        str(buffer / "live.m3u8"),
        "-map", "0:v:0", "-vf", f"fps={FPS},scale={WIDTH}:{HEIGHT}", "-pix_fmt", "gray",
        "-f", "rawvideo", "pipe:1",
    ]  # fmt: skip


@dataclass(frozen=True)
class Segment:
    path: Path
    started_at: float


def list_segments(buffer: Path) -> list[Segment]:
    found = []
    for path in buffer.iterdir():
        if match := SEGMENT_PATTERN.match(path.name):
            found.append(Segment(path, float(match[1])))
    return sorted(found, key=lambda s: s.started_at)


def select_segments(segments: list[Segment], start: float, end: float) -> list[Segment]:
    """Segments overlapping [start, end]. Each one ends where the next begins."""
    chosen = []
    for index, segment in enumerate(segments):
        following = segments[index + 1].started_at if index + 1 < len(segments) else float("inf")
        if segment.started_at < end and following > start:
            chosen.append(segment)
    return chosen


def write_clip(segments: list[Segment], target: Path) -> None:
    source = "concat:" + "|".join(str(s.path) for s in segments)
    partial = target.with_suffix(".part.mp4")
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", source,
         "-c", "copy", "-movflags", "+faststart", str(partial)],
        check=True, timeout=60, capture_output=True,
    )  # fmt: skip
    partial.rename(target)


def read_frame(clip: Path, offset: float) -> Image.Image | None:
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", f"{max(offset, 0):.2f}",
         "-i", str(clip), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "pipe:1"],
        check=False, timeout=30, capture_output=True,
    )  # fmt: skip
    if result.returncode or not result.stdout:
        return None
    return Image.open(io.BytesIO(result.stdout)).convert("RGB")


class Capture:
    """Keeps ffmpeg running and reports finished visits."""

    def __init__(self, source: str, buffer: Path, on_visit: Callable[[Visit], None]):
        self.source = source
        self.buffer = buffer
        self.on_visit = on_visit
        self.online = False
        self.last_error = ""
        self._stop = threading.Event()
        self._process: subprocess.Popen | None = None
        self._thread = threading.Thread(target=self._run, name="capture", daemon=True)

    def start(self) -> None:
        self.buffer.mkdir(parents=True, exist_ok=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._process:
            self._process.terminate()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        delay = 1
        while not self._stop.is_set():
            began = time.monotonic()
            try:
                self._capture()
            except Exception:
                log.exception("capture failed")
            self.online = False
            if self._stop.is_set():
                break
            delay = 1 if time.monotonic() - began > 60 else min(delay * 2, 30)
            log.warning("camera offline, retrying in %ss: %s", delay, self.last_error)
            self._stop.wait(delay)

    def _capture(self) -> None:
        for segment in list_segments(self.buffer):
            segment.path.unlink(missing_ok=True)
        detector, tracker = MotionDetector(), VisitTracker()
        size = WIDTH * HEIGHT
        self._process = process = subprocess.Popen(
            capture_command(self.source, self.buffer),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        errors = threading.Thread(target=self._read_errors, args=(process,), daemon=True)
        errors.start()
        try:
            while data := process.stdout.read(size):
                if len(data) < size:
                    break
                self.online = True
                at = time.time()
                frame = np.frombuffer(data, dtype=np.uint8).reshape(HEIGHT, WIDTH)
                if visit := tracker.feed(detector.feed(frame, at), at):
                    self.on_visit(visit)
        finally:
            process.kill()
            process.wait()
            errors.join(timeout=2)

    def _read_errors(self, process: subprocess.Popen) -> None:
        for line in process.stderr:
            self.last_error = redact(line.decode(errors="replace").strip())
