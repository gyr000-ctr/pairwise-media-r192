import math

import pytest

import spectrumbank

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


M64 = [1.0] * 64


def _s():
    return spectrumbank.SpectrumBank(64, 64)

CASES = [
    ('map_zero', lambda: abs(_s().map_freq(0.0)) < 1e-12),
    ('map_one', lambda: abs(_s().map_freq(1.0) - 1.0) < 1e-12),
    ('warp_len', lambda: len(_s().warp(M64)) == 64),
    ('identity_true', lambda: _s().identity() is True),
    ('energy_one', lambda: (_s().warp(M64), abs(_s().energy_ratio() - 1.0) < 1e-9)[1]),
    ('downsample_len', lambda: len(spectrumbank.SpectrumBank(64, 32).warp(M64)) == 32),
    ('energy_conserved', lambda: (_s().warp(M64), abs(sum(v * v for v in _s().warp(M64)) - 64.0) < 1e-6)[1]),
    ('bank_sum', lambda: abs(sum(v * v for v in spectrumbank.SpectrumBank(64, 16).warp(M64)) - 64.0) < 1e-6),
    ('warp_nonneg', lambda: all(v >= 0.0 for v in _s().warp(M64))),
    ('bad_bins', lambda: (_s().identity(), _raises(lambda: spectrumbank.SpectrumBank(1, 64)))[1]),
    ('wrong_len', lambda: (_s().warp(M64), _raises(lambda: _s().warp([1.0] * 32)))[1]),
    ('negative_mag', lambda: (_s().warp(M64), _raises(lambda: _s().warp([-1.0] * 64)))[1]),
    ('f_range', lambda: (_s().warp(M64), _raises(lambda: _s().map_freq(1.5)))[1]),
    ('nan_f', lambda: (_s().warp(M64), _raises(lambda: _s().map_freq(float('nan'))))[1]),
    ('perf_500k', lambda: _under(lambda: [_s().warp(M64) for _ in range(500000)], 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
