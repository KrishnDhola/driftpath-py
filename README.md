# driftpath

Human-like pointer paths. Zero dependencies.

Give it two points, get back a list of `(x, y, t)` samples that move the way a hand on a real mouse does: a smooth minimum-jerk ease, a gentle curved drift, a faint muscular tremor, and a small overshoot that settles back onto the target.

Pure Python, no I/O, deterministic with a seed. Works anywhere: game loops, robotics planning, UI mockups, tests.

## Install

```sh
pip install driftpath
```

## Quick start

```python
from driftpath import drift_path

points = drift_path(
    (120, 80),    # start
    (840, 410),   # end
    seed=42,      # optional, makes it deterministic
)

points[0]    # PathPoint(x=120.0, y=80.0, t=0.0)
points[-1]   # PathPoint(x=840.0, y=410.0, t=1.0)
```

Points are `PathPoint` named tuples — unpack them, index them, or read `.x`, `.y`, `.t`.

### Drive a loop

```python
import time
from driftpath import drift_path

path = drift_path((40, 40), (900, 500), seed=7)
duration = 0.95  # seconds
start = time.perf_counter()

while True:
    t = min((time.perf_counter() - start) / duration, 1.0)
    p = next(pt for pt in reversed(path) if pt.t <= t)
    move_cursor(p.x, p.y)
    if t >= 1.0:
        break
    time.sleep(1 / 60)
```

### Stream instead of building a list

```python
from driftpath import stream_path

for x, y, t in stream_path((0, 0), (500, 200)):
    ...
```

### Pick a natural duration yourself

```python
from driftpath import fit_duration

fit_duration(900)                        # ~853 ms
fit_duration(900, target_width=48)       # larger target -> faster
```

### Deterministic randomness

```python
from driftpath import create_rng

rng = create_rng(1337)   # mulberry32, floats in [0, 1)
```

## API

### `drift_path(start, end, *, ...) -> list[PathPoint]`

- `start`, `end` — `(x, y)` tuples/lists or any object with `.x` / `.y`.
- First returned point is exactly `start` with `t == 0`; last is exactly `end` with `t == 1`.

| Keyword | Type | Default | What it does |
| --- | --- | --- | --- |
| `seed` | `int` | random | Makes the path fully deterministic. |
| `duration` | `float` (ms) | `fit_duration(distance)` | Total travel time. Used to derive the default step count. |
| `steps` | `int` | `round(duration / 16) + 1` | Number of points to return (min 2, max 10000). |
| `wobble` | `float` (px) | `min(26, distance * 0.08)` | Max perpendicular curve drift. |
| `tremor` | `float` (px) | `0.5` | Micro jitter amplitude, fades to zero at both ends. |
| `overshoot` | `bool` | `True` | Overshoot past the target (3–8 px) and settle back. |
| `settle` | `float` | `0.82` | Fraction of the timeline spent travelling; the rest is the settle. |
| `easing` | `str \| callable` | `"min_jerk"` | One of `min_jerk`, `in_out_cubic`, `out_cubic`, `linear`, or any `(t) -> t` callable. |

### `stream_path(start, end, **options)`

Generator yielding the same points as `drift_path`.

### `fit_duration(distance, *, target_width=24, base=180, scale=140) -> float`

Fitts's-law style estimate: `base + scale * log2(distance / target_width + 1)`. Returns `0.0` for zero distance.

### `create_rng(seed=None) -> Callable[[], float]`

Deterministic float generator (mulberry32). Omit the seed for `random.random`.

### `PathPoint`

`NamedTuple(x, y, t)` — `t` is normalized time in `[0, 1]`.

### `version`

The package version as a string.

## What the numbers look like

With the default `min_jerk` easing, velocity is zero at both ends and peaks mid-travel. Curve drift is perpendicular to the straight line from start to end, capped by `wobble`. Tremor is two layered sines per axis, multiplied by `sin(pi*t)^1.5` so it vanishes at the endpoints — the path always lands exactly on the target.

## Good to know

- Zero runtime dependencies. Pure arithmetic, no I/O.
- Distances under 40 px skip overshoot; zero distance returns a still timeline.
- `seed` guarantees identical output across runs and platforms.
- Same API and same numbers as the JavaScript package of the same name.

## License

MIT
