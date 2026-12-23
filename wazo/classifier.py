"""Bird species classification with the Apache-2.0 iNaturalist MobileNet V2 model."""

import hashlib
import re
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .motion import Box

BASE_URL = "https://raw.githubusercontent.com/google-coral/test_data/master/"
MODEL_FILE = "mobilenet_v2_1.0_224_inat_bird_quant.tflite"
LABELS_FILE = "inat_bird_labels.txt"
SHA256 = {
    MODEL_FILE: "350fcd8cf1df1560060d464595dfed8b174b05792788052896004848d9ad04f9",
    LABELS_FILE: "a16108dfe3f8daff015b87a97ab6a17e717b9b1bccd719f6d8f747746d7b9277",
}
# Measured on 120 French photos: drops as many wrong names as right ones, and rejects outsiders.
MIN_REGIONAL_SHARE = 0.1
# Measured: 0.67 and more on empty feeders, 0.18 at most on 120 bird photos.
MAX_SCENERY = 0.5
LABEL_PATTERN = re.compile(r"^(?P<scientific>.+?)(?: \((?P<common>.+)\))?$")


@dataclass(frozen=True)
class Prediction:
    scientific: str
    common: str
    score: float


def parse_label(line: str) -> tuple[str, str]:
    match = LABEL_PATTERN.match(line.strip())
    if not match:
        return "", ""
    scientific = match["scientific"]
    return scientific, match["common"] or scientific


def rank(
    scores: np.ndarray,
    labels: list[tuple[str, str]],
    allowed: set[str] | None = None,
    count: int = 5,
) -> list[Prediction]:
    """Best predictions, limited to the species known in the user's region."""
    scores = scores.astype(np.float64)
    scores = scores * [name not in ("", "background") for name, _ in labels]
    if allowed:
        scores = scores * [name in allowed for name, _ in labels]
    total = scores.sum()
    if total <= 0:
        return []
    scores = scores / total
    return [
        Prediction(*labels[i], score=float(scores[i]))
        for i in scores.argsort()[::-1][:count]
        if scores[i] > 0
    ]


def shows_bird(scores: np.ndarray, labels: list[tuple[str, str]]) -> bool:
    """Whether at least one frame is more than plain scenery for the model."""
    scenery = np.array([name in ("", "background") for name, _ in labels])
    return bool((scores[:, scenery].sum(axis=1) < MAX_SCENERY).any())


def regional_share(
    scores: np.ndarray, labels: list[tuple[str, str]], allowed: set[str] | None
) -> float:
    """Part of the bird scores given to species of the region, between 0 and 1."""
    if not allowed:
        return 1.0
    birds = np.array([name not in ("", "background") for name, _ in labels])
    local = np.array([name in allowed for name, _ in labels])
    return float((scores * local).sum() / max((scores * birds).sum(), 1e-9))


def pick_frames(
    scores: np.ndarray,
    labels: list[tuple[str, str]],
    allowed: set[str] | None = None,
    count: int = 3,
) -> tuple[np.ndarray, np.ndarray]:
    """Most conclusive frames: blurred or empty ones spread their score over many species."""
    usable = np.array(
        [name not in ("", "background") and (not allowed or name in allowed) for name, _ in labels]
    )
    confidence = (scores * usable).max(axis=1)
    return confidence.argsort()[::-1][:count], confidence


def sharpness(image: Image.Image) -> float:
    """Variance of the Laplacian, measured at a fixed size to compare crops."""
    gray = np.asarray(image.convert("L").resize((256, 256)), dtype=np.float32)
    edges = 4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2]
    return float((edges - gray[1:-1, 2:]).var())


def crop_square(image: Image.Image, box: Box, margin: float = 1.5) -> Image.Image:
    """Square crop around a motion box, kept inside the image."""
    width, height = image.size
    x0, y0, x1, y1 = box[0] * width, box[1] * height, box[2] * width, box[3] * height
    side = min(max(x1 - x0, y1 - y0, 0.2 * height) * margin, width, height)
    left = min(max((x0 + x1 - side) / 2, 0), width - side)
    top = min(max((y0 + y1 - side) / 2, 0), height - side)
    return image.crop((round(left), round(top), round(left + side), round(top + side)))


def download_model(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in (MODEL_FILE, LABELS_FILE):
        target = directory / name
        if target.exists():
            continue
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(BASE_URL + name, timeout=60) as response:
            partial.write_bytes(response.read())
        if checksum(partial) != SHA256[name]:
            partial.unlink()
            raise ValueError(f"unexpected content for {name}")
        partial.rename(target)


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Classifier:
    def __init__(self, directory: Path, threads: int = 2):
        from ai_edge_litert.interpreter import Interpreter

        lines = (directory / LABELS_FILE).read_text().splitlines()
        self.labels = [parse_label(line) for line in lines]
        self._interpreter = Interpreter(str(directory / MODEL_FILE), num_threads=threads)
        self._interpreter.allocate_tensors()
        self._input = self._interpreter.get_input_details()[0]
        self._output = self._interpreter.get_output_details()[0]
        self._lock = threading.Lock()

    def scores(self, image: Image.Image) -> np.ndarray:
        size = tuple(self._input["shape"][1:3])
        pixels = np.asarray(image.convert("RGB").resize(size), dtype=np.uint8)[None]
        with self._lock:
            self._interpreter.set_tensor(self._input["index"], pixels)
            self._interpreter.invoke()
            raw = self._interpreter.get_tensor(self._output["index"])[0]
        scale, zero_point = self._output["quantization"]
        return (raw.astype(np.float64) - zero_point) * scale

    def classify(
        self, images: list[Image.Image], allowed: set[str] | None = None
    ) -> tuple[list[Prediction], int, bool]:
        """Predictions for one visit, the index of the best photo, and whether the region fits.

        A bird unknown in the region is ranked among all species instead of being
        forced into the least unlikely local one.
        """
        if not images:
            return [], 0, False
        scores = np.array([self.scores(image) for image in images])
        if not shows_bird(scores, self.labels):
            return [], 0, False
        local = regional_share(scores.mean(axis=0), self.labels, allowed) >= MIN_REGIONAL_SHARE
        if not local:
            allowed = None
        order, confidence = pick_frames(scores, self.labels, allowed)
        found = rank(scores[order].mean(axis=0), self.labels, allowed)
        if not found:
            return [], 0, False
        clarity = np.array([sharpness(image) for image in images])
        return found, int(np.argmax(confidence * clarity / max(clarity.max(), 1e-9))), local
