import math

import pytest

from driftpath import PathPoint, create_rng, drift_path, fit_duration, stream_path, version

A = (0, 0)
B = (640, 360)


def test_endpoints_are_exact():
    pts = drift_path(A, B, seed=7)
    assert pts[0] == PathPoint(0.0, 0.0, 0.0)
    assert pts[-1] == PathPoint(640.0, 360.0, 1.0)


def test_is_deterministic_with_a_seed():
    a = drift_path(A, B, seed=42)
    b = drift_path(A, B, seed=42)
    c = drift_path(A, B, seed=43)
    assert a == b
    assert a != c


def test_timeline_is_monotonic():
    pts = drift_path(A, B, seed=1, steps=50)
    assert len(pts) == 50
    ts = [p.t for p in pts]
    assert ts == sorted(ts)
    assert ts[0] == 0.0 and ts[-1] == 1.0


def test_duration_driven_default_step_count():
    pts = drift_path(A, B, seed=3, duration=320)
    # round(320 / 16) + 1 = 21
    assert len(pts) == 21


def test_path_stays_near_the_corridor():
    pts = drift_path(A, B, seed=9)
    length = math.hypot(640, 360)
    nx, ny = -360 / length, 640 / length
    max_perp = max(abs(p.x * nx + p.y * ny) for p in pts)
    # wobble default is capped at 26px, tremor adds ~0.5px
    assert max_perp < 32


def test_tremor_can_be_disabled_and_changes_output():
    with_t = drift_path(A, B, seed=5, tremor=0.5)
    without = drift_path(A, B, seed=5, tremor=0)
    assert with_t != without


def test_overshoot_moves_past_target_then_settles():
    pts = drift_path(A, B, seed=11, overshoot=True, tremor=0)
    max_x = max(p.x for p in pts)
    assert max_x > 640
    assert max_x - 640 < 10
    assert pts[-1] == PathPoint(640.0, 360.0, 1.0)


def test_overshoot_can_be_disabled():
    pts = drift_path(A, B, seed=11, overshoot=False, tremor=0, wobble=0)
    assert all(p.x <= 640 + 1e-9 for p in pts)


def test_zero_distance_returns_still_timeline():
    pts = drift_path(A, A, steps=5, seed=2)
    assert len(pts) == 5
    assert all(p.x == 0 and p.y == 0 for p in pts)
    assert pts[4].t == 1.0


def test_custom_easing_callable_is_accepted():
    pts = drift_path(A, B, seed=4, easing=lambda t: t, overshoot=False, tremor=0, wobble=0)
    assert pts[-1] == PathPoint(640.0, 360.0, 1.0)


def test_easing_names_accepted():
    for name in ("min_jerk", "minJerk", "in_out_cubic", "out_cubic", "linear"):
        pts = drift_path(A, B, seed=4, easing=name)
        assert pts[-1] == PathPoint(640.0, 360.0, 1.0)


def test_unknown_easing_raises():
    with pytest.raises(TypeError):
        drift_path(A, B, easing="nope")


def test_invalid_points_raise():
    with pytest.raises(TypeError):
        drift_path(("a", 0), B)
    with pytest.raises(TypeError):
        drift_path(A, None)


def test_accepts_objects_with_xy():
    class P:
        def __init__(self, x, y):
            self.x, self.y = x, y

    pts = drift_path(P(10, 20), P(100, 200), seed=1)
    assert pts[0] == PathPoint(10.0, 20.0, 0.0)
    assert pts[-1] == PathPoint(100.0, 200.0, 1.0)


def test_stream_path_yields_same_points():
    opts = dict(seed=21)
    assert list(stream_path(A, B, **opts)) == drift_path(A, B, **opts)


def test_fit_duration_grows_with_distance():
    assert fit_duration(0) == 0.0
    near, far = fit_duration(30), fit_duration(1200)
    assert near > 0
    assert far > near
    assert far < 2000


def test_fit_duration_rejects_negative():
    with pytest.raises(ValueError):
        fit_duration(-1)


def test_create_rng_is_deterministic_and_bounded():
    a, b = create_rng(99), create_rng(99)
    for _ in range(100):
        v = a()
        assert v == b()
        assert 0 <= v < 1


def test_version_exported():
    assert version == "1.0.0"
