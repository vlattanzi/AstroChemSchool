"""
Tests for pyLabSpec.Fit.fid_autofit (automated line fitting).

Run with:  python -m pytest tests
"""
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pyLabSpec.Fit import fid_autofit as af  # noqa: E402
from pyLabSpec.Fit import fit_fid  # noqa: E402

T = np.arange(600000) * 1.0e-10
TSTART, TSTOP = 3.2e-6, 60.0e-6
NOISE = 2.0e-7
RANGE = dict(freq_min=995.0e6, freq_max=1105.0e6)


def synthetic(seed, num=16):
    rng = np.random.default_rng(seed)
    # lines at least 3 splittings apart (no ambiguous component chains)
    freqs = []
    while len(freqs) < num:
        f = rng.uniform(1000.0e6, 1100.0e6)
        if all(abs(f - g) > 600.0e3 for g in freqs):
            freqs.append(f)
    lines = []
    for f in freqs:
        a = 10 ** rng.uniform(np.log10(4.0e-8), np.log10(3.0e-7))
        r = rng.uniform(0.6, 1.0, 4)
        ph = rng.uniform(0.0, 1.0, 4)
        lines.append([f * rng.choice([-1, 1]), 185.0e3, 1.0e5, 0.0,
                      a * r[0], a * r[1], ph[0], ph[1], a * r[2], a * r[3], ph[2], ph[3]])
    lines = np.array(lines)
    i, q = fit_fid.simulate_lines_iq(T, lines)
    i = i + NOISE * rng.standard_normal(len(T))
    q = q + NOISE * rng.standard_normal(len(T))
    return i, q, lines


@pytest.fixture(scope='module')
def result():
    i, q, lines = synthetic(4)
    return af.autofit(T, i, q, TSTART, TSTOP, af.default_settings(**RANGE)), lines


def test_finds_the_lines(result):
    res, lines = result
    true = np.abs(lines[:, 0])
    found = np.array([abs(line.values[0]) for line in res.lines])
    distance = np.array([np.min(np.abs(found - f)) for f in true])
    assert np.sum(distance < 20.0e3) >= len(true) - 1
    false = sum(np.min(np.abs(true - f)) > 20.0e3 for f in found)
    assert false <= 1
    # frequencies agree within the uncertainties
    pulls = []
    for f in true:
        k = int(np.argmin(np.abs(found - f)))
        if abs(found[k] - f) < 20.0e3:
            pulls.append((found[k] - f) / res.lines[k].uncertainties[0])
    assert np.std(pulls) < 2.0
    # global parameters
    assert abs(res.global_parameters.splitting(1050.0e6) - 185.0e3) < 3.0e3
    assert abs(res.global_parameters.tau - 1.0e5) < 1.0e4


def test_lines_reproduce_the_signal(result):
    res, lines = result
    # the residual (data - lines) has the noise level
    inside = (T > TSTART + 1.0e-6) & (T < TSTOP)
    assert np.std(res.residual_i[inside]) < 1.05 * NOISE


def test_pure_noise_gives_no_lines():
    rng = np.random.default_rng(9)
    i = NOISE * rng.standard_normal(len(T))
    q = NOISE * rng.standard_normal(len(T))
    res = af.autofit(T, i, q, TSTART, TSTOP,
                     af.default_settings(freq_min=500.0e6, freq_max=2500.0e6, estimate_global=False))
    assert len(res.lines) == 0


def test_known_lines_are_kept():
    i, q, lines = synthetic(4)
    known = lines[:5]
    res = af.autofit(T, i, q, TSTART, TSTOP, af.default_settings(**RANGE), known_lines=known)
    found = np.array([abs(line.values[0]) for line in res.lines])
    for f in np.abs(known[:, 0]):
        assert np.all(np.abs(found - f) > 50.0e3)  # not found again


def test_cancel():
    i, q, _ = synthetic(4)
    calls = []

    def progress(fraction, message):
        calls.append(fraction)
        return len(calls) < 3

    res = af.autofit(T, i, q, TSTART, TSTOP, af.default_settings(**RANGE), progress=progress)
    assert res.cancelled


def test_sign_change_keeps_the_signal():
    line = [-1050.0e6, 185.0e3, 1.0e5, 2.0e8, 3.0e-7, 2.0e-7, 0.1, 0.7, 1.5e-7, 2.5e-7, 0.3, 0.9]
    flipped = af._with_sign(line, +1)
    assert flipped[0] == 1050.0e6
    t = T[(T > TSTART) & (T < TSTOP)][::50]
    a = fit_fid.simulate_lines_iq(t, [line])
    b = fit_fid.simulate_lines_iq(t, [flipped])
    assert np.allclose(a[0], b[0], atol=1.0e-12) and np.allclose(a[1], b[1], atol=1.0e-12)
    assert af._with_sign(line, -1) == line


def test_sideband_from_splitting():
    # s = kappa * (LO +- |IF|): the sideband of strong lines follows from the splitting
    rng = np.random.default_rng(21)
    lo, kappa = 36.0e9, 5.34e-6
    lines, upper = [], []
    for k in range(14):
        f = 1000.0e6 + 250.0e6 * k + rng.uniform(-50.0e6, 50.0e6)
        sb = rng.choice([-1, 1])
        a = rng.uniform(2.0e-7, 4.0e-7)
        ph = rng.uniform(0.0, 1.0, 4)
        lines.append([f, kappa * (lo + sb * f), 1.0e5, 0.0, a, a, ph[0], ph[1], a, a, ph[2], ph[3]])
        upper.append(sb > 0)
    lines = np.array(lines)
    i, q = fit_fid.simulate_lines_iq(T, lines)
    i = i + NOISE * rng.standard_normal(len(T))
    q = q + NOISE * rng.standard_normal(len(T))
    settings = af.default_settings(freq_min=900.0e6, freq_max=4500.0e6, sideband_from_splitting=True,
                                   lo_frequency=lo)
    res = af.autofit(T, i, q, TSTART, TSTOP, settings)
    assert res.kappa == pytest.approx(kappa, rel=0.01)
    found = np.array([abs(line.values[0]) for line in res.lines])
    decided = correct = 0
    for f, up in zip(lines[:, 0], upper):
        line = res.lines[int(np.argmin(np.abs(found - f)))]
        if line.sideband_splitting != 0:
            decided += 1
            correct += (line.sideband_splitting > 0) == up
    assert decided >= 8
    assert correct == decided


def test_stretched_global_beta():
    rng = np.random.default_rng(31)
    lines = []
    for k in range(12):
        f = 1000.0e6 + 300.0e6 * k + rng.uniform(-50.0e6, 50.0e6)
        a = rng.uniform(1.5e-7, 4.0e-7)
        ph = rng.uniform(0.0, 1.0, 4)
        lines.append([f, 185.0e3, 3.0e5, 0.0, a, a, ph[0], ph[1], a, a, ph[2], ph[3], 0.55])
    lines = np.array(lines)
    i, q = fit_fid.simulate_lines_iq(T, lines)
    i = i + NOISE * rng.standard_normal(len(T))
    q = q + NOISE * rng.standard_normal(len(T))
    res = af.autofit(T, i, q, TSTART, TSTOP,
                     af.default_settings(freq_min=900.0e6, freq_max=4500.0e6, envelope='stretched', beta=0.8))
    assert res.global_parameters.beta == pytest.approx(0.55, abs=0.05)
    found = np.array([abs(line.values[0]) for line in res.lines])
    assert sum(np.min(np.abs(found - f)) < 10.0e3 for f in lines[:, 0]) >= 11
    assert all(len(line.values) == 13 and line.values[12] == res.global_parameters.beta for line in res.lines)
