"""Motion detection on small grayscale frames, grouped into feeder visits."""

from dataclasses import dataclass, field

import numpy as np

Box = tuple[float, float, float, float]  # x0, y0, x1, y1 as fractions of the frame


@dataclass
class Sample:
    at: float
    area: float
    box: Box


@dataclass
class Visit:
    started_at: float
    ended_at: float
    samples: list[Sample] = field(default_factory=list)

    def best(self, count: int = 8, min_gap: float = 0.6) -> list[Sample]:
        """Largest samples, spread over time so they are not near-identical frames."""
        picked: list[Sample] = []
        for sample in sorted(self.samples, key=lambda s: s.area, reverse=True):
            if all(abs(sample.at - other.at) >= min_gap for other in picked):
                picked.append(sample)
            if len(picked) == count:
                break
        return picked


class MotionDetector:
    def __init__(
        self,
        threshold: int = 22,
        min_area: float = 0.004,
        max_area: float = 0.7,
        warmup: int = 10,
        learning_rate: float = 0.02,
        absorb_after: int = 450,
    ):
        self.threshold = threshold
        self.min_area = min_area
        self.max_area = max_area
        self.warmup = warmup
        self.learning_rate = learning_rate
        self.absorb_after = absorb_after
        self._background: np.ndarray | None = None
        self._age: np.ndarray | None = None
        self._seen = 0

    def feed(self, frame: np.ndarray, at: float) -> Sample | None:
        current = frame.astype(np.float32)
        if self._background is None:
            self._background = current
            self._age = np.zeros(current.shape, dtype=np.int32)
            self._seen = 1
            return None

        # Removing the median shift ignores exposure changes and passing clouds.
        diff = current - self._background
        changed = np.abs(diff - np.median(diff)) > self.threshold
        area = float(changed.mean())
        solid = _solid(changed)
        self._seen += 1

        if area > self.max_area:
            # Night mode switch or camera moved: start over. Learning only part of the new
            # scene would leave a difference that looks like one endless visit.
            self._background = current
            self._age = np.zeros(current.shape, dtype=np.int32)
            self._seen = 1
            return None
        if self._seen <= self.warmup:
            self._background += (current - self._background) * 0.5
            return None

        # Changed pixels are frozen: learning a perched bird would leave a ghost when it
        # flies off. A lasting change (seed added, feeder moved) is absorbed at once.
        self._age = np.where(changed, self._age + 1, 0)
        rate = np.where(changed, 0.0, self.learning_rate)
        rate[self._age > self.absorb_after] = 1.0
        self._background += (current - self._background) * rate

        area = float(solid.mean())
        if area < self.min_area:
            return None
        return Sample(at=at, area=area, box=_bounding_box(solid))


def _solid(mask: np.ndarray, size: int = 7, share: float = 0.6) -> np.ndarray:
    """Keep compact shapes only: leaves in the wind and video noise are scattered dots."""
    sums = np.pad(mask, ((size // 2 + 1, size // 2), (size // 2 + 1, size // 2))).astype(np.int32)
    sums = sums.cumsum(axis=0).cumsum(axis=1)
    around = sums[size:, size:] - sums[:-size, size:] - sums[size:, :-size] + sums[:-size, :-size]
    return mask & (around > share * size * size)


def _bounding_box(mask: np.ndarray) -> Box:
    height, width = mask.shape
    ys, xs = np.nonzero(mask)
    # Percentiles drop isolated noisy pixels far from the bird.
    x0, x1 = np.percentile(xs, [2, 98])
    y0, y1 = np.percentile(ys, [2, 98])
    return (x0 / width, y0 / height, (x1 + 1) / width, (y1 + 1) / height)


class VisitTracker:
    """Turns motion samples into visits, with a quiet period closing each one."""

    def __init__(self, min_samples: int = 3, quiet: float = 4.0, max_length: float = 60.0):
        self.min_samples = min_samples
        self.quiet = quiet
        self.max_length = max_length
        self._current: Visit | None = None

    def feed(self, sample: Sample | None, at: float) -> Visit | None:
        """Return a visit once it is over, otherwise None."""
        if sample:
            if self._current is None:
                self._current = Visit(started_at=at, ended_at=at)
            self._current.samples.append(sample)
            self._current.ended_at = at

        visit = self._current
        if visit is None:
            return None
        if at - visit.ended_at < self.quiet and at - visit.started_at < self.max_length:
            return None

        self._current = None
        return visit if len(visit.samples) >= self.min_samples else None
