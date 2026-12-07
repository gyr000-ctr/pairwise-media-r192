import math

import pytest

import crosstalk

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


def _c():
    return crosstalk.Crosstalk(0.2)

CASES = [
    ('process_tuple', lambda: isinstance(_c().process([1.0, 2.0], [1.0, 2.0]), tuple)),
    ('identity_alpha', lambda: (lambda x: x.process([1.0, 3.0], [3.0, 1.0])[0] == [1.0, 3.0])(crosstalk.Crosstalk(0.0))),
    ('matrix_shape', lambda: (_c().matrix(), len(_c().matrix()))[1] == 2),
    ('det_positive', lambda: _c().determinant() > 0.0),
    ('det_value', lambda: abs(_c().determinant() - 0.96) < 1e-9),
    ('roundtrip', lambda: (_c().process([1.0, 2.0], [0.5, 0.25]), _c().invert(*_c().process([1.0, 2.0], [0.5, 0.25])), abs(_c().invert(*_c().process([1.0, 2.0], [0.5, 0.25]))[0][0] - 1.0) < 1e-9)[2]),
    ('residual_zero', lambda: (_c().process([1.0, 2.0], [0.5, 0.25]), _c().invert(*_c().process([1.0, 2.0], [0.5, 0.25])), _c().residual() < 1e-9)[2]),
    ('process_len', lambda: (_c().process([1.0, 2.0], [3.0, 4.0]), len(_c().process([1.0, 2.0], [3.0, 4.0])[0]))[1] == 2),
    ('bad_alpha', lambda: (_c().determinant(), _raises(lambda: crosstalk.Crosstalk(1.5)))[1]),
    ('nan_alpha', lambda: (_c().determinant(), _raises(lambda: crosstalk.Crosstalk(float('nan'))))[1]),
    ('len_mismatch', lambda: (_c().process([1.0], [1.0]), _raises(lambda: _c().process([1.0] * 2, [1.0])))[1]),
    ('empty', lambda: (_c().process([], []) == ([], []))),
    ('initial_residual', lambda: crosstalk.Crosstalk(0.3).residual() == 0.0),
    ('deterministic', lambda: (_c().process([1.0], [1.0]) == _c().process([1.0], [1.0]))),
    ('perf_1m', lambda: _under(lambda: _c().process([0.5] * 1000000, [0.3] * 1000000), 0.25)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
