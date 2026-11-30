#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
A measurement of the chirped-pulse spectrometer (FIDs of the four phases,
I/Q signals, spectra, peak finder, fit table and fits). This is the
non-graphical part of fid_gui (GUIs/fid_gui.py) and can be used in scripts:

    m = Measurement()
    m.load_fid(phase_template(filename_0deg))   # loads the files of all four phases
    m.tstart, m.tstop = 3.2, 60.0      # time window [us]
    m.lo_frequency = 36000.0           # [MHz]
    m.calculate_spectrum()
    m.find_peaks()

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import os
import copy
import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from pyLabSpec.Spectrum import spectrum
from pyLabSpec.Fit.fit import Parameters
from pyLabSpec.Fit.fit import Parameter
from pyLabSpec.Fit import fit_fid
from pyLabSpec.Fit import fid_narrowband
from pyLabSpec.Fit import line_table

log = logging.getLogger(__name__)


def phase_template(filename):
    """
    File name template for the four phases: '..._0deg_...' -> '..._%%phasedeg_...'
    (see Measurement.load_fid).
    """
    return filename.replace('_0deg', '_%%phasedeg')


def nearest_index(x, values):
    """
    Index of the element of the sorted array x that is closest to each value
    (same result as np.abs(x - value).argmin(), including ties).
    """
    x = np.asarray(x)
    values = np.atleast_1d(np.asarray(values, dtype=float))
    if len(x) < 2:
        return np.zeros(len(values), dtype=int)
    right = np.clip(np.searchsorted(x, values), 1, len(x) - 1)
    left = right - 1
    use_left = np.abs(values - x[left]) <= np.abs(x[right] - values)
    return np.where(use_left, left, right)



class Measurement(object):
    """
    A class to contain all the information about a single measurement.
    """
    def __init__(self):

        self.fids = {}  # dictionary that contains the FIDs for the different phases
        self.fid_iq = None  # IQSpectrum of the FID 
        self.spectrum = None  # Frequency-Domain Spectrum of the FID
        self.fid_iq_sim = None  # spectrum.IQSpectrum(None, (None,None))  # Simulated IQSpectrum of the FID derived from the fit
        self.spectrum_sim = None  # Simulated Frequency-Domain Spectrum of the FID derived from the fit

        self.residual_iq = None

        self.fit_method = 'narrowband'  # or 'fullband' (see fit_peaks)
        self.fit_bandwidth = 1.0e6  # band width of the narrow-band fit [Hz]
        self.fit_envelope = 'quadratic'  # or 'stretched': exp(-(tau t)^fit_beta) (narrow-band fit)
        self.fit_beta = 0.6  # global beta of the stretched exponential (fixed in the fits)
        self.num_merged_peaks = 0  # peaks removed by the last fit (see merge_duplicate_peaks)

        self.peakfinder_properties = None  # will contain the information on peaks found by the peakfinder

        self.data = None
        self.time = None
        self.samplerate = 0.0
        self.raise_time = 0.0  # Raise time of the pulse in microseconds
        self.fall_time = 0.0  # Fall time of the pulse in microseconds

        self.tstart =2.5  # Time window for the FFT (Start time in microseconds)
        self.tstop = 60.0 # 9999999.9  # Time window for the FFT (Stop time in microseconds)
        self.lo_frequency = 0.0  # Frequency of the local oscillator

        self.limit = None  # If the spectrum has been taken with the scope, then
                           # the limit allows to cut the spectrum to the desired
                            # frequency range

        self.window_function = 'hann'  # Window function for the FFT
        self.zero_filling = True  # Zero filling for the FFT
        self.center = 0.0  # Center frequency for exponential window function
        self.tau = 10.0e-5  # Time constant for exponential window function

        self.num_averages = 1

        self.temperature = None
        self.power = None
        self.duration = None
        self.comment = None

        self.default_parameters = {'frequency':1.40562e9,
                                   'frequency_locked': False,
                                   'splitting':6.378e4,
                                   'splitting_locked': False,
                                   'tau':6.777e4,
                                   'tau_locked': False,
                                   'tau2':-3.184e8,
                                   'tau2_locked': False,
                                   'amplitude_i_peak1':-3.472e-5,
                                   'amplitude_i_peak1_locked': False,
                                   'amplitude_i_peak2':3.846e-5,
                                   'amplitude_i_peak2_locked': False,
                                   'dt_i_peak1':-3.603e-2,
                                   'dt_i_peak1_locked': False,
                                   'dt_i_peak2':3.674e-1,
                                   'dt_i_peak2_locked': False,
                                   'amplitude_q_peak1':-3.472e-5,
                                   'amplitude_q_peak1_locked': False,    
                                   'amplitude_q_peak2':3.846e-5,
                                   'amplitude_q_peak2_locked': False,
                                   'dt_q_peak1':-3.603e-2,
                                   'dt_q_peak1_locked': False,
                                   'dt_q_peak2':3.674e-1,
                                   'dt_q_peak2_locked': False,
                                   }

        self.fit_data = fit_fid.Analysis()
        self.filename = ""

    # keys of the per-peak lists in fit_data.properties
    FIT_LIST_KEYS = ('parameters', 'popts', 'fitresult', 'transitions',
                     'fit_parameter', 'fit_parameter_unc')

    def init_fit_properties(self, num_entries):
        """
        Makes sure that all per-peak lists of fit_data.properties exist and
        have (at least) num_entries entries.
        """
        props = self.fit_data.properties
        for key in self.FIT_LIST_KEYS:
            if key not in props or props[key] is None:
                props[key] = []
            props[key] = list(props[key]) + [None] * max(0, num_entries - len(props[key]))

    def has_iq(self):
        """Whether all four phases (and thus the I and Q signals) are available."""
        return all(phase in self.fids for phase in (0, 90, 180, 270))

    def load_fid(self, filename, num_avg=None, phases=(0, 90, 180, 270)):
        """
        Load a measurement from a file.
        """
        self.filename = filename
        self.fids = {}

        if '%%avg' in filename and num_avg is not None:
            filename = filename.replace('%%avg', str(num_avg))

        if '%%phase' in filename:
            for phase in phases:
                self.fids[phase] = spectrum.load_fid(
                    filename.replace('%%phase', str(phase)), ftype='npy')
        else:
            self.fids[0] = spectrum.load_fid(filename, ftype='npy')

        if num_avg is None:
            # try to guess the number of averages from filename
            try:
                self.num_averages = int(
                    filename.split('.')[-2].split('_')[-1])
            except ValueError:
                self.num_averages = 1
        else:
            self.num_averages = num_avg

        self.num_phases = len(self.fids)


    def calculate_spectrum(self):
        """
        Calculate the IQSpectrum and its FFT
        """
        if not self.has_iq():
            # e.g. averaged frequency-domain spectra have no FIDs
            return

        if hasattr(self, 'fid_iq') is False or self.fid_iq is None:
            self.fid_iq = spectrum.IQSpectrum(
                self.fids[0].x,
                (self.fids[0].y - self.fids[180].y,
                self.fids[90].y - self.fids[270].y,
                ))
            
        # create also an empty instance for the simulated IQSpectrum
        if hasattr(self, 'fid_iq_sim') is False or self.fid_iq_sim is None:
            self.fid_iq_sim = spectrum.IQSpectrum(
                self.fids[0].x,
                (np.zeros_like(self.fids[0].y),
                np.zeros_like(self.fids[0].y),
                ))

        self.fid_iq.calc_amplitude_spec(
            window_function=self.window_function,
            time_start=self.tstart * 1.0e-6,
            time_stop=self.tstop * 1.0e-6,
            zero_filling=self.zero_filling,
            center=self.center,
            tau=self.tau,
            raise_time=self.raise_time * 1.0e-6,
            fall_time=self.fall_time * 1.0e-6,)    

        self.spectrum = self.fid_iq.amplitude_spec
        self.residual = copy.deepcopy(self.spectrum)

        # self.spectrum = spectrum.Spectrum(
        #    self.fid_iq.u_spec_win_x, self.fid_iq.u_spec_win_y)

        return

    def calculate_spectrum_sim(self):
        """
        Calculate the Frequency - Domain Spectrum of the simulated FID 
        """

        if self.fid_iq_sim is None:
            print("No simulated FID available")
            return

        self.fid_iq_sim.calc_amplitude_spec(
            window_function=self.window_function,
            time_start=self.tstart * 1.0e-6,
            time_stop=self.tstop * 1.0e-6,
            zero_filling=self.zero_filling,
            center=self.center,
            tau=self.tau,
            raise_time=self.raise_time * 1.0e-6,
            fall_time=self.fall_time * 1.0e-6,)    

        self.spectrum_sim = self.fid_iq_sim.amplitude_spec

        return
    
    def calculate_spectrum_lines(self):
        """
        Calculate the Frequency - Domain Spectrum of the fitted and assigned lines 
        """

        if hasattr(self, 'fid_iq_lines') is False or self.fid_iq_lines is None:
            # print("No simulated FID available")
            return

        self.spectrum_lines = {}
        tags = list(self.fid_iq_lines.keys())

        # residual: measured I/Q signal minus all simulated lines (the phases
        # matter for blended lines, so it is calculated in the time domain)
        if len(tags) > 0:
            self.residual_iq = spectrum.IQSpectrum(
                self.fid_iq.t,
                (self.fid_iq.i - sum(self.fid_iq_lines[tag].i for tag in tags),
                 self.fid_iq.q - sum(self.fid_iq_lines[tag].q for tag in tags)))
        else:
            self.residual_iq = None

        def calc(iq):
            iq.calc_amplitude_spec(
                window_function=self.window_function,
                time_start=self.tstart * 1.0e-6,
                time_stop=self.tstop * 1.0e-6,
                zero_filling=self.zero_filling,
                center=self.center,
                tau=self.tau,
                raise_time=self.raise_time * 1.0e-6,
                fall_time=self.fall_time * 1.0e-6,)

        # the FFTs release the GIL, so the spectra are calculated in parallel
        jobs = [self.fid_iq_lines[tag] for tag in tags]
        if self.residual_iq is not None:
            jobs.append(self.residual_iq)
        if len(jobs) > 1:
            with ThreadPoolExecutor(max_workers=min(len(jobs), os.cpu_count() or 1)) as pool:
                list(pool.map(calc, jobs))
        else:
            for iq in jobs:
                calc(iq)

        for tag in tags:
            self.spectrum_lines[tag] = self.fid_iq_lines[tag].amplitude_spec

        if self.residual_iq is not None:
            self.residual = self.residual_iq.amplitude_spec
        else:
            self.residual = copy.deepcopy(self.spectrum)

        return

           
    def find_peaks(self, 
                   apply_calibration=True, 
                   ricker_width=10.0,
                   ricker_points=25,
                   peak_height=4.0e-7,
                   peak_width=6.0,
                   noise_scale=1):
        """
        """

        self.spectrum.find_peaks(apply_calibration=apply_calibration,
                                 printout=True,
                                 ricker_width=ricker_width,
                                 ricker_points=ricker_points,
                                 peak_height=peak_height,
                                 peak_width=peak_width,
                                 noise_scale=noise_scale)
        
        # copy properties from the spectrum-instance, because it will be overwritten if FFT is recalculated.
        self.peakfinder_properties = copy.deepcopy(self.spectrum.properties)
        del(self.spectrum.properties)


    # ---------------------------------------------------------------------
    # methods to fit peaks in the time domain spectrum
    # ---------------------------------------------------------------------
    def get_init_parameter(self):
        """
        Get the initial parameters for the fit
        """
        print(self.default_parameters)
        pFreq = Parameter(name='frequency',
                          value=self.default_parameters['frequency'],
                          locked=self.default_parameters['frequency_locked'])
        pSplitting = Parameter(name='splitting',
                               value=self.default_parameters['splitting'],
                               locked=self.default_parameters['splitting_locked'])
        pTau = Parameter(name='tau',
                         value=self.default_parameters['tau'],
                         locked=self.default_parameters['tau_locked'])
        pTau2 = Parameter(name='tau2',
                          value=self.default_parameters['tau2'],
                          locked=self.default_parameters['tau2_locked'])
        
        amplitude_i1 = Parameter(name='amplitude_i_peak1',
                                 value=self.default_parameters['amplitude_i_peak1'],
                                 locked=self.default_parameters['amplitude_i_peak1_locked'])
        amplitude_i2 =  Parameter(name='amplitude_i_peak2',
                                  value=self.default_parameters['amplitude_i_peak2'],
                                  locked=self.default_parameters['amplitude_i_peak2_locked'])
        dt_i1 = Parameter(name='dt_i_peak1',
                          value=self.default_parameters['dt_i_peak1'],
                          locked=self.default_parameters['dt_i_peak1_locked'])
        dt_i2 = Parameter(name='dt_i_peak2',
                          value=self.default_parameters['dt_i_peak2'],
                          locked=self.default_parameters['dt_i_peak2_locked'])
        
        amplitude_q1 = Parameter(name='amplitude_q_peak1',
                                 value=self.default_parameters['amplitude_q_peak1'],
                                 locked=self.default_parameters['amplitude_q_peak1_locked'])
        amplitude_q2 =  Parameter(name='amplitude_q_peak2',
                                  value=self.default_parameters['amplitude_q_peak2'],
                                  locked=self.default_parameters['amplitude_q_peak2_locked'])
        dt_q1 = Parameter(name='dt_q_peak1',
                          value=self.default_parameters['dt_q_peak1'],
                          locked=self.default_parameters['dt_q_peak1_locked'])
        dt_q2 = Parameter(name='dt_q_peak2',
                          value=self.default_parameters['dt_q_peak2'],
                          locked=self.default_parameters['dt_q_peak2_locked'])

        p =  Parameters([pFreq, pSplitting, pTau, pTau2,
                         amplitude_i1, amplitude_i2, dt_i1, dt_i2,
                         amplitude_q1, amplitude_q2, dt_q1, dt_q2])
        
        return p


    def fit_iq_line(self, t, wy_iq, window_iq, p, **kwds):
        """
        Fit a line int the time domain to the FID signal.

        Parameters
        ----------
        t : array
            Time axis of the FID signal

        wy_iq : list of array
            FID (i-signal, q-signal)

        frequency : float
            Frequency of the line to fit

        splitting : float
            Splitting of the line (Doppler splitting in the case of the Jet)

        tau : float
            Lifetime of the line

        tau2 : float
            quadratic term of the lifetime

        amplitude_i_peak1 : float
            Amplitude of the first peak

        amplitude_i_peak2 : float
            Amplitude of the second peak

        dt_i_peak1 : float
            Phase shift of the first line

        dt_i_peak2 : float
            Phase shift of the second line

        amplitude_q_peak1 : float
            Amplitude of the first peak

        amplitude_q_peak2 : float
            Amplitude of the second peak

        dt_q_peak1 : float
            Phase shift of the first line

        dt_q_peak2 : float
            Phase shift of the second line


        Returns
        -------
        popt : array
            Optimal values for the parameters so that the sum of the squared residuals of
            ``f(xdata, *popt) - ydata`` is minimized.
        
        """
        
        for key in kwds.keys():
            pp = p.getByName(key.replace('_locked', ''))
            if '_locked' in key:
                pp.locked = kwds[key]
            else:
                pp.set(kwds[key])


        func_i = lambda x: fit_fid.line(
            [p.getByName('frequency')(),
             p.getByName('splitting')(),
             p.getByName('tau')(),
             p.getByName('tau2')(),
             p.getByName('amplitude_i_peak1')(),
             p.getByName('amplitude_i_peak2')(),
             p.getByName('dt_i_peak1')(),
             p.getByName('dt_i_peak2')()],
             # param_line_i,
             x, window_iq[0])
        
        func_q = lambda x: fit_fid.line(
            [p.getByName('frequency')(),
             p.getByName('splitting')(),
             p.getByName('tau')(),
             p.getByName('tau2')(),
             p.getByName('amplitude_q_peak1')(),
             p.getByName('amplitude_q_peak2')(),
             p.getByName('dt_q_peak1')(),
             p.getByName('dt_q_peak2')()],
             # param_line_q,
             x, window_iq[1])
        
        #pfinal, err, res
        out = fit_fid.fit_functions((func_i, func_q), p.params, wy_iq, x=t, output='param')

        # print([param() for param in p.params])
        return out, p

    def fit_multi_iq_line(self, t, wy_iq, window_iq, p, **kwds):
        """
        Fit multiple lines in the time domain to the FID signal.

        Parameters
        ----------
        t : array
            Time axis of the FID signal

        wy_iq : list of array
            FID (i-signal, q-signal)

        frequency : float
            Frequency of the line to fit

        splitting : float
            Splitting of the line (Doppler splitting in the case of the Jet)

        tau : float
            Lifetime of the line

        tau2 : float
            quadratic term of the lifetime

        amplitude_i_peak1 : float
            Amplitude of the first peak

        amplitude_i_peak2 : float
            Amplitude of the second peak

        dt_i_peak1 : float
            Phase shift of the first line

        dt_i_peak2 : float
            Phase shift of the second line

        amplitude_q_peak1 : float
            Amplitude of the first peak

        amplitude_q_peak2 : float
            Amplitude of the second peak

        dt_q_peak1 : float
            Phase shift of the first line

        dt_q_peak2 : float
            Phase shift of the second line


        Returns
        -------
        popt : array
            Optimal values for the parameters so that the sum of the squared residuals of
            ``f(xdata, *popt) - ydata`` is minimized.
        
        """
        
        for key in kwds.keys():
            pp = p.getByName(key.replace('_locked', ''))
            if '_locked' in key:
                pp.locked = kwds[key]
            else:
                pp.set(kwds[key])
        
        # determine number of lines
        num_lines = int(p.params[-1].name.split("_")[-1]) + 1 
        print(num_lines, "to fit") 

       

        def func_i(x):
            y = np.zeros_like(x)
            
            for i in range(num_lines):
                y += fit_fid.line(
                    [p.getByName('frequency_%d' % i)(),
                     p.getByName('splitting_%d' % i)(),
                     p.getByName('tau_%d' % i)(),
                     p.getByName('tau2_%d' % i)(),
                     p.getByName('amplitude_i_peak1_%d' % i)(),
                     p.getByName('amplitude_i_peak2_%d' % i)(),
                     p.getByName('dt_i_peak1_%d' % i)(),
                     p.getByName('dt_i_peak2_%d' % i)()],
                     x, window_iq[0])
            return y
                
        def func_q(x):
            y = np.zeros_like(x)

            for i in range(num_lines):
                y += fit_fid.line(
                    [p.getByName('frequency_%d' % i)(),
                     p.getByName('splitting_%d' % i)(),
                     p.getByName('tau_%d' % i)(),
                     p.getByName('tau2_%d' % i)(),
                     p.getByName('amplitude_q_peak1_%d' % i)(),
                     p.getByName('amplitude_q_peak2_%d' % i)(),
                     p.getByName('dt_q_peak1_%d' % i)(),
                     p.getByName('dt_q_peak2_%d' % i)()],
                     x, window_iq[1])
            return y       
        
        #pfinal, err, res
        out = fit_fid.fit_functions((func_i, func_q), p.params, wy_iq, x=t, output='param')

        # print([param() for param in p.params])
        return out, p


    def simulate_fid_iq(self, t, window_iq, p):

        param_line_i = [p.getByName('frequency')(),
                        p.getByName('splitting')(),
                        p.getByName('tau')(),
                        p.getByName('tau2')(),
                        p.getByName('amplitude_i_peak1')(),
                        p.getByName('amplitude_i_peak2')(),
                        p.getByName('dt_i_peak1')(),
                        p.getByName('dt_i_peak2')(),]

        param_line_q = [p.getByName('frequency')(),
                        p.getByName('splitting')(),
                        p.getByName('tau')(),
                        p.getByName('tau2')(),
                        p.getByName('amplitude_q_peak1')(),
                        p.getByName('amplitude_q_peak2')(),
                        p.getByName('dt_q_peak1')(),
                        p.getByName('dt_q_peak2')(),]

        yi = fit_fid.line(param_line_i, t, window_iq)        
        yq = fit_fid.line(param_line_q, t, window_iq)
        
        return yi, yq
        
    def sideband(self, freq):
        """
        +1 if the line at |freq| [Hz] is stronger in the upper sideband part of
        the spectrum (positive x), otherwise -1 (same rule as for copying fit
        results to the line table).
        """
        x, y = self.spectrum.x, self.spectrum.y
        upper, lower = nearest_index(x, [abs(freq), -abs(freq)])
        return 1 if y[upper] > y[lower] else -1

    def transition_frequency(self, freq):
        """Transition frequency [MHz] of a line at the IF freq [Hz] (sideband from the spectrum)."""
        return self.lo_frequency + 1.0e-6 * self.sideband(freq) * abs(freq)

    def simulate_line_table(self, rows):
        """
        Simulates the FIDs of the lines of a line table (one I/Q signal per
        tag, for the full time axis; the time window is applied when the
        spectra are calculated) and calculates their spectra and the residual.
        """
        if not self.has_iq() or getattr(self, 'fid_iq', None) is None:
            return
        t = self.fid_iq.t
        self.fid_iq_lines = {}
        for tag, params in line_table.parameters_by_tag(rows).items():
            yi, yq = fit_fid.simulate_lines_iq(t, params)
            self.fid_iq_lines[tag] = spectrum.IQSpectrum(t, (yi, yq))
        self.calculate_spectrum_lines()

    def fit_peaks(self, **kwds):
        """
        Fits the peaks of the fit table one by one (see fit_method).
        """
        self.num_merged_peaks = 0
        if self.fit_method == 'fullband':
            return self.fit_peaks_fullband(**kwds)
        return self.fit_peaks_narrowband(cluster=False, **kwds)

    def fit_multi_peaks(self, **kwds):
        """
        Fits the peaks of the fit table simultaneously. In the narrow-band mode
        neighbouring peaks are grouped into clusters that share splitting and
        decay; each cluster is fitted separately.
        """
        self.num_merged_peaks = 0
        if self.fit_method == 'fullband':
            return self.fit_multi_peaks_fullband(**kwds)
        return self.fit_peaks_narrowband(cluster=True, **kwds)

    def _fit_selection(self, tag, max_num_lines):
        """Indices of the peaks of the fit table that are fitted (strongest first)."""
        props = self.fit_data.properties
        selection = []
        for idx in np.flip(np.asarray(props['peak_heights']).argsort())[:max_num_lines]:
            if tag is not None:
                trans = props['transitions'][idx]
                if trans is None or trans[0].tag != tag:
                    continue
            if props['fit_parameter'][idx] is not None:
                continue  # fitted already
            selection.append(int(idx))
        return selection

    def remove_fit_entries(self, indices):
        """Removes peaks from the fit table (all per-peak entries)."""
        props = self.fit_data.properties
        if len(indices) == 0 or 'frequency' not in props:
            return
        num = len(props['frequency'])
        keep = [k for k in range(num) if k not in set(indices)]
        for key in list(props.keys()):
            value = props[key]
            if isinstance(value, np.ndarray) and len(value) == num:
                props[key] = value[keep]
            elif isinstance(value, list) and len(value) == num:
                props[key] = [value[k] for k in keep]

    def merge_duplicate_peaks(self, indices, min_separation):
        """
        Peaks of the fit table whose |IF| differ by less than min_separation
        from a stronger peak belong to the same line: the other Doppler
        component or the image in the other sideband (+f and -f are the same
        signal in the I/Q model). They are removed from the fit table.

        :returns: number of removed peaks
        """
        props = self.fit_data.properties
        freqs = np.abs(np.asarray(props['frequency'], dtype=float))
        # already fitted lines count as well
        kept = [k for k in range(len(freqs)) if props['fit_parameter'][k] is not None]
        duplicates = []
        for idx in sorted(indices, key=lambda k: -props['peak_heights'][k]):
            if any(abs(freqs[idx] - freqs[k]) < min_separation for k in kept):
                duplicates.append(idx)
            else:
                kept.append(idx)
        self.remove_fit_entries(duplicates)
        return len(duplicates)

    @staticmethod
    def _clusters(indices, frequencies, splitting, bandwidth):
        """Groups the peaks whose lines fit together into one band."""
        order = sorted(indices, key=lambda idx: abs(frequencies[idx]))
        clusters = []
        for idx in order:
            if (clusters and abs(frequencies[idx]) - abs(frequencies[clusters[-1][0]])
                    + abs(splitting) <= 0.5 * bandwidth):
                clusters[-1].append(idx)
            else:
                clusters.append([idx])
        return clusters

    def fit_peaks_narrowband(self, cluster=False, **kwds):
        """
        Narrow-band fit (Fit.fid_narrowband) of the peaks in the fit table.

        :param cluster: fit neighbouring peaks together (common splitting
                        and decay)
        :param kwds: fitResidual (subtract the lines of the line table first),
                     tag, max_num_lines
        """
        if not self.has_iq() or len(self.fit_data.properties.get('frequency', [])) == 0:
            log.info("nothing to fit (no I/Q data or no peaks in the fit table)")
            return

        props = self.fit_data.properties
        num_peaks = len(props['frequency'])
        self.init_fit_properties(num_peaks)
        max_num_lines = kwds.get('max_num_lines', num_peaks)
        selection = self._fit_selection(kwds.get('tag'), max_num_lines)
        p0 = self.get_init_parameter()
        self.num_merged_peaks = self.merge_duplicate_peaks(
            selection, abs(p0.getByName("splitting")()))
        if self.num_merged_peaks > 0:
            log.info("%d peaks merged with stronger peaks of the same line", self.num_merged_peaks)
            selection = self._fit_selection(kwds.get('tag'), max_num_lines)

        i_data, q_data = self.fid_iq.i, self.fid_iq.q
        fit_residual = kwds.get('fitResidual', False) and getattr(self, 'fid_iq_lines', None)
        if fit_residual:
            i_data = i_data - sum(lines.i for lines in self.fid_iq_lines.values())
            q_data = q_data - sum(lines.q for lines in self.fid_iq_lines.values())

        if len(selection) > 0:
            fitter = fid_narrowband.NarrowbandFitter(
                self.fid_iq.t, i_data, q_data, self.tstart * 1.0e-6, self.tstop * 1.0e-6)
            locked = {name: p0.getByName(name).locked for name in ('frequency', 'splitting', 'tau', 'tau2')}
            start = {name: p0.getByName(name)() for name in ('splitting', 'tau', 'tau2')}
            if cluster:
                groups = self._clusters(selection, props['frequency'], start['splitting'], self.fit_bandwidth)
            else:
                groups = [[idx] for idx in selection]

            while len(groups) > 0:
                group = groups.pop(0)
                try:
                    result = fitter.fit([props['frequency'][idx] for idx in group],
                                        start['splitting'], start['tau'], start['tau2'],
                                        vary_frequency=not locked['frequency'],
                                        vary_splitting=not locked['splitting'],
                                        vary_tau=not locked['tau'],
                                        vary_tau2=not locked['tau2'],
                                        bandwidth=self.fit_bandwidth,
                                        beta=self.fit_beta if self.fit_envelope == 'stretched' else None)
                except ValueError as e:
                    if len(group) > 1:
                        # the cluster does not fit into the band: fit the peaks one by one
                        groups = [[idx] for idx in group] + groups
                    else:
                        log.warning("peak %d not fitted: %s", group[0], e)
                    continue
                for idx, line in zip(group, result.lines):
                    p = self.get_init_parameter()
                    for name, value, unc in zip(fit_fid.LINE_PARAMETER_NAMES, line.values, line.uncertainties):
                        param = p.getByName(name)
                        param.set(value)
                        param.unc = unc
                        param.error = unc
                    if len(line.values) > fit_fid.BETA_INDEX:
                        # stretched exponential: beta as additional (fixed) parameter
                        p.params.append(Parameter(name='beta', value=line.values[fit_fid.BETA_INDEX],
                                                  locked=True))
                    props['parameters'][idx] = p
                    props['popts'][idx] = list(line.values)
                    props['fitresult'][idx] = result
                    props['fit_parameter'][idx] = list(line.values)
                    props['fit_parameter_unc'][idx] = list(line.uncertainties)
                log.info("narrow-band fit of %d line(s) at %.4f MHz: %s (%d evaluations)",
                         len(group), result.f0 * 1.0e-6, result.message, result.nfev)

        # simulated signal of all fitted lines of the fit table
        fitted = [fp for fp in props['fit_parameter'] if fp is not None]
        yi, yq = fit_fid.simulate_lines_iq(self.fid_iq.t, fitted)
        self.fid_iq_sim.t = self.fid_iq.t
        self.fid_iq_sim.i = yi
        self.fid_iq_sim.q = yq
        self.calculate_spectrum_sim()

    def fit_peaks_fullband(self, **kwds):
        """
        Fit the peaks found in the spectrum

        Parameters
        ----------
        kwds : dict
            Additional keyword arguments to pass to the peak
        """
        print("Fitting peaks")

        if 'limits' in kwds:
            freq_start, freq_stop = kwds['limits']
        else:
            freq_start, freq_stop = self.spectrum.x[0], self.spectrum.x[-1]

        if 'fid' in kwds:
            if kwds['fid'] == 'avg':
                return
            
        if 'visualize' in kwds:
            visualize = kwds['visualize']
        else:
            visualize = False

        if 'printout' in kwds:
            printout = kwds['printout']
        else:
            printout = True  # False

        if 'save' in kwds:
            save = kwds['save']
        else:
            save = False

        if 'load' in kwds:
            load = kwds['load']
        else:
            load = False

        # fit only lines that belong to this tag
        if 'tag' in kwds:
            tag = kwds['tag']
        else:
            tag = None

        if 'fitResidual' in kwds:
            fitResidual = kwds['fitResidual']
            if fitResidual is True and hasattr(self, 'fid_iq_lines') is False:
                fitResidual = False  # if no lines are fitted yet
        else:   
            fitResidual = False

        # copy peaks from peakfinder to fit-analysis. A more sophisticated way to do this
        # has to be worked out.
        # self.fit_data.properties = copy.deepcopy(self.spectrum.properties)
        
 
        if not self.has_iq() or len(self.fit_data.properties.get('frequency', [])) == 0:
            log.info("nothing to fit (no I/Q data or no peaks in the fit table)")
            return

        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(self.fit_data.properties['frequency'])

        self.init_fit_properties(len(self.fit_data.properties['frequency']))


        # create an FID instance that will contain the fitted/simulated signal
        self.fid_iq_sim.t = copy.deepcopy(self.fid_iq.t)
        self.fid_iq_sim.q = np.zeros_like(self.fid_iq.q)
        self.fid_iq_sim.i = np.zeros_like(self.fid_iq.i)

        if fitResidual is True:
            residual_q = copy.deepcopy(self.fid_iq.q)
            residual_i = copy.deepcopy(self.fid_iq.i)

            for ttag in self.fid_iq_lines:
                # if tag is not None:
                residual_q -= self.fid_iq_lines[ttag].q 
                residual_i -= self.fid_iq_lines[ttag].i
            print("Fitting residual")
            # tag = None


        # fit strongest peaks and plot the fitted signal
        for idx in np.flip(self.fit_data.properties['peak_heights'].argsort())[:max_num_lines]:
            # skip peak if only transitions of a certain molecule identified by tag should be fitted
            print("Fit-ID:", idx)
            if tag is not None:
                if self.fit_data.properties['transitions'][idx] is None:
                    continue
                elif self.fit_data.properties['transitions'][idx][0].tag != tag:
                    continue
            # skip peak if it has been fitted already
            if self.fit_data.properties['fit_parameter'][idx] is not None:

                # simulate the fitted line
                yi, yq = self.simulate_fid_iq(
                    self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    # self.fid_iq.window,
                    np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    self.fit_data.properties['parameters'][idx])
                self.fid_iq_sim.i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yi
                self.fid_iq_sim.q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yq

                continue

            else:
                if printout is True:
                    print('Fit peak %d' % idx)

            if printout is True:
                print(idx, #fid.spectrum.x[fid.peaks[idx]],
                      self.fit_data.properties['frequency'][idx],
                      self.fit_data.properties['peak_heights'][idx])

            p = self.get_init_parameter()
            p.getByName('frequency').set(self.fit_data.properties['frequency'][idx])
            print("Initial Parameter")
            print(p.pprint())
            print("\n")

            if fitResidual is False:
                result, pnew = self.fit_iq_line(
                    self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    (self.fid_iq.i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    self.fid_iq.q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    # self.fid_iq.window,
                    np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    p)
            else:
                result, pnew = self.fit_iq_line(
                    self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    (residual_i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                     residual_q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    # self.fid_iq.window,
                    np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    p)

            self.fit_data.properties['parameters'][idx] = p
            self.fit_data.properties['popts'][idx] = result[2]['x'] 
            self.fit_data.properties['fitresult'][idx] = result[2]
            self.fit_data.properties['fit_parameter'][idx] = [param() for param in p.params]
            try:
                self.fit_data.properties['fit_parameter_unc'][idx] = [param.unc for param in p.params]
            except:
                self.fit_data.properties['fit_parameter_unc'][idx] = [0.0 for param in p.params]
 
            if printout is True:
                print("Fitted Parameters")
                print(p.pprint())
                print("\n")

            yi, yq = self.simulate_fid_iq(
                self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                # self.fid_iq.window,
                np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                p)
            self.fid_iq_sim.i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yi
            self.fid_iq_sim.q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yq

        self.calculate_spectrum_sim()

    def fit_multi_peaks_fullband(self, **kwds):
        """
        Fit the peaks found in the spectrum

        Parameters
        ----------
        kwds : dict
            Additional keyword arguments to pass to the peak
        """
        if 'limits' in kwds:
            freq_start, freq_stop = kwds['limits']
        else:
            freq_start, freq_stop = self.spectrum.x[0], self.spectrum.x[-1]

        if 'fid' in kwds:
            if kwds['fid'] == 'avg':
                return
            
        if 'visualize' in kwds:
            visualize = kwds['visualize']
        else:
            visualize = False

        if 'printout' in kwds:
            printout = kwds['printout']
        else:
            printout = True  # False

        if 'save' in kwds:
            save = kwds['save']
        else:
            save = False

        if 'load' in kwds:
            load = kwds['load']
        else:
            load = False

        # fit only lines that belong to this tag
        if 'tag' in kwds:
            tag = kwds['tag']
        else:
            tag = None

        if 'fitResidual' in kwds:
           fitResidual = kwds['fitResidual']
           if fitResidual is True and hasattr(self, 'fid_iq_lines') is False:
                fitResidual = False  # if no lines are fitted yet
        else:
            fitResidual = False

        # copy peaks from peakfinder to fit-analysis. A more sophisticated way to do this
        # has to be worked out.
        # self.fit_data.properties = copy.deepcopy(self.spectrum.properties)
        
 
        if not self.has_iq() or len(self.fit_data.properties.get('frequency', [])) == 0:
            log.info("nothing to fit (no I/Q data or no peaks in the fit table)")
            return

        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(self.fit_data.properties['frequency'])

        self.init_fit_properties(len(self.fit_data.properties['frequency']))


        # create an FID instance that will contain the fitted/simulated signal
        self.fid_iq_sim.t = copy.deepcopy(self.fid_iq.t)
        self.fid_iq_sim.q = np.zeros_like(self.fid_iq.q)
        self.fid_iq_sim.i = np.zeros_like(self.fid_iq.i)

        if fitResidual is True:
            residual_q = copy.deepcopy(self.fid_iq.q)
            residual_i = copy.deepcopy(self.fid_iq.i)

            for ttag in self.fid_iq_lines:
                # if tag is not None:
                residual_q -= self.fid_iq_lines[ttag].q 
                residual_i -= self.fid_iq_lines[ttag].i

        # fit strongest peaks and plot the fitted signal
        global_p = []
        i = 0
        idx_list = []  # will contain the list of indices that have been fitted for later reference

        for idx in np.flip(self.fit_data.properties['peak_heights'].argsort())[:max_num_lines]:
            # skip peak if only transitions of a certain molecule identified by tag should be fitted
            if tag is not None:
                if self.fit_data.properties['transitions'][idx] is None:
                    continue
                elif self.fit_data.properties['transitions'][idx][0].tag != tag:
                    continue

            # skip peak if it has been fitted already
            if self.fit_data.properties['fit_parameter'][idx] is not None:
                continue

            else:
                if printout is True:
                    print('Fit peak %d' % idx)

            if printout is True:
                print(idx, #fid.spectrum.x[fid.peaks[idx]],
                      self.fit_data.properties['frequency'][idx],
                      self.fit_data.properties['peak_heights'][idx])

            p = self.get_init_parameter()
            p.getByName('frequency').set(self.fit_data.properties['frequency'][idx])
            # append index to the parameter name
            for param in p.params:
                param.name = param.name + '_%d' % i
            i += 1
            idx_list.append(idx)
            global_p += [param for param in p.params]

        if i == 0:
            log.info("all selected peaks have been fitted already")
            self.calculate_spectrum_sim()
            return

        # make one big parameter set
        gp =  Parameters(global_p)
        print("Initial Parameter")
        print(gp.pprint())
        print("\n")

        if fitResidual is False:
            result, pnew = self.fit_multi_iq_line(
                    self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    (self.fid_iq.i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    self.fid_iq.q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    # self.fid_iq.window,
                    np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    gp)
        else:
            result, pnew = self.fit_multi_iq_line(
                    self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                    (residual_i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                     residual_q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    # self.fid_iq.window,
                    np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                    gp)

        print("Final Parameter")
        print(gp.pprint())
        print("\n")

        # split the global parameters into the individual parameters
        len_p = len(p.params)

        for ii in range(i):
            idx = idx_list[ii]
            p = Parameters([param for param in gp.params[ii*len_p:(ii+1)*len_p]])
            # change name back to original
            for param in p.params:
                param.name =  param.name[::-1].split("_",1)[1][::-1]

            self.fit_data.properties['parameters'][idx] = p
            self.fit_data.properties['popts'][idx] = result[2]['x'] 
            self.fit_data.properties['fitresult'][idx] = result[2]
            self.fit_data.properties['fit_parameter'][idx] = [param() for param in p.params]
            try:
                self.fit_data.properties['fit_parameter_unc'][idx] = [param.unc for param in p.params]
            except:
                self.fit_data.properties['fit_parameter_unc'][idx] = [0.0 for param in p.params]
 
            if printout is True:
                print("Fitted Parameters")
                print(p.pprint())
                print("\n")

            yi, yq = self.simulate_fid_iq(
                self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)],
                # self.fid_iq.window,
                np.ones_like(self.fid_iq.t[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)]),
                p)
            self.fid_iq_sim.i[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yi
            self.fid_iq_sim.q[(self.fid_iq.t > self.tstart * 1.0e-6) & (self.fid_iq.t < self.tstop * 1.0e-6)] += yq

        self.calculate_spectrum_sim()
