"""driftpath — human-like pointer paths.

Zero dependencies. Pure arithmetic, no I/O, deterministic with a seed.
Ported 1:1 from the JavaScript package of the same name.
"""

from __future__ import annotations

import math
import random
from typing import Callable, Iterator, List, NamedTuple, Optional, Sequence, Union

__all__ = [
    "PathPoint",
    "drift_path",
    "stream_path",
    "fit_duration",
    "create_rng",
    "resolve_easing",
    "version",
    "__version__",
]

version = __version__ = "1.0.1"

DEFAULT_TARGET_WIDTH = 24.0
DEFAULT_BASE_MS = 180.0
DEFAULT_SCALE_MS = 140.0

Number = Union[int, float]


class PathPoint(NamedTuple):
    """One sample of a path: x, y, and normalized time t in [0, 1]."""

    x: float
    y: float
    t: float


# --- easing -----------------------------------------------------------------


def min_jerk(t: float) -> float:
    """Minimum-jerk easing: zero velocity and acceleration at both ends."""
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def in_out_cubic(t: float) -> float:
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - math.pow(-2.0 * t + 2.0, 3) / 2.0


def out_cubic(t: float) -> float:
    return 1.0 - math.pow(1.0 - t, 3.0)


def linear(t: float) -> float:
    return t


_EASINGS = {
    "min_jerk": min_jerk,
    "minJerk": min_jerk,
    "in_out_cubic": in_out_cubic,
    "inOutCubic": in_out_cubic,
    "out_cubic": out_cubic,
    "outCubic": out_cubic,
    "linear": linear,
}

EasingName = str
EasingFn = Callable[[float], float]


def resolve_easing(easing: Union[EasingName, EasingFn, None]) -> EasingFn:
    if callable(easing):
        return easing
    if easing is None:
        return min_jerk
    try:
        return _EASINGS[easing]
    except KeyError:
        raise TypeError(
            'driftpath: unknown easing "%s". Use min_jerk, in_out_cubic, out_cubic, '
            "linear or a callable." % (easing,)
        ) from None


# --- deterministic randomness ----------------------------------------------


def create_rng(seed: Optional[int] = None) -> Callable[[], float]:
    """Deterministic PRNG (mulberry32) returning floats in [0, 1).

    Omit the seed for :func:`random.random`.
    """
    if seed is None:
        return random.random
    a = int(seed) & 0xFFFFFFFF or 0x9E3779B9

    def rng() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ (a >> 15)) * (a | 1)) & 0xFFFFFFFF
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) ^ t) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    return rng


# --- timing -----------------------------------------------------------------


def fit_duration(distance: Number, *, target_width: Number = DEFAULT_TARGET_WIDTH,
                 base: Number = DEFAULT_BASE_MS, scale: Number = DEFAULT_SCALE_MS) -> float:
    """Fitts's-law style estimate of a natural travel time in milliseconds.

    ``base + scale * log2(distance / target_width + 1)``. Returns ``0.0``
    for zero distance.
    """
    if not isinstance(distance, (int, float)) or isinstance(distance, bool) or distance < 0 or math.isnan(distance):
        raise ValueError("driftpath: distance must be a non-negative number")
    if distance == 0:
        return 0.0
    return float(base) + float(scale) * math.log2(distance / max(float(target_width), 0.001) + 1.0)


def _point_xy(p, label: str):
    if isinstance(p, (tuple, list)) and len(p) == 2:
        x, y = p
    else:
        x = getattr(p, "x", None)
        y = getattr(p, "y", None)
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not isinstance(y, (int, float)) or isinstance(y, bool) \
            or math.isnan(x) or math.isnan(y):
        raise TypeError("driftpath: %s must be a point like (x, y) or an object with x/y" % label)
    return float(x), float(y)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


# --- the path ---------------------------------------------------------------


def drift_path(start, end, *, seed: Optional[int] = None, duration: Optional[Number] = None,
               steps: Optional[int] = None, wobble: Optional[Number] = None,
               tremor: Number = 0.5, overshoot: bool = True,
               settle: Number = 0.82, easing: Union[EasingName, EasingFn, None] = None) -> List[PathPoint]:
    """Generate a human-like path from ``start`` to ``end``.

    Returns a list of :class:`PathPoint`. The first point is exactly ``start``
    with ``t == 0``; the last is exactly ``end`` with ``t == 1``.
    """
    sx, sy = _point_xy(start, "start")
    ex, ey = _point_xy(end, "end")

    rng = create_rng(seed)
    dx = ex - sx
    dy = ey - sy
    distance = math.hypot(dx, dy)

    if duration is None:
        duration_ms = fit_duration(distance)
    else:
        if not isinstance(duration, (int, float)) or duration < 0:
            raise ValueError("driftpath: duration must be a non-negative number")
        duration_ms = float(duration)

    if steps is None:
        n = max(2, round(duration_ms / 16) + 1)
    else:
        n = round(steps)
    n = int(_clamp(n, 2, 10000))

    if distance < 1e-9:
        return [PathPoint(sx, sy, 1.0 if n == 1 else i / (n - 1)) for i in range(n)]

    ease = resolve_easing(easing)

    ux, uy = dx / distance, dy / distance
    nx, ny = -uy, ux

    # curve: cubic bezier with perpendicular drift on each control point
    if wobble is None:
        wob = min(26.0, distance * 0.08)
    else:
        wob = max(0.0, float(wobble))
    wobble_scale = _clamp(distance / 160.0, 0.0, 1.0)
    bend1 = (rng() * 2.0 - 1.0) * wob * wobble_scale
    bend2 = (rng() * 2.0 - 1.0) * wob * wobble_scale
    a1 = 0.28 + rng() * 0.1
    a2 = 0.66 + rng() * 0.1

    p0x, p0y = sx, sy
    c1x = sx + ux * (distance * a1) + nx * bend1
    c1y = sy + uy * (distance * a1) + ny * bend1
    c2x = sx + ux * (distance * a2) + nx * bend2
    c2y = sy + uy * (distance * a2) + ny * bend2

    # overshoot: small overshoot past the target, then an eased settle back
    want_overshoot = bool(overshoot)
    overshoot_px = (3.0 + rng() * 5.0) if (want_overshoot and distance >= 40.0) else 0.0
    os_frac = min(0.04, overshoot_px / distance)
    settle_at = _clamp(float(settle), 0.5, 0.98)

    # micro tremor: two sines per axis, fading to zero at both ends
    tremor_amt = max(0.0, float(tremor))
    f = [0.9 + rng() * 0.8, 2.1 + rng() * 1.2, 0.9 + rng() * 0.8, 2.1 + rng() * 1.2]
    ph = [rng() * math.pi * 2.0 for _ in range(4)]

    def bake(s: float):
        if s <= 1.0:
            sc = max(s, 0.0)
            inv = 1.0 - sc
            b0 = inv * inv * inv
            b1 = 3.0 * inv * inv * sc
            b2 = 3.0 * inv * sc * sc
            b3 = sc * sc * sc
            return (b0 * p0x + b1 * c1x + b2 * c2x + b3 * ex,
                    b0 * p0y + b1 * c1y + b2 * c2y + b3 * ey)
        extra = (s - 1.0) * distance
        return (ex + ux * extra, ey + uy * extra)

    def progress(t: float) -> float:
        if os_frac == 0.0:
            return ease(t)
        if t <= settle_at:
            return (1.0 + os_frac) * ease(t / settle_at)
        return 1.0 + os_frac * (1.0 - ease((t - settle_at) / (1.0 - settle_at)))

    points: List[PathPoint] = []
    for i in range(n):
        t = i / (n - 1)
        x, y = bake(progress(t))

        if tremor_amt > 0.0 and 0.0 < t < 1.0:
            env = math.pow(math.sin(math.pi * t), 1.5)
            tx = tremor_amt * env * (math.sin(2.0 * math.pi * f[0] * t + ph[0]) * 0.6
                                     + math.sin(2.0 * math.pi * f[1] * t + ph[1]) * 0.4)
            ty = tremor_amt * env * (math.sin(2.0 * math.pi * f[2] * t + ph[2]) * 0.6
                                     + math.sin(2.0 * math.pi * f[3] * t + ph[3]) * 0.4)
            x += tx
            y += ty

        points.append(PathPoint(x, y, t))

    # pin the endpoints exactly
    points[0] = PathPoint(sx, sy, 0.0)
    points[n - 1] = PathPoint(ex, ey, 1.0)
    return points


def stream_path(start, end, **options) -> Iterator[PathPoint]:
    """Lazily yield the same points as :func:`drift_path`."""
    yield from drift_path(start, end, **options)
