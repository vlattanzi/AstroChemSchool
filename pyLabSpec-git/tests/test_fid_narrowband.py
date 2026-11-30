"""
Tests for pyLabSpec.Fit.fid_narrowband and fit_fid.simulate_lines_iq.

Run with:  python -m pytest tests
"""
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pyLabSpec.Fit import fit_fid  # noqa: E402
from pyLabSpec.Fit import line_table  # noqa: E402
from pyLabSpec.Fit.fid_narrowband import NarrowbandFitter  # noqa: E402

NAMES = fit_fid.LINE_PARAMETER_NAMES
TEST_DATA = os.path.join(ROOT, 'test_data')
FID_FILE = os.path.join(
    TEST_DATA, 'Thiophenol_Ne_DC_1000V_HC_10_84_138_noLim_Filter_36000MHz_10GSa_digi_14dBm_'
               '60mus_500_2500GHz_2025_04_10a_%ddeg_ch1_avg_7200.npy')
LINE_FILE = os.path.join(TEST_DATA, 'fid_line_analysis_2026_11_20b.dat')
HAVE_TEST_DATA = all(os.path.exists(FID_FILE % p) for p in (0, 90, 180, 270))

T = np.arange(600000) * 1.0e-10  # 60 us at 10 GSa/s
TSTART, TSTOP = 3.2e-6, 60.0e-6

# a line, a blended line (360 kHz away, opposite IF sign convention for the
# second one is not needed) and a strong neighbour outside of the band
LINES = np.array([
    [-4830.7835e6, 165.6e3, 1.03e5, 0.0, 5.4e-7, 4.0e-7, 0.43, 0.29, 4.1e-7, 2.9e-7, 0.13, 0.05],
    [-4830.4200e6, 165.6e3, 1.03e5, 0.0, 2.0e-7, 1.5e-7, 0.10, 0.70, 1.8e-7, 1.1e-7, 0.55, 0.30],
    [-4835.0000e6, 165.6e3, 1.03e5, 0.0, 9.0e-7, 9.0e-7, 0.20, 0.20, 9.0e-7, 9.0e-7, 0.20, 0.20],
])


def deviation(name, fitted, true):
    d = fitted - true
    if name.startswith('dt'):
        d = (d + 0.5) % 1.0 - 0.5  # phases modulo one period
    return d


def test_simulate_lines_iq_matches_line():
    t = T[(T > TSTART) & (T < TSTOP)]
    i, q = fit_fid.simulate_lines_iq(t, LINES)
    i_ref = sum(fit_fid.line(list(p[[0, 1, 2, 3, 4, 5, 6, 7]]), t) for p in LINES)
    q_ref = sum(fit_fid.line(list(p[[0, 1, 2, 3, 8, 9, 10, 11]]), t) for p in LINES)
    scale = np.abs(i_ref).max()
    assert np.abs(i - i_ref).max() < 1.0e-9 * scale
    assert np.abs(q - q_ref).max() < 1.0e-9 * scale
    # non-uniform time axis falls back to the direct evaluation
    i2, _ = fit_fid.simulate_lines_iq(t[::7][np.r_[0:10, 12:20]], LINES[:1])
    assert np.allclose(i2, fit_fid.line(list(LINES[0][:8]), t[::7][np.r_[0:10, 12:20]]))


def test_noise_free_recovery():
    i, q = fit_fid.simulate_lines_iq(T, LINES)
    res = NarrowbandFitter(T, i, q, TSTART, TSTOP).fit(
        [-4830.78e6, -4830.43e6], 170e3, 1.0e5, bandwidth=2.0e6)
    assert res.success
    for k in range(2):
        for j, name in enumerate(NAMES):
            if name == 'tau2':
                continue
            d = deviation(name, res.lines[k].values[j], LINES[k][j])
            # the strong neighbour outside the band must not bias the result
            tol = {'frequency': 5.0, 'splitting': 20.0, 'tau': 50.0}.get(name)
            if tol is None:
                tol = 3.0e-4 if name.startswith('dt') else 2.0e-3 * abs(LINES[k][j])
            assert abs(d) < tol, (k, name, d)


def test_uncertainties_are_realistic():
    i0, q0 = fit_fid.simulate_lines_iq(T, LINES[:2])
    rng = np.random.default_rng(11)
    pulls = {'frequency': [], 'splitting': [], 'amplitude_i_peak1': [], 'dt_q_peak2': []}
    for _ in range(15):
        i = i0 + 2.0e-7 * rng.standard_normal(len(T))
        q = q0 + 2.0e-7 * rng.standard_normal(len(T))
        res = NarrowbandFitter(T, i, q, TSTART, TSTOP).fit(
            [-4830.78e6, -4830.43e6], 170e3, 1.0e5, bandwidth=2.0e6)
        for name in pulls:
            j = NAMES.index(name)
            d = deviation(name, res.lines[0].values[j], LINES[0][j])
            pulls[name].append(d / res.lines[0].uncertainties[j])
    for name, p in pulls.items():
        assert abs(np.mean(p)) < 1.0, name
        assert 0.5 < np.std(p) < 1.6, (name, np.std(p))


def test_fixed_parameters_and_positive_if():
    # positive IF and fixed splitting/tau: only frequency, amplitudes and phases vary
    line = LINES[0].copy()
    line[0] = 2019.5921e6
    i, q = fit_fid.simulate_lines_iq(T, [line])
    res = NarrowbandFitter(T, i, q, TSTART, TSTOP).fit(
        [2019.59e6], line[1], line[2], vary_splitting=False, vary_tau=False)
    values = res.lines[0].values
    assert values[1] == line[1] and values[2] == line[2]
    assert res.lines[0].uncertainties[1] == 0.0
    assert abs(values[0] - line[0]) < 1.0
    for j in (4, 5, 8, 9):
        assert abs(values[j] - line[j]) < 1.0e-4 * line[j]


def test_cluster_too_wide():
    i, q = fit_fid.simulate_lines_iq(T, LINES[:1])
    with pytest.raises(ValueError):
        NarrowbandFitter(T, i, q, TSTART, TSTOP).fit([-4830.0e6, -4831.0e6], 170e3, 1.0e5, bandwidth=1.0e6)


@pytest.fixture(scope='module')
def measured():
    fids = {p: np.load(FID_FILE % p) for p in (0, 90, 180, 270)}
    t = fids[0][0]
    return NarrowbandFitter(t, fids[0][1] - fids[180][1], fids[90][1] - fids[270][1], TSTART, TSTOP)


@pytest.mark.skipif(not HAVE_TEST_DATA, reason='test_data not available')
def test_measured_line_reproduces_fullband_frequency(measured):
    # full-band fit of this line (fit_fid.fit_functions): -4830.783525 MHz +- 38 kHz
    res = measured.fit([-4830.7133e6], 170e3, 1.0e5, bandwidth=1.0e6)
    line = res.lines[0]
    assert abs(line.values[0] - (-4830.783525e6)) < 2.0e3
    assert line.uncertainties[0] < 2.0e3
    assert 150e3 < line.values[1] < 180e3


@pytest.mark.skipif(not (HAVE_TEST_DATA and os.path.exists(LINE_FILE)), reason='test_data not available')
def test_measured_lines_agree_with_analysis_file(measured):
    # the strongest isolated jet lines (decay < 3e5 1/s) of the analysis file
    # (full-band fits) are reproduced
    rows, _ = line_table.load_lines(LINE_FILE)
    rows = [r for r in rows if r[line_table.IDX['lo_frequency']] == 36000.0 and r[3] < 3.0e5]
    ifs = np.array([abs(r[1]) for r in rows])
    isolated = [r for r in rows if np.sum(np.abs(ifs - abs(r[1])) < 1.5e6) == 1]
    amplitude = np.array([abs(r[5]) + abs(r[6]) + abs(r[9]) + abs(r[10]) for r in isolated])
    strongest = [isolated[k] for k in np.argsort(-amplitude)[:8]]
    for row in strongest:
        res = measured.fit([row[1]], 168e3, 1.0e5, vary_tau2=True, bandwidth=1.0e6)
        assert abs(res.lines[0].values[0] - row[1]) < 5.0e3, row[1]


@pytest.mark.skipif(not HAVE_TEST_DATA, reason='test_data not available')
def test_measured_broad_line(measured):
    # fast decaying line: the analysis file has 2092.5383 MHz. A full-band fit
    # is pulled to 2092.570 MHz by the other lines in the residual; the
    # narrow-band fit converges to the same value from both start values.
    for start in (2092.5383e6, 2092.5704e6):
        line = measured.fit([start], 168e3, 1.0e5, vary_tau2=True, bandwidth=1.0e6).lines[0]
        assert abs(line.values[0] - 2092.5383e6) < 5.0e3
        assert line.values[2] > 3.0e5


def test_line_baseband_and_add_lines():
    i, q = fit_fid.simulate_lines_iq(T, LINES[:2])
    fitter = NarrowbandFitter(T, i, q, TSTART, TSTOP)
    f0 = fitter.snap_frequency(4830.6e6)
    zi, zq = fitter.baseband(f0)
    mi, mq = fitter.line_baseband(LINES[:2], f0)
    assert np.abs(zi - mi).max() < 1.0e-3 * np.abs(zi).max()
    assert np.abs(zq - mq).max() < 1.0e-3 * np.abs(zq).max()
    # line 1 subtracted from the data and added back in the fit: same result
    i1, q1 = fit_fid.simulate_lines_iq(T, LINES[1:2])
    fitter.set_data(i - i1, q - q1)
    res = fitter.fit([-4830.78e6, -4830.43e6], 170e3, 1.0e5, add_lines=[LINES[1]])
    assert abs(res.lines[1].values[0] - LINES[1][0]) < 5.0
    assert abs(res.lines[0].values[4] - LINES[0][4]) < 2.0e-3 * LINES[0][4]


STRETCHED = [-2830.7835e6, 180.0e3, 2.5e5, 0.0, 5.4e-7, 4.0e-7, 0.43, 0.29, 4.1e-7, 2.9e-7, 0.13, 0.05, 0.61]


def test_stretched_simulation():
    t = T[(T > TSTART) & (T < TSTOP)][::997]
    i, q = fit_fid.simulate_lines_iq(t, [STRETCHED])
    env = np.exp(-(STRETCHED[2] * t) ** STRETCHED[12])
    i_ref = sum(STRETCHED[4 + k] * env * np.sin(2 * np.pi * ((STRETCHED[0] + (k - 0.5) * STRETCHED[1]) * t
                                                             + STRETCHED[6 + k])) for k in (0, 1))
    assert np.abs(i - i_ref).max() < 1.0e-9 * np.abs(i_ref).max()
    # mixed list of lines with and without beta
    params = fit_fid.line_parameters([LINES[0], STRETCHED])
    assert params.shape == (2, 13) and np.isnan(params[0, 12]) and params[1, 12] == 0.61


@pytest.mark.parametrize('vary_beta', [False, True])
def test_stretched_fit(vary_beta):
    rng = np.random.default_rng(3)
    i, q = fit_fid.simulate_lines_iq(T, [STRETCHED])
    i = i + 2.0e-7 * rng.standard_normal(len(T))
    q = q + 2.0e-7 * rng.standard_normal(len(T))
    res = NarrowbandFitter(T, i, q, TSTART, TSTOP).fit(
        [-2830.78e6], 170e3, 2.0e5, beta=0.61 if not vary_beta else 0.8, vary_beta=vary_beta, bandwidth=1.0e6)
    line = res.lines[0]
    assert len(line.values) == 13
    for k in (0, 1, 12):
        if k == 12 and not vary_beta:
            assert line.values[12] == 0.61 and line.uncertainties[12] == 0.0
            continue
        assert abs(line.values[k] - STRETCHED[k]) < 4.0 * line.uncertainties[k], k
