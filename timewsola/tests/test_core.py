import math

import pytest

import timewsola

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


BLK = [0.5] * 1024


def _t():
    return timewsola.TimeWsola(256, 64, 4)

CASES = [
    ('stretch_list', lambda: isinstance(_t().stretch(BLK, 1.0), list)),
    ('len_identity', lambda: (_t().stretch(BLK, 1.0), len(_t().stretch(BLK, 1.0)))[1] == 1024),
    ('len_stretch', lambda: (_t().stretch(BLK, 1.5), len(_t().stretch(BLK, 1.5)))[1] == 1536),
    ('len_compress', lambda: (_t().stretch(BLK, 0.5), len(_t().stretch(BLK, 0.5)))[1] == 512),
    ('offset_range', lambda: (_t().stretch(BLK, 1.0), abs(_t().offset(0)) <= 4)[1]),
    ('peak_range', lambda: (_t().stretch(BLK, 1.0), abs(_t().search_peak()) <= 1.0 + 1e-9)[1]),
    ('frames_positive', lambda: (_t().stretch(BLK, 1.0), _t().frames())[1] > 0),
    ('flat_peak_one', lambda: (_t().stretch([0.5] * 1024, 1.0), abs(_t().search_peak() - 1.0) < 1e-6)[1]),
    ('bounded', lambda: all(abs(v) <= 1.0 + 1e-9 for v in _t().stretch([1.0] * 1024, 1.2))),
    ('bad_frame', lambda: (_t().frames(), _raises(lambda: timewsola.TimeWsola(0, 64, 4)))[1]),
    ('bad_hop', lambda: (_t().frames(), _raises(lambda: timewsola.TimeWsola(256, 256, 4)))[1]),
    ('bad_ratio', lambda: (_t().frames(), _raises(lambda: _t().stretch(BLK, 0.0)))[1]),
    ('nan_ratio', lambda: (_t().frames(), _raises(lambda: _t().stretch(BLK, float('nan'))))[1]),
    ('short_block', lambda: (_t().frames(), _raises(lambda: _t().stretch([0.5] * 10, 1.0)))[1]),
    ('perf_200k', lambda: _under(lambda: _t().stretch([0.5] * 200000, 1.5), 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
