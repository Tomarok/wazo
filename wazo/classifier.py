"""Bird species classification.

Three Apache-2.0 models work together: a small worldwide one (iNaturalist MobileNet V2), a
better one that only knows European birds (ConvNeXt from the Birder project), and a heavy one
(RoPE ViT, same project) that is only loaded when the second one hesitates.
"""

import ctypes
import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .models import EUROPE_FILE, EXPERT_FILE, LABELS_FILE, MODEL_FILE
from .motion import Box

# Species of the European model, in the order of its outputs, named like everywhere in Wazo.
EUROPE_SPECIES = Path(__file__).with_name("europe.json")
# Part of the region's species the European model must know to be used there.
MIN_COVERAGE = 0.8
# The European model names a bird the worldwide one finds foreign only when this sure. Measured
# on 96 photos of American birds: 7 % get a European name, against 30 % without this rule.
SURE = 0.9
# Below this score, a better but slower opinion is asked. Measured on 331 French photos: 87 %
# right and 2 % wrong, against 76 % and 3 % without the heavy model.
DOUBT = 0.8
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


def crop_square(
    image: Image.Image, box: Box, margin: float = 1.5, smallest: float = 0.3
) -> Image.Image:
    """Square crop around a motion box, kept inside the image."""
    width, height = image.size
    x0, y0, x1, y1 = box[0] * width, box[1] * height, box[2] * width, box[3] * height
    side = min(max((x1 - x0) * margin, (y1 - y0) * margin, smallest * height), width, height)
    left = min(max((x0 + x1 - side) / 2, 0), width - side)
    top = min(max((y0 + y1 - side) / 2, 0), height - side)
    return image.crop((round(left), round(top), round(left + side), round(top + side)))


class EuropeanModel:
    """Loaded on first use: about 300 MB of memory for the usual one, 500 MB for the heavy one."""

    def __init__(self, path: Path, size: int, mean, std, threads: int = 2, keep: bool = True):
        self._path, self._size, self._threads, self._keep = path, size, threads, keep
        self._mean, self._std = np.float32(mean), np.float32(std)
        outputs = json.loads(EUROPE_SPECIES.read_text())
        species = sorted(set(outputs))
        self.labels = [(name, name) for name in species]
        self._column = np.array([species.index(name) for name in outputs])
        self._session = None

    def covers(self, allowed: set[str] | None) -> bool:
        known = {name for name, _ in self.labels}
        return bool(allowed) and len(allowed & known) >= MIN_COVERAGE * len(allowed)

    def scores(self, images: list[Image.Image]) -> np.ndarray:
        if self._session is None:
            self._session = load_onnx(self._path, self._threads, self._keep)
        try:
            return np.array([self._one(image) for image in images])
        finally:
            if not self._keep:
                self._session = None
                release_memory()

    def _one(self, image: Image.Image) -> np.ndarray:
        size = (self._size, self._size)
        resized = image.convert("RGB").resize(size, Image.Resampling.BICUBIC)
        pixels = (np.asarray(resized, dtype=np.float32) / 255 - self._mean) / self._std
        name = self._session.get_inputs()[0].name
        raw = self._session.run(None, {name: pixels.transpose(2, 0, 1)[None]})[0][0]
        odds = np.exp(raw.astype(np.float64) - raw.max())
        # Two outputs may stand for one species, such as wild and feral pigeons.
        return np.bincount(self._column, weights=odds / odds.sum(), minlength=len(self.labels))


def load_onnx(path: Path, threads: int, keep: bool):
    """Session of a model. The library is told not to report its use to its publisher."""
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    options.enable_cpu_mem_arena = keep
    return onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def release_memory() -> None:
    """Give the memory of an unloaded model back to the system, which glibc keeps otherwise."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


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
        half = (0.5, 0.5, 0.5)
        self.europe = EuropeanModel(directory / EUROPE_FILE, 384, half, half, threads)
        self.expert = EuropeanModel(
            directory / EXPERT_FILE,
            336,
            (0.5191, 0.5306, 0.4877),
            (0.2316, 0.2304, 0.2588),
            threads,
            keep=False,
        )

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
        found = []
        if self.europe.covers(allowed):
            european = self.europe.scores(images)
            order, confidence = pick_frames(european, self.europe.labels, allowed)
            found = rank(european[order].mean(axis=0), self.europe.labels, allowed)
            if not found or found[0].score < (DOUBT if local else SURE):
                expert = self.expert.scores([images[i] for i in order])
                found = rank(expert.mean(axis=0), self.expert.labels, allowed)
            if local or (found and found[0].score >= SURE):
                local = True
            else:
                found = []
        if not found:
            allowed = allowed if local else None
            order, confidence = pick_frames(scores, self.labels, allowed)
            found = rank(scores[order].mean(axis=0), self.labels, allowed)
        if not found:
            return [], 0, False
        clarity = np.array([sharpness(image) for image in images])
        return found, int(np.argmax(confidence * clarity / max(clarity.max(), 1e-9))), local
