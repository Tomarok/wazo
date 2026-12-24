"""Where the bird is in a photo, so that a crop never cuts it.

YOLOX tiny (Apache-2.0) finds everyday objects, birds included. It runs once per photo and is
unloaded afterwards.
"""

import threading
from pathlib import Path

import numpy as np
from PIL import Image

from .classifier import release_memory
from .models import LOCATOR_FILE
from .motion import Box

SIZE = 416
BIRD = 14  # Among the 80 classes of the COCO dataset.
# Low on purpose: a wrong box only shifts the crop. Measured on 46 photos, a well hidden bird
# may score 0.08 and is still found at the right place.
MIN_SCORE = 0.05


class Locator:
    def __init__(self, directory: Path, threads: int = 2):
        self._path = directory / LOCATOR_FILE
        self._threads = threads
        self._lock = threading.Lock()

    def find(self, images: list[Image.Image]) -> list[Box | None]:
        """Left, top, right and bottom of the clearest bird of each photo, between 0 and 1."""
        if not images or not self._path.exists():
            return [None] * len(images)
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = self._threads
        options.enable_cpu_mem_arena = False
        with self._lock:
            session = onnxruntime.InferenceSession(
                str(self._path), options, providers=["CPUExecutionProvider"]
            )
            name = session.get_inputs()[0].name
            found = []
            for image in images:
                pixels, scale = _prepare(image)
                found.append(best_box(session.run(None, {name: pixels})[0][0], scale, image.size))
            del session
            release_memory()
        return found


def _prepare(image: Image.Image) -> tuple[np.ndarray, float]:
    """The photo in the top left corner of a grey square, as the model was trained."""
    scale = min(SIZE / image.width, SIZE / image.height)
    size = (round(image.width * scale), round(image.height * scale))
    canvas = np.full((SIZE, SIZE, 3), 114, dtype=np.float32)
    pixels = np.asarray(image.convert("RGB").resize(size, Image.Resampling.BILINEAR))
    canvas[: size[1], : size[0]] = pixels[:, :, ::-1]
    return canvas.transpose(2, 0, 1)[None], scale


def best_box(raw: np.ndarray, scale: float, size: tuple[int, int]) -> Box | None:
    """Reads the outputs of the model: one candidate per cell of three grids."""
    cells, strides = [], []
    for stride in (8, 16, 32):
        side = SIZE // stride
        y, x = np.mgrid[:side, :side]
        cells.append(np.stack([x, y], axis=-1).reshape(-1, 2))
        strides.append(np.full((side * side, 1), stride))
    cell, stride = np.concatenate(cells), np.concatenate(strides)
    scores = raw[:, 4] * raw[:, 5 + BIRD]
    best = int(scores.argmax())
    if scores[best] < MIN_SCORE:
        return None
    centre = (raw[best, :2] + cell[best]) * stride[best] / scale
    half = np.exp(raw[best, 2:4]) * stride[best] / scale / 2
    edges = np.concatenate([centre - half, centre + half]) / np.array([*size, *size])
    left, top, right, bottom = (round(float(edge), 3) for edge in edges.clip(0, 1))
    return (left, top, right, bottom) if right > left and bottom > top else None
