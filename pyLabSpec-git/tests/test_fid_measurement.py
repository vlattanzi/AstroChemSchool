"""
Tests for pyLabSpec.Fit.fid_measurement (the non-graphical part of fid_gui).

Run with:  python -m pytest tests
"""
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pyLabSpec.Fit import line_table  # noqa: E402
from pyLabSpec.Fit.fid_measurement import Measurement, nearest_index, phase_template  # noqa: E402

FID_FILE = os.path.join(
    ROOT, 'test_data', 'Thiophenol_Ne_DC_1000V_HC_10_84_138_noLim_Filter_36000MHz_10GSa_digi_14dBm_'
                       '60mus_500_2500GHz_2025_04_10a_0deg_ch1_avg_7200.npy')
LINE_FILE = os.path.join(ROOT, 'test_data', 'fid_line_analysis_2026_11_20b.dat')


def test_nearest_index_matches_argmin():
    rng = np.random.default_rng(1)
    x = np.sort(rng.uniform(-10.0, 10.0, 500))
    x = np.concatenate([x, [0.0, 0.0]])
    x.sort()
    values = np.concatenate([rng.uniform(-12.0, 12.0, 300), x[::7], [0.0, -11.0, 11.0]])
    expected = [int(np.abs(x - v).argmin()) for v in values]
    assert list(nearest_index(x, values)) == expected


@pytest.fixture(scope='module')
def measurement():
    if not os.path.exists(FID_FILE):
        pytest.skip('test_data not available')
    m = Measurement()
    m.load_fid(phase_template(FID_FILE))
    m.tstart, m.tstop = 3.2, 60.0
    m.lo_frequency = 36000.0
    m.calculate_spectrum()
    return m


def test_spectrum_and_peaks(measurement):
    assert measurement.has_iq()
    assert len(measurement.spectrum.x) == len(measurement.spectrum.y) > 500000
    measurement.find_peaks()
    assert len(measurement.peakfinder_properties['frequency']) > 300


def test_narrowband_fit_of_a_peak(measurement):
    m = measurement
    m.fit_data.properties = {'frequency': np.array([-4830.7133e6]), 'peak_heights': np.array([1.0])}
    m.default_parameters = {'frequency': 0.0, 'splitting': 170.0e3, 'tau': 1.0e5, 'tau2': 0.0}
    for name in ('amplitude_i_peak1', 'amplitude_i_peak2', 'dt_i_peak1', 'dt_i_peak2',
                 'amplitude_q_peak1', 'amplitude_q_peak2', 'dt_q_peak1', 'dt_q_peak2'):
        m.default_parameters[name] = 0.0
    for name in list(m.default_parameters):
        m.default_parameters[name + '_locked'] = False
    m.default_parameters['tau2_locked'] = True
    m.fit_peaks()
    values = m.fit_data.properties['fit_parameter'][0]
    assert abs(values[0] - (-4830.7840e6)) < 3.0e3
    assert m.spectrum_sim is not None
    # transition frequency from the sideband rule
    assert abs(abs(m.transition_frequency(values[0]) - 36000.0) - 4830.784) < 1.0e-2


@pytest.mark.skipif(not os.path.exists(LINE_FILE), reason='test_data not available')
def test_simulate_line_table(measurement):
    rows, _ = line_table.load_lines(LINE_FILE)
    measurement.simulate_line_table(rows)
    assert set(measurement.spectrum_lines) == set(line_table.parameters_by_tag(rows))
    # the residual (measured minus lines) is smaller than the spectrum where the lines are
    assert measurement.residual.y.max() < measurement.spectrum.y.max()
    assert measurement.residual_iq is not None


def test_stretched_fit_of_a_peak(measurement):
    m = measurement
    m.fit_data.properties = {'frequency': np.array([-4830.7133e6]), 'peak_heights': np.array([1.0])}
    m.fit_envelope, m.fit_beta = 'stretched', 0.53
    m.default_parameters['tau'] = 4.0e5
    try:
        m.fit_peaks()
    finally:
        m.fit_envelope = 'quadratic'
    values = m.fit_data.properties['fit_parameter'][0]
    assert len(values) == 13 and values[12] == 0.53
    assert abs(values[0] - (-4830.7840e6)) < 3.0e3
    assert m.fit_data.properties['parameters'][0].getByName('beta')() == 0.53
