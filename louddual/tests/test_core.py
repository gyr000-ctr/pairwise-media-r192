import math

import pytest

import louddual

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


def _l():
    return louddual.LoudDual(-16.0, -50.0, 10.0)

CASES = [
    ('push_bool', lambda: isinstance(_l().push([0.5] * 100), bool)),
    ('loud_counts', lambda: (_l().push([0.5] * 100), _l().blocks())[1] == 1),
    ('silent_gated', lambda: (_l().push([0.0] * 100), _l().blocks())[1] == 0),
    ('abs_gate_blocks', lambda: (_l().push([1e-6] * 100), _l().blocks())[1] == 0),
    ('relative_gate_lower', lambda: (lambda x: (x.push([0.9] * 100), x.relative_gate()))(louddual.LoudDual(-16.0, -50.0, 10.0))[1] < 0.0),
    ('quiet_block_gated', lambda: (lambda x: (x.push([0.9] * 100), x.push([0.001] * 100), x.blocks())[2])(louddual.LoudDual(-16.0, -50.0, 10.0)) == 1),
    ('gain_bounded', lambda: (_l().push([0.5] * 100), _l().gain() <= 12.0)[1]),
    ('blocks_accumulate', lambda: (_l().push([0.5] * 100), _l().push([0.6] * 100), _l().blocks())[2] == 2),
    ('bad_target', lambda: (_l().blocks(), _raises(lambda: louddual.LoudDual(0.0, -50.0, 10.0)))[1]),
    ('bad_abs', lambda: (_l().blocks(), _raises(lambda: louddual.LoudDual(-16.0, -10.0, 10.0)))[1]),
    ('bad_rel', lambda: (_l().blocks(), _raises(lambda: louddual.LoudDual(-16.0, -50.0, 0.0)))[1]),
    ('empty_block', lambda: (_l().push([0.5]), _raises(lambda: _l().push([])))[1]),
    ('nan_sample', lambda: (_l().push([0.5]), _raises(lambda: _l().push([float('nan')])))[1]),
    ('deterministic', lambda: (_l().push([0.5] * 10) == _l().push([0.5] * 10))),
    ('perf_1m', lambda: _under(lambda: _l().push([0.5] * 1000000), 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
