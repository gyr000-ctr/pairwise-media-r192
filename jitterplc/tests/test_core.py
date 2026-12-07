import math

import pytest

import jitterplc

def _raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


def _under(fn, limit):
    import time
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) <= limit


def _j():
    return jitterplc.JitterPlc(40.0, 120.0, 100.0)

CASES = [
    ('push_float', lambda: isinstance(_j().push(20.0), float)),
    ('level_after_push', lambda: (_j().push(20.0), _j().level())[1] == 20.0),
    ('no_loss', lambda: (_j().push(20.0), _j().push(20.0), _j().lost())[2] == 0),
    ('no_conceal', lambda: (_j().push(20.0), _j().push(20.0), _j().conceal())[2] == 0.0),
    ('loss_detected', lambda: (_j().push(20.0), _j().push(500.0), _j().lost())[2] == 1),
    ('conceal_len', lambda: (_j().push(20.0), _j().push(500.0), abs(_j().conceal() - round(_j().target())) < 1e-9)[2]),
    ('target_in_range', lambda: ([_j().push(20.0 + (i % 7) * 30.0) for i in range(20)], 40.0 <= _j().target() <= 120.0)[1]),
    ('target_grows_with_jitter', lambda: (lambda a, b: (a.push(20.0), a.push(21.0), a.target(), b.push(20.0), b.push(90.0), b.target())[5] >= (a.push(20.0), a.push(21.0), a.target())[2])(jitterplc.JitterPlc(40.0, 120.0, 200.0), jitterplc.JitterPlc(40.0, 120.0, 200.0))),
    ('cap_holds', lambda: ([_j().push(20.0) for _ in range(10)], _j().level())[1] <= 120.0),
    ('play_empty', lambda: _j().play(0.0) == 0),
    ('underrun_on_empty', lambda: (_j().play(0.0), _j().lost())[1] >= 0),
    ('bad_ms', lambda: (_j().level(), _raises(lambda: _j().push(0.0)))[1]),
    ('nan_ms', lambda: (_j().level(), _raises(lambda: _j().push(float('nan'))))[1]),
    ('bad_range', lambda: (_j().level(), _raises(lambda: jitterplc.JitterPlc(120.0, 40.0, 100.0)))[1]),
    ('perf_200k', lambda: _under(lambda: [(_j().push(20.0 if i % 10 else 300.0), _j().play(float(i))) for i in range(200000)], 0.25)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
