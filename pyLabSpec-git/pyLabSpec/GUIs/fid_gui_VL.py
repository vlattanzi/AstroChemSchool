#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# TODO
#
#	(HIGH priority)
# - fix calculation for scan duration
# - stopping a monitor scan should also update the DG trigger state (like a normal scan)
#
#	(MED priority)
# - add 'ghost' window to show when next pulse cycle picks up
#
#	(LOW priority)
# - fix remaining MFCRead() issues
# - consider removing all "temperature"-related things
# - consider removing frequency sweep things
# - make separate doc for GUI (see CASAC)
#
"""
This module provides a class for the GUI that views FIDs recorded with the
chirped pulse instrument.

Note that this module is typically called directly as a standalone program.
When this is done, there are a number of optional commandline arguments
that can be used to enhanced functionality. If this is of interest to you,
try calling the file directly with the `-h` or `--help` argument.

Also, see the hover text that appears above each tab, for both generalized
operation, as well as keyboard shortcuts.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""

# standard library
import os
import sys
import argparse
import time
from wsgiref import headers
from debugpy import connect
import numpy as np
import copy

from packaging.version import parse
import logging
import logging.handlers

from regex import W
# from sphinx import ret
from zmq import has
logformat = '%(asctime)s - %(name)s:%(levelname)s - %(message)s'
logging.basicConfig(level=logging.INFO, format=logformat)
log = logging.getLogger("jetgui-%s" % os.getpid())
logpath = os.path.expanduser("~/.log/pyLabSpec/jet_gui.log")
try:
    os.makedirs(os.path.dirname(logpath))
except Exception:
    pass
try:
    loghandler = logging.handlers.RotatingFileHandler(logpath, maxBytes=5e5, backupCount=10)
    loghandler.setFormatter(logging.Formatter(logformat))
    log.addHandler(loghandler)
except Exception:
    e = sys.exc_info()
    log.info("warning: couldn't set up a log handler at '%s' (e: %s)" % (logpath, e))
log.info("starting a new session (PID: %s)" % os.getpid())

try:
    import pyqtgraph as pg
    from pyqtgraph import siScale
except ImportError as e:
    msg = "Could not import pyqtgraph!"
    if 'anaconda' in str(sys.version).lower():
        msg += "\n\tTry doing something like 'conda install pyqtgraph'\n"
    elif sys.platform == 'darwin':
        msg += "\n\tTry doing something like 'sudo port install py-pyqtgraph'\n"
    else:
        msg += "\n\tTry doing something like 'sudo pip install pyqtgraph'\n"
    raise ImportError(msg)

from pyqtgraph.Qt import QtGui, QtCore, QtWidgets
try:
    from pyqtgraph.Qt import uic
    loadUiType = uic.loadUiType
except ImportError:
    from PySide6.QtUiTools import loadUiType
if parse(pg.Qt.QtVersion) >= parse("6"):
    QtCore.pyqtSlot = QtCore.Slot
    QtCore.pyqtSignal = QtCore.Signal
    QtWidgets.QShortcut = QtGui.QShortcut
elif parse(pg.Qt.QtVersion) >= parse("5.6"):
    try:
        from PyQt5 import QtWebEngineWidgets    # must be imported now, if ever
    except:
        pass
    try:
        from OpenGL import GL               # to fix an issue with NVIDIA drivers
    except:
        pass
# local
if not os.path.dirname(os.path.realpath(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.realpath(__file__)))
import Dialogs
from Dialogs import *
import Widgets
from Widgets import *
import DateAxisItem
if not os.path.dirname(os.path.dirname(os.path.realpath(__file__))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
# import Instruments
from miscfunctions import *

# local
if not os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))) in sys.path:
    sys.path.append(os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
if not os.path.dirname(os.path.dirname(os.path.realpath(__file__))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
if not os.path.dirname(os.path.realpath(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.realpath(__file__)))

from pyLabSpec.Spectrum import spectrum
from pyLabSpec.Catalog import catalog
from pyLabSpec.Fit.fit import Parameters
from pyLabSpec.Fit.fit import Parameter

from pyLabSpec.Scripts import analyze_spectra_chirp as asc
from pyLabSpec.Fit import fit_fid

# determine the correct containing the *.ui files
ui_filename = "FidViewerMainWindow.ui"
ui_path = ""
for p in (os.path.dirname(os.path.realpath(__file__)),
          os.path.dirname(__file__),
          os.path.dirname(os.path.realpath(sys.argv[0]))):
    log.info("checking %s for the ui_path" % p)
    if os.path.isfile(os.path.join(p, ui_filename)):
        ui_path = p  # should be most reliable, even through symlinks
        log.info("that was it..")
        break
    elif os.path.isfile(os.path.join(p, "resources", ui_filename)):
        ui_path = os.path.join(p, "resources")  # should be most reliable, even through symlinks
        log.info("used the resources subdirectory..")
        break
if ui_path == "":
    raise IOError("could not identify the *.ui files")

Ui_MainWindow, QMainWindow = loadUiType(os.path.join(ui_path, ui_filename))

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

        # just for testing
        wdir = '/home/cendres/Measurements/Jet/Thiophenol/2024_09_10/'
        fname = 'Thiophenol_40sccmNe_Bubbler_DC_1000V_CH1_13GHz_10GSa_digi_cp_cm_2musec_pulse_700ns_14dBm_60mus_m5000_5000GHz_2024_09_10_%%phasedeg_ch1_avg_%%avg.npy'
        # self.load_fid(wdir + fname, num_avg=13600, phases=(0, 90, 180, 270))
       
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

        self.num_phases = len(phases)


    def calculate_spectrum(self):
        """
        Calculate the IQSpectrum and its FFT
        """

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

        if hasattr(self, 'spectrum_lines') is False or self.spectrum_lines is None:
            self.spectrum_lines = {}
        
        self.residual.x = self.spectrum.x.copy()
        self.residual.y = self.spectrum.y.copy()

        for tag in self.fid_iq_lines:
            self.fid_iq_lines[tag].calc_amplitude_spec(
                window_function=self.window_function,
                time_start=self.tstart * 1.0e-6,
                time_stop=self.tstop * 1.0e-6,
                zero_filling=self.zero_filling,
                center=self.center,
                tau=self.tau,
                raise_time=self.raise_time * 1.0e-6,
                fall_time=self.fall_time * 1.0e-6,)

            self.spectrum_lines[tag] = self.fid_iq_lines[tag].amplitude_spec
            self.residual.y -= self.spectrum_lines[tag].y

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
        
    def simulate_all(self, t, wy_iq, window_iq, properties):

        self.residual_i = copy.deepcopy(wy_iq[0])
        self.residual_q = copy.deepcopy(wy_iq[1])

        try:
            self.plt_i.clear()
            self.plt_q.clear()
        except:
            self.plt_i = pg.plot(title='Time Domain I-Channel')
            self.plt_q = pg.plot(title='Time Domain Q-Channel')

        for idx in properties['peaks']:
            if properties['fit_parameter'][idx] is not None:
                p = properties.get_fit_parameter(idx)
                yi, yq = self.simulate_fid_iq(t, window_iq, p)

                self.residual_i -= yi
                self.residual_q -= yq

        self.plt_i.plot(t, wy_iq[0], pen=(2,10))
        self.plt_i.plot(t, yi, pen=(0,10))
        self.plt_i.plot(t, self.residual_i.y, pen=(3,10))

        self.plt_q.plot(t, wy_iq[1], pen=(2,10))
        self.plt_q.plot(t, yq, pen=(0,10))
        self.plt_q.plot(t, self.residual_q.y, pen=(3,10))

        # self.plt_i.plotItem.dataItems[0].setData(fid_iq[0].tw.x, fid_iq[0].tw.y)
        #self.plt_i.plotItem.dataItems[1].setData(t, yi)
        #self.plt_i.plotItem.dataItems[2].setData(t, self.residual_i)

        # self.plt_q.plotItem.dataItems[0].setData(fid_iq[1].tw.x, fid_iq[1].tw.y)
        #self.plt_q.plotItem.dataItems[1].setData(t, yq)
        #self.plt_q.plotItem.dataItems[2].setData(t, self.residual_q)

        pg.QtGui.QGuiApplication.processEvents()


    def fit_peaks(self, **kwds):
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
        
 
        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(self.fit_data.properties['frequency'])

        # check if the properties dictionary exists
        if 'popts' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['popts'] = [None] * max_num_lines
        
        if 'fitresult' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fitresult'] = [None] * max_num_lines

        if 'transitions' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['transitions'] = [None] * max_num_lines

        if 'fit_parameter' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fit_parameter'] = [None] * max_num_lines
            
        if 'fit_parameter_unc' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fit_parameter_unc'] = [None] * max_num_lines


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

    def fit_multi_peaks(self, **kwds):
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
        
 
        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(self.fit_data.properties['frequency'])

        # check if the properties dictionary exists
        if 'popts' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['popts'] = [None] * max_num_lines
        
        if 'fitresult' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fitresult'] = [None] * max_num_lines

        if 'transitions' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['transitions'] = [None] * max_num_lines

        if 'fit_parameter' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fit_parameter'] = [None] * max_num_lines
            
        if 'fit_parameter_unc' in self.fit_data.properties:
            pass
        else:
            self.fit_data.properties['fit_parameter_unc'] = [None] * max_num_lines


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



 
class FIDViewerGUI(QMainWindow, Ui_MainWindow):
    """
    Defines the main window of the GUI.
    """
    signalShowMessage = QtCore.pyqtSignal(str, list)

    def __init__(self):
        """
        All the functionality of the main buttons should be defined here,
        as well as additional initializations (e.g. the plot window) and
        looping timers.
        """
        # super is basically mandatory; see
        # http://stackoverflow.com/questions/23981625/why-is-super-used-so-much-in-pyside-pyqt
        # for more info
        super(self.__class__, self).__init__()
        self.setupUi(self)  # was defined in a skeleton automatically
        self.timeGUIStart = datetime.datetime.now()
        self.programName = "FID Viewer GUI"
        self.programGitHash = miscfunctions.get_git_hash()
        # self.setWindowIcon(QtGui.QIcon(os.path.join(ui_path, 'xxx.svg')))
        self.debugging = False

        self.measurement = []
        self.catalogs = {'filename': [],
                         'catalog': [],
                         'calc_freqs': [],
                         'transitions': []}
        
        self.line_data = []
        
        # self.data = Measurement()
        #self.measurement.append(Measurement())
        #self.data = self.measurement[-1]

        self.create_menu()
        # self.init_measurement_table()
        self.init_measurements_tree()
        self.init_averaging_table()
        self.init_peaks_table()
        self.init_fit_table()
        self.init_catalog_table()
        self.init_line_table()  # table that will contain properties of fitted lines 

        #new_row = [0, 1, 2, self.measurement[-1].filename]
        #self.model.insertRow(self.model.rowCount(), new_row)
        #        
        self.tV_Peaks.resizeColumnsToContents()
        self.tV_Peaks.resizeRowsToContents()

        self.tV_lines.resizeColumnsToContents()
        # print(self.model.data(0,0))

        # create plot widgets for the different plots
        self.plt_spectrum = self.FID.plot()  # Frequency domain spectrum
        self.plt_fids = {}  # Contains a dictionary with plot items for FID signals
        self.plt_iq_i = self.FID.plot()  # IQ spectrum
        self.plt_iq_q = self.FID.plot()  # IQ spectrum
        self.plt_iq_sim = self.FID.plot()  # IQ spectrum of the simulated FID
        self.plt_spectrum_sim = self.FID.plot(pen='r')  # Frequency domain spectrum of the simulated FID
        self.plt_lines = {None: self.FID.plot(pen='b')}  # dictionary that contains the plot widgets for the lines (key is the tag)
        self.plt_residual = self.FID.plot(pen=0.5)  # Residual of the fit

        self.plt_catalogs = {}  # dictionary that contains the plot widgets for the catalogs
        self.plt_peaks = self.FID.plot(pen=None, symbol='o')  # Peaks found in the spectrum

        self.FID.setLabel('bottom', 'Frequency', 'Hz')
        self.FID.setLabel('left', 'Intensity', 'a.u.')
        self.FID.showGrid(x=True, y=True)

        self.FIDSigMouseClick = pg.SignalProxy(
            self.FID.scene().sigMouseClicked,
            rateLimit=10,
            slot=self.FIDMouseClick)
        
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()
        self.plt_spectrum.hide()
        self.plt_peaks.hide()
        self.plt_iq_sim.hide()
        self.plt_spectrum_sim.hide()
        for plot in self.plt_lines.values():
            plot.hide()

        for plot in self.plt_fids.values():
            plot.show()

        # connect Buttons
        self.pB_CalculateSpectrum.clicked.connect(self.calculate_spectrum)
        self.pB_Average_fd.clicked.connect(self.average_spectra)
        self.pB_Average_td.clicked.connect(self.average_fid)
        self.pB_Difference_fd.clicked.connect(self.calc_difference_spectra)
        self.pB_Difference_td.clicked.connect(self.calc_difference_fid) 
        self.pB_find_peaks.clicked.connect(self.find_peaks)
        self.pB_ExportPeaks.clicked.connect(self.export_peaks)
        self.pB_FitPeaks.clicked.connect(self.fit_peaks)
        self.pB_FitMultiPeaks.clicked.connect(self.fit_multi_peaks)
        self.pB_CopyToFit.clicked.connect(self.copy_peaks_to_fit)
        self.pB_ClearPeaks.clicked.connect(self.clear_peaks)
        self.pB_CopyPeaks.clicked.connect(self.copy_fit_to_analysis)
        self.pB_AnalysisDelete.clicked.connect(self.delete_line_row)
        self.pB_AnalysisRefit.clicked.connect(self.refit_line_row)
        self.pB_CatalogCopyToFit.clicked.connect(self.copy_catalog_peaks_to_fit)


        # connect ComboBoxes
        self.cB_SelectViewerObject.currentIndexChanged.connect(
            self.select_viewer_object)
        # data.plot_fid(0, phases=(0, 90, 180, 270), pwidget=mainGUI.FID)
        #self.data.plot_fid_iq(pwidget=self.FID)
        self.cB_SelectCatalog.currentIndexChanged.connect(
            self.update_catalog_table)

        self.dSB_StartTime.setValue(2.0)
        self.dSB_StopTime.setValue(60.0)



        # connect SpinBoxes
        self.dSB_StartTime.valueChanged.connect(self.calculate_spectrum)
        self.dSB_StopTime.valueChanged.connect(self.calculate_spectrum)
        self.dSB_LOFrequency.valueChanged.connect(self.calculate_spectrum)
        self.dSB_RaiseTime.valueChanged.connect(self.calculate_spectrum)
        self.dSB_FallTime.valueChanged.connect(self.calculate_spectrum)

        self.dSB_NoiseScale.setValue(1.0)
        self.dSB_PeakHeight.setValue(1.0e-6)
        self.dSB_PeakWidth.setValue(6.0)
        self.sB_RickerWidth.setValue(10)
        self.sB_RickerPoints.setValue(25)

        self.dSB_CatalogFreqFrom.valueChanged.connect(self.update_stick_diagram)
        self.dSB_CatalogFreqTo.valueChanged.connect(self.update_stick_diagram)
        self.dSB_CatalogMinIntensity.valueChanged.connect(self.update_stick_diagram) 
        self.dSB_CatalogCutoutWidth.valueChanged.connect(self.update_stick_diagram)
        self.cB_CatalogCutoutLines.stateChanged.connect(self.update_stick_diagram)

        self.dSB_CatalogMinIntensity.setValue(-4.0)

        self.expSB_CatalogScale.opts['formatString'] = "%.2e"
        self.expSB_CatalogScale.setValue(1.0)
        self.expSB_CatalogScale.textEdited.connect(self.update_stick_diagram)

        self.expSB_Threshold.opts['formatString'] = "%.2e"
        self.expSB_Threshold.setValue(1.0e-6)
        
        self.dSB_Splitting.setValue(0.100)
        self.dSB_tau.setValue(6.777e4)
        self.dSB_tau2.setValue(-3.184e8)
        self.dSB_AmplitudePeak1_i.setValue(-3.5e-5)
        self.dSB_AmplitudePeak2_i.setValue(3.5e-5)
        self.dSB_AmplitudePeak1_q.setValue(-3.5e-5)
        self.dSB_AmplitudePeak2_q.setValue(3.5e-5)
        self.dSB_dtPeak1_i.setValue(-3.603e-2)
        self.dSB_dtPeak2_i.setValue(3.674e-1)
        self.dSB_dtPeak1_q.setValue(-3.603e-2)
        self.dSB_dtPeak2_q.setValue(3.674e-1)

        # connect LineEdits
        self.lE_NumAverages.editingFinished.connect(self.set_num_averages)
        # connect QTableViews
        #self.tableView.selectionModel().selectionChanged.connect(
        #    self.select_measurement)

        # connect QCheckBox
        self.cB_ShowPeaks.stateChanged.connect(self.show_peaks)

        # connect QTreeView
        self.tV_Measurements.selectionModel().selectionChanged.connect(
            self.select_measurement)

        self.tV_Average.dropEvent = self.dropEvent

        self.tV_Average.openContextMenu = self.openContextMenuAverage
        self.tV_Average.remove_measurement_avg = self.remove_measurement_avg
        #self.tV_Average.action2_triggered = self.action2_triggered

        self.tV_Average.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tV_Average.customContextMenuRequested.connect(self.tV_Average.openContextMenu)

        self.tV_Measurements.openContextMenu = self.openContextMenuMeas
        self.tV_Measurements.remove_measurement = self.remove_measurement
        self.tV_Measurements.save_measurement = self.save_measurement

        self.tV_Measurements.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tV_Measurements.customContextMenuRequested.connect(self.tV_Measurements.openContextMenu)


    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and event.modifiers() == QtCore.Qt.ControlModifier:
            mouse_pos = event.pos()
            # mouse_pos = event.scenePos()
            # self.handleCtrlRightClick(mouse_pos)

    def handleCtrlRightClick(self, pos):
        # Handle the mouse position here
        print(f"Ctrl + Right-Button clicked at position: {pos}")
        if hasattr(self, 'plt_spectrum') and self.plt_spectrum.isVisible():
            viewBox = self.plt_spectrum.getViewBox()
            x_range = viewBox.viewRange()[0][1] - viewBox.viewRange()[0][0]
            freq_pos = viewBox.mapSceneToView(pos).x() - self.data.lo_frequency * 1.0e6
            # freq_pos = viewBox.mapToView(pos).x() - self.data.lo_frequency * 1.0e6
            print("MapToView: ", viewBox.mapToView(pos).x())
            print("MapSceneToView: ", viewBox.mapSceneToView(pos).x())

            intens_pos = self.plt_spectrum.getViewBox().mapSceneToView(pos).y()
            print("X-Range: ", x_range)
            print("Frequency Position: ", freq_pos)
            print("0.025 x X-Range: ", 0.025 * x_range)

            print("Peakfinder Properties: ", self.data.peakfinder_properties)
            if hasattr(self.data, 'peakfinder_properties'):
                print("Peakfinder Properties: ", self.data.peakfinder_properties)
                if len(self.data.peakfinder_properties['frequency']) > 0:
                    closest_peak = np.argmin(np.abs(self.data.peakfinder_properties['frequency'] - freq_pos))

                if (len(self.data.peakfinder_properties['frequency'])> 0
                        and np.abs(self.data.peakfinder_properties['frequency'][closest_peak] - freq_pos) < 0.025 * x_range):
                    print("Delete Peak: ", closest_peak, "Position: ", self.data.peakfinder_properties['frequency'][closest_peak])
                    # self.data.spectrum.peaks = np.delete(self.data.spectrum.peaks, closest_peak)

                    for key in self.data.peakfinder_properties.keys():
                        try:
                            self.data.peakfinder_properties[key] = np.delete(self.data.peakfinder_properties[key], closest_peak)
                        except IndexError:
                            print("Index Error")
                            print("Key: ", key)
                            print("Properties: ", self.data.peakfinder_properties[key])
                            print("Closest Peak: ", closest_peak)

                    self.peakModel.removeRow(closest_peak)
                else:
                    # add a peak at this position
                    if self.data.peakfinder_properties is None:
                        self.data.peakfinder_properties = {}
                        for key in ['peak_heights', 'prominences', 'left_bases', 'right_bases', 'widths',
                                    'width_heights', 'left_ips', 'right_ips', 'peaks', 'frequency']:
                            self.data.peakfinder_properties[key] = []

                    for key in self.data.peakfinder_properties.keys():
                        if key == 'frequency':
                            # frequency = (freq_pos - self.data.lo_frequency) * 1.0e-
                            self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], freq_pos)
                        else:
                            self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], np.nan)
                    # self.data.spectrum.peaks = np.append(self.data.spectrum.peaks,
                    #                                      np.argmin(np.abs(self.data.spectrum.x - freq_pos)))

                    self.peakModel.insertRow(
                        self.peakModel.rowCount(),
                        [1, self.peakModel.rowCount(), freq_pos * 1.0e-6 + self.data.lo_frequency])
                    
                    print("Add Peak: ", freq_pos * 1.0e-6 + self.data.lo_frequency)

                idx = np.abs(self.data.spectrum.x - self.data.peakfinder_properties['frequency'][-1]).argmin()
                self.plt_peaks.setData(
                    # x=self.data.spectrum.x[self.data.spectrum.peaks] + 1.0e6 * self.data.lo_frequency,
                    # y=self.data.spectrum.convolved_spec[self.data.spectrum.peaks])
                    x=self.data.peakfinder_properties['frequency'][-1] + 1.0e6 * self.data.lo_frequency,
                    y=self.data.spectrum.y[idx])


                    
                # print("Frequency - Position: ", self.plt_spectrum.getViewBox().toScene(frequency * 1.0e6).x())
                #peak = np.argmin(np.abs(self.peaks - freq_pos))
                #print("Peak: ", peak, "Position: ", self.peaks[peak])

    def FIDMouseClick(self, mouseEvent):
        """
        This is the function that is called each time the mouse button
        is clicked on the top plot.

        It first processes the coordinates of the click, and some bounding
        ranges around these coordinates. Then it checks what modifying
        buttons may be active (i.e. CTRL, ALT or SHIFT), and possibly
        performs additional things.

        :param mouseEvent: the mouse event that is sent by the PlotWidget signal
        :type mouseEvent: tuple(pyqtgraph.GraphicsScene.mouseEvents.MouseClickEvent, None)
        """
        # convert mouse coordinates to XY wrt the plot
        mousePos = mouseEvent[0].scenePos()
        viewBox = self.FID.getViewBox()
        mousePos = viewBox.mapSceneToView(mousePos)
        mousePos = (mousePos.x(), mousePos.y())
        modifier = QtWidgets.QApplication.keyboardModifiers()
        print("mousePos: ", mousePos)
        print("Modifier: ", modifier)
        pos = mousePos
        if modifier != QtCore.Qt.ControlModifier:
            return
        
        if hasattr(self, 'plt_spectrum') and self.plt_spectrum.isVisible():

            viewBox = self.plt_spectrum.getViewBox()
            x_range = viewBox.viewRange()[0][1] - viewBox.viewRange()[0][0]
            freq_pos = mousePos[0] - self.data.lo_frequency * 1.0e6

            print("X-Range: ", x_range)
            print("Frequency Position: ", freq_pos)
            print("0.025 x X-Range: ", 0.025 * x_range)

            # initialize peakfinder_properties
            if self.data.peakfinder_properties is None:
                self.data.peakfinder_properties = {}
                for key in ['peak_heights', 'prominences', 'left_bases', 'right_bases', 'widths',
                            'width_heights', 'left_ips', 'right_ips', 'peaks', 'frequency']:
                    if key in ['peaks']:
                        self.data.peakfinder_properties[key] = np.array([], dtype=int)
                    else:
                        self.data.peakfinder_properties[key] = []

            # If the the position clicked is close to an existing peak, delete this peak, otherwise add a new peak
            if len(self.data.peakfinder_properties['frequency']) > 0:
                closest_peak = np.argmin(np.abs(self.data.peakfinder_properties['frequency'] - freq_pos))

            if (len(self.data.peakfinder_properties['frequency'])> 0 and np.abs(self.data.peakfinder_properties['frequency'][closest_peak] - freq_pos) < 0.025 * x_range):
                print("Delete Peak: ", closest_peak, "Position: ", self.data.peakfinder_properties['frequency'][closest_peak])
                # self.data.spectrum.peaks = np.delete(self.data.spectrum.peaks, closest_peak)

                for key in self.data.peakfinder_properties.keys():
                    try:
                        self.data.peakfinder_properties[key] = np.delete(self.data.peakfinder_properties[key], closest_peak)
                    except IndexError:
                        print("Index Error")
                        print("Key: ", key)
                        print("Properties: ", self.data.peakfinder_properties[key])
                        print("Closest Peak: ", closest_peak)

                self.peakModel.removeRow(closest_peak)
            else:
                # add a peak at this position
                idx = np.abs(self.data.spectrum.x - freq_pos).argmin()
                print("Index: ", idx)
                for key in self.data.peakfinder_properties.keys():
                    if key == 'frequency':
                        # frequency = (freq_pos - self.data.lo_frequency) * 1.0e-
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], freq_pos)
                    elif key == 'peaks':
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], idx)
                    elif key == 'peak_heights':
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], self.data.spectrum.y[idx])
                    else:
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], np.nan)
                # self.data.spectrum.peaks = np.append(self.data.spectrum.peaks,
                #                                      np.argmin(np.abs(self.data.spectrum.x - freq_pos)))
                self.peakModel.insertRow(
                    self.peakModel.rowCount(),
                    [1, self.peakModel.rowCount(), freq_pos * 1.0e-6 + self.data.lo_frequency,
                     self.data.spectrum.y[idx]])
                
                print("Add Peak: ", freq_pos * 1.0e-6 + self.data.lo_frequency)

            # update peaks in the plot
            try:
                self.plt_peaks.setData(
                    x=self.data.spectrum.x[self.data.peakfinder_properties['peaks']] + 1.0e6 * self.data.lo_frequency,
                    y=self.data.spectrum.y[self.data.peakfinder_properties['peaks']])
            except Exception as e:
                print(self.data.peakfinder_properties['peaks'])
                print(type(self.data.peakfinder_properties['peaks']))
                print(e)


            self.tV_Peaks.resizeColumnsToContents()


    def dropEvent(self, event):
        if event.source() == self.tV_Measurements:
            mimeData = event.mimeData()
            print("MimeData: ", mimeData.text())
            if mimeData.hasFormat('application/x-qabstractitemmodeldatalist'):
                encodedData = mimeData.data('application/x-qabstractitemmodeldatalist')
                stream = QtCore.QDataStream(encodedData, QtCore.QIODevice.ReadOnly)
                while not stream.atEnd():
                    mid = stream.readInt32()
                    idx = stream.readInt32()
                    stype = stream.readQVariant()
                    text = stream.readQVariant()

                    # print("Mid: ", mid, "IDX: ", idx,
                    #       "Type: ", stype,
                    #       "Text: ", text)

                    fname = self.measurement[mid].filename  
                    num_avg = self.measurement[mid].num_averages

                    item = QtGui.QStandardItem(text)
                    # self.tableModel.appendRow(item)
                    # self.tableModel.insertRow(self.tableModel.rowCount(), [text, 0])
                    self.tableModel.insertRow(
                        self.tableModel.rowCount(),
                        [1, mid, stype, idx, fname, num_avg])   

                event.acceptProposedAction()

    def openContextMenuAverage(self, position):
        contextMenu = QtWidgets.QMenu(self)
        action1 = contextMenu.addAction("Remove")
        # action2 = contextMenu.addAction("Action 2")
        action1.triggered.connect(self.remove_measurement_avg)
        # action2.triggered.connect(self.action2_triggered)
        contextMenu.exec_(QtGui.QCursor.pos())

    def remove_measurement_avg(self):
        selected_indexes = self.tV_Average.selectionModel().selectedIndexes()  
        if selected_indexes:
            idx = selected_indexes[0]
            # self.tableModel.removeRow(idx.row())
            self.tV_Average.model().removeRow(idx.row())
            # self.tv_model.removeRow(idx.row())
            # print("Remove Measurement: ", idx.row())

    def openContextMenuMeas(self, position):
        contextMenu = QtWidgets.QMenu(self)
        action1 = contextMenu.addAction("Save Spectrum")
        action2 = contextMenu.addAction("Remove")
        action1.triggered.connect(self.save_measurement)
        action2.triggered.connect(self.remove_measurement)
        
        contextMenu.exec_(QtGui.QCursor.pos())

    def remove_measurement(self):
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            idx = selected_indexes[0]
            # self.tableModel.removeRow(idx.row())
            self.tV_Measurements.model().removeRow(idx.row())
            # self.tv_model.removeRow(idx.row())
            # print("Remove Measurement: ", idx.row())

    def save_measurement(self):
        """
        Save the selected spectrum to a file.
        """
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            idx = selected_indexes[0]
        else:
            return

        default_filename = self.measurement[idx.row()].filename.replace('.npy', '_spec.dat')

        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Spectrum",default_filename,
            filter="Spectrum files (*_spec.dat);;All files (*)",
            )
        s = spectrum.Spectrum(
            self.measurement[idx.row()].spectrum.x * 1.0e-6 + self.measurement[idx.row()].lo_frequency,
            self.measurement[idx.row()].spectrum.y)

        if filename:
            # self.data.spectrum.save(filename)
            s.save(filename)

    def copy_peaks_to_fit(self):
        selected_indexes = self.tV_Peaks.selectionModel().selectedIndexes()  
        # for idx in selected_indexes:
        #     print("Copy peak: ", idx.row())
        # print("IDX: ", selected_indexes)    
        pidx = np.unique(np.array([int(self.peakModel._items[idx.row()][1]) for idx in selected_indexes]))
        print("Copy Peaks: ", pidx)
        print("Frequencies: ", self.data.peakfinder_properties['frequency'][pidx])

        if 'frequency' in self.data.fit_data.properties:
            self.data.fit_data.properties['frequency'] = np.concatenate((
                self.data.fit_data.properties['frequency'],
                self.data.peakfinder_properties['frequency'][pidx]))
            self.data.fit_data.properties['peak_heights'] = np.concatenate((
                self.data.fit_data.properties['peak_heights'],
                self.data.peakfinder_properties['peak_heights'][pidx]))
            self.data.fit_data.properties['popts'] = self.data.fit_data.properties['popts'] + [None] * len(pidx)
            self.data.fit_data.properties['fitresult'] = self.data.fit_data.properties['fitresult'] + [None] * len(pidx)
            self.data.fit_data.properties['transitions'] = self.data.fit_data.properties['transitions'] + [None] * len(pidx)
            self.data.fit_data.properties['parameters'] = self.data.fit_data.properties['parameters'] + [None] * len(pidx)
            self.data.fit_data.properties['fit_parameter'] = self.data.fit_data.properties['fit_parameter'] + [None] * len(pidx)
            self.data.fit_data.properties['fit_parameter_unc'] = self.data.fit_data.properties['fit_parameter_unc'] + [None] * len(pidx)
        else:
            num_entries = len(pidx)
            self.data.fit_data.properties['frequency'] = self.data.peakfinder_properties['frequency'][pidx]
            self.data.fit_data.properties['peak_heights'] = self.data.peakfinder_properties['peak_heights'][pidx]
            self.data.fit_data.properties['parameters'] = [None] * num_entries
            self.data.fit_data.properties['popts'] = [None] * num_entries
            self.data.fit_data.properties['fitresult'] = [None] * num_entries
            self.data.fit_data.properties['transitions'] = [None] * num_entries
            self.data.fit_data.properties['fit_parameter'] = [None] * num_entries
            self.data.fit_data.properties['fit_parameter_unc'] = [None] * num_entries

        self.update_fit_table()

    def copy_catalog_peaks_to_fit(self):
        """
        Loops through the peaks of one catalog and copies line to the peakfinder table
        if a peak is seen in the spectrum whose intensity is greater than the threshold.
        """

        # get the catalog that is selected
        idx = self.cB_SelectCatalog.currentIndex()

        freq_from = self.dSB_CatalogFreqFrom.value()
        freq_to = self.dSB_CatalogFreqTo.value()
        min_intensity = 10**self.dSB_CatalogMinIntensity.value()
        # scale = self.expSB_CatalogScale.value()  # could be needed if catalog frequencies are filtered by intensity.
        threshold = self.expSB_Threshold.value() # / scale

        splitting = 150.0e3

        # get all frequencies from the catalog that are within the frequency range of the spectrum
        freqs = np.array([float(trans.calc_freq) * 1.0e6
                          for trans in self.catalogs['transitions'][idx]
                          if trans.calc_freq > freq_from
                            and trans.calc_freq < freq_to
                            and trans.intensity > min_intensity])
        
        intensities = np.array([float(trans.intensity)
                                for trans in self.catalogs['transitions'][idx]
                                if trans.calc_freq > freq_from
                                  and trans.calc_freq < freq_to
                                  and trans.intensity > min_intensity])


        # check if there is a peak in the spectrum that is close to the frequency of the catalog line
        self.data.peakfinder_properties = {'frequency': [], 'peak_heights': []}

        # print("Frequencies", freqs[:10])
        # print("LO Frequency: ", self.data.lo_frequency)
        for freq in freqs:
            idx_peak1 = np.abs(self.data.spectrum.x - (freq - self.data.lo_frequency * 1.0e6) - 0.5 * splitting).argmin()
            idx_peak2 = np.abs(self.data.spectrum.x - (freq - self.data.lo_frequency * 1.0e6) + 0.5 * splitting).argmin()
            # print(idx_peak1, idx_peak2)
            # print(self.data.spectrum.x[idx_peak1], self.data.spectrum.x[idx_peak2])
            # print(self.data.spectrum.y[idx_peak1], self.data.spectrum.y[idx_peak2])

            # if yes, copy the catalog line to the fit table
            if self.data.spectrum.y[idx_peak1] > threshold and self.data.spectrum.y[idx_peak2] > threshold:
                self.data.peakfinder_properties['frequency'].append((freq - self.data.lo_frequency * 1.0e6))
                self.data.peakfinder_properties['peak_heights'].append(0.5 * (self.data.spectrum.y[idx_peak1]
                                                                              + self.data.spectrum.y[idx_peak2]))

        self.data.peakfinder_properties['frequency'] = np.array(self.data.peakfinder_properties['frequency'])
        self.data.peakfinder_properties['peak_heights'] = np.array(self.data.peakfinder_properties['peak_heights'])

        self.update_peaks_table()

        if hasattr(self, 'plt_peaks'):
            idx = np.array([np.abs((self.data.spectrum.x-freq)).argmin() for freq in self.data.peakfinder_properties['frequency']])

            self.plt_peaks.setData(
                x = self.data.spectrum.x[idx] + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum.y[idx])


    def clear_peaks(self):
        """
        Remove all peaks from the peakfinder table.
        """
        self.data.peakfinder_properties = None
        self.update_peaks_table()

    def init_averaging_table(self):
        data = []
        headers = ["Use", "ID", "Type", "Index", "Name", "# Avg"]

        self.tableModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Average.setModel(self.tableModel)
        self.tV_Average.setAcceptDrops(True)
        self.tV_Average.setDropIndicatorShown(True)
        self.tV_Average.setDragDropMode(QtWidgets.QAbstractItemView.DropOnly)

    def init_peaks_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Height"]

        self.peakModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Peaks.setModel(self.peakModel)
        self.peakModel.setColumnFloat(2, '{:.4f}')
        self.peakModel.setColumnFloat(3, '{:.4f}')

#         self.addRowBtn = QtWidgets.QPushButton()
        # self.addRowBtn.clicked.connect(self.addRowBtn_clicked)
        # self.peakModel.addWidget(self.addRowBtn)

        # self.peakModel.insertRow(self.peakModel.rowCount(), [1, 2, 2222.0]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])

    def init_fit_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Splitting", "Tau", "Tau2",
                   "Amplitude_i_peak1", "Amplitude_i_peak2",
                   "dt_i_peak1", "dt_i_peak2",
                   "Amplitude_q_peak1", "Amplitude_q_peak2",
                   "dt_q_peak1", "dt_q_peak2",]

        self.fitModel = TableModel(data, headers, checkableColumns=0)
        self.tV_FitPeaks.setModel(self.fitModel)
        self.fitModel.setColumnFloat(2, '{:.4f}')
        self.fitModel.setColumnFloat(3, '{:.4f}')
        self.fitModel.setColumnFloat(4, '{:.4f}')
        self.fitModel.setColumnFloat(5, '{:.4f}')
        self.fitModel.setColumnFloat(6, '{:.4f}')
        self.fitModel.setColumnFloat(7, '{:.4f}')
        self.fitModel.setColumnFloat(8, '{:.4f}')
        self.fitModel.setColumnFloat(9, '{:.4f}')
        self.fitModel.setColumnFloat(10, '{:.4f}')
        self.fitModel.setColumnFloat(11, '{:.4f}')
        self.fitModel.setColumnFloat(12, '{:.4f}')
        self.fitModel.setColumnFloat(13, '{:.4f}')
        self.fitModel.setColumnFloat(14, '{:.4f}')

        self.tV_FitPeaks.resizeColumnsToContents()


    def init_catalog_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Intensity", "QN-Up", "QN-Low"]

        self.catModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Catalog.setModel(self.catModel)
        self.catModel.setColumnFloat(2, '{:.4f}')
        self.catModel.setColumnFloat(3, '{:.3f}')
        
        # self.peakModel.insertRow(self.peakModel.rowCount(), [1, 2, 2222.0]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])

    def init_line_table(self):
        """
        Initialize the table that will contain the properties of the fitted lines and will be used for line assignment etc. .
        """
        data = []
        headers = ["Use", "ID", "Trans.Frequency", 
                   "Frequency", "Splitting", "Tau", "Tau2",  # parameters derived from fit
                   "Amplitude_i_peak1", "Amplitude_i_peak2",
                   "dt_i_peak1", "dt_i_peak2",
                   "Amplitude_q_peak1", "Amplitude_q_peak2",
                   "dt_q_peak1", "dt_q_peak2",
                   "Filename",
                   "Tag", "QN-Up", "QN-Low"  # additional information from line assignment
                   ]
        self.linModel = TableModel(data, headers, checkableColumns=0)
        self.tV_lines.setModel(self.linModel)
        self.linModel.setColumnFloat(2, '{:.4f}')
        self.linModel.setColumnFloat(3, '{:.4f}')
        self.linModel.setColumnFloat(4, '{:.4f}')
        self.linModel.setColumnFloat(5, '{:.4f}')
        self.linModel.setColumnFloat(6, '{:.4f}')
        self.linModel.setColumnFloat(7, '{:.4f}')
        self.linModel.setColumnFloat(8, '{:.4f}')
        self.linModel.setColumnFloat(9, '{:.4f}')
        self.linModel.setColumnFloat(10, '{:.4f}')
        self.linModel.setColumnFloat(11, '{:.4f}')
        self.linModel.setColumnFloat(12, '{:.4f}')
        self.linModel.setColumnFloat(13, '{:.4f}')
        self.linModel.setColumnFloat(14, '{:.4f}')

    def delete_line_row(self):
        """
        Delete the selected line from the line table.
        """
        selected_indexes = self.tV_lines.selectionModel().selectedIndexes()  
        if selected_indexes:
            for row in np.sort(np.unique([idx.row() for idx in selected_indexes]))[::-1]:
                self.line_data.pop(row)
                self.linModel.removeRow(row)
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()

    def refit_line_row(self):
        """
        Refit the selected line.

        Line is moved from the line table to the fit table.
        """

        selected_indexes = self.tV_lines.selectionModel().selectedIndexes()
        if selected_indexes:

            pidx = np.sort(np.unique([idx.row() for idx in selected_indexes]))[::-1]
            frequencies = []
            parameters = []
            peak_heights = []

            for row in pidx:

                if hasattr(self, 'data') is False:
                    continue
                # insert row again in fit table
                # self.fitModel.insertRow(self.fitModel.rowCount(), self.line_data[row][:15])
                
                # remove row from line table
                data = self.line_data.pop(row)
                self.linModel.removeRow(row)

                frequencies.append((data[0] - self.data.lo_frequency) * 1.0e6)
                parameters.append(data[0:])
                peak_heights.append(0.25 * (np.abs(data[5])+np.abs(data[6])+np.abs(data[9])+np.abs(data[10])))

            print("Copy Peaks: ", pidx)
            print("Frequencies: ", frequencies)

            if 'frequency' in self.data.fit_data.properties:
                self.data.fit_data.properties['frequency'] = np.concatenate((
                    self.data.fit_data.properties['frequency'],
                    np.array(frequencies)))
                self.data.fit_data.properties['peak_heights'] = np.concatenate((
                    self.data.fit_data.properties['peak_heights'],
                    np.array(peak_heights)))
                self.data.fit_data.properties['popts'] = self.data.fit_data.properties['popts'] + [None] * len(pidx)
                self.data.fit_data.properties['fitresult'] = self.data.fit_data.properties['fitresult'] + [None] * len(pidx)
                self.data.fit_data.properties['transitions'] = self.data.fit_data.properties['transitions'] + [None] * len(pidx)
                self.data.fit_data.properties['parameters'] = self.data.fit_data.properties['parameters'] + [None] * len(pidx)
                self.data.fit_data.properties['fit_parameter'] = self.data.fit_data.properties['fit_parameter'] + [None] * len(pidx)
                self.data.fit_data.properties['fit_parameter_unc'] = self.data.fit_data.properties['fit_parameter_unc'] + [None] * len(pidx)
            else:
                num_entries = len(pidx)
                self.data.fit_data.properties['frequency'] = np.array(frequencies)
                self.data.fit_data.properties['peak_heights'] = np.array(peak_heights)
                self.data.fit_data.properties['parameters'] = [None] * num_entries
                self.data.fit_data.properties['popts'] = [None] * num_entries
                self.data.fit_data.properties['fitresult'] = [None] * num_entries
                self.data.fit_data.properties['transitions'] = [None] * num_entries
                self.data.fit_data.properties['fit_parameter'] = [None] * num_entries
                self.data.fit_data.properties['fit_parameter_unc'] = [None] * num_entries

            self.update_fit_table()

            self.update_line_plot()
            self.plot_spectrum_lines()
            self.plot_residual()


    def assign_transitions(self):
        """
        Assign the transitions in the line table to catalog lines.
        """
        max_obs_calc = 0.1  # maximum difference between observed and calculated frequency in Hz

        # loop through all catalogs
        for cat_idx, frequencies in enumerate(self.catalogs['calc_freqs']):
            # loop through all lines in the line table
            for idx, line in enumerate(self.line_data):
                tag = self.line_data[idx][14]
                qn_up = self.line_data[idx][15]
                qn_low = self.line_data[idx][16]

                # skip catalog if a tag has been assigned
                if ((tag is not None) and (tag != self.catalogs['transitions'][cat_idx][0].tag)):
                    continue

                # skip if it is already assigned
                if qn_up is not None and qn_low is not None:
                    continue

                # determine closest line in catalog
                freq_lower_sideband = self.data.lo_frequency - float(line[1]) * 1.0e-6
                idx_lower_sideband = np.abs(frequencies - freq_lower_sideband).argmin()

                freq_upper_sideband = self.data.lo_frequency + float(line[1]) * 1.0e-6
                idx_upper_sideband = np.abs(frequencies - freq_upper_sideband).argmin()

                if np.abs(frequencies[idx_lower_sideband] - freq_lower_sideband) < np.abs(frequencies[idx_upper_sideband] - freq_upper_sideband):
                    fidx = idx_lower_sideband
                    exp_freq = freq_lower_sideband
                else:
                    fidx = idx_upper_sideband
                    exp_freq = freq_upper_sideband

                if np.abs(frequencies[fidx] - exp_freq) < max_obs_calc:
                    # maybe the sideband should be checked.
                    self.line_data[idx][0] = exp_freq

                    self.line_data[idx][14] = self.catalogs['transitions'][cat_idx][fidx].tag
                    self.line_data[idx][15] = self.catalogs['transitions'][cat_idx][fidx].qn_up.cat_str()
                    self.line_data[idx][16] = self.catalogs['transitions'][cat_idx][fidx].qn_low.cat_str()

        self.update_line_table()


    def init_measurements_tree(self):

        data = {}
#            'Parent 1': ['Child 1.1', 'Child 1.2'],
#            'Parent 2': ['Child 2.1', 'Child 2.2', 'Child 2.3'],
#            'Parent 3': ['Child 3.1']
#        }
        headers = ["Name"]

        #self.treeView = QtWidgets.QTreeView(self)
        self.tv_model = MeasurementsModel(data, headers)
        self.tV_Measurements.setModel(self.tv_model)
        self.tV_Measurements.setDragEnabled(True)

    def select_measurement(self, selected, deselected):
        """
        Select the measurement from the treeview and update the
        data in the FID plots.
        """
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            parentIndex = selected_indexes[0]
        else:
            return

        print("Selected Index: ", parentIndex.row())
        print("Selected Data: ", self.tv_model.getItemData(parentIndex))
        mindex = self.tv_model.getUppermostParentBelowRoot(parentIndex)
        print("Uppermost Parent: ", mindex.row())
        print("Selected Data: ", self.tv_model.getItemData(mindex))

        print(len(self.measurement))
        self.data = self.measurement[mindex.row()]

        try:
            self.plot_fid(phases=self.data.fids.keys())
        except AttributeError:
            pass

        try:
            self.plot_fid_iq()
        except AttributeError:
            pass

        try:
            self.plot_spectrum()
        except AttributeError:
            pass

        try:
            self.plot_peaks()
        except AttributeError:
            pass

        # self.data.plot_spectrum(pwidget=self.FID)
        self.select_viewer_object()
        self.show_info()
        self.update_peaks_table()

    def average_spectra(self):
        """
        Average the selected spectra and add the averaged spectrum to the
        """
        print(self.tableModel._items)
        
        sum_avg = 0
        for cc, item in enumerate(self.tableModel._items):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                avg_spec = spectrum.Spectrum(
                    self.measurement[item[1]].spectrum.x,
                    num_avg * self.measurement[item[1]].spectrum.y)
            else:
                avg_spec.y += num_avg * self.measurement[item[1]].spectrum.y

        avg_spec.y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = sum_avg
        self.measurement[-1].lo_frequency = lo_freq

        # self.data = self.measurement[-1]
        self.measurement[-1].spectrum = avg_spec
        self.measurement[-1].filename = "Average_Spectrum"

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={# "FIDs": ["0°", "90°", "180°", "270°"],
                  # "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})

    def average_fid(self):
        """
        Average the selected spectra and add the averaged spectrum to the
        """
        print(self.tableModel._items)
        fids = {}
        sum_avg = 0
        
        for cc, item in enumerate(self.tableModel._items):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase] = spectrum.FID(
                        self.measurement[item[1]].fids[phase].x,
                        num_avg * self.measurement[item[1]].fids[phase].y)
            else:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase].y += num_avg * self.measurement[item[1]].fids[phase].y

        for phase in fids.keys():
            fids[phase].y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = sum_avg
        self.measurement[-1].lo_frequency = lo_freq
        
        # self.data = self.measurement[-1]
        self.measurement[-1].fids = fids
        self.measurement[-1].filename = "Average_TimeDomain"

        self.measurement[-1].calculate_spectrum()

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={"FIDs": ["0°", "90°", "180°", "270°"],
                  "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})
        
    def calc_difference_spectra(self):
        """
        Calculate the difference between two spectra.
        """
        print(self.tableModel._items)
        
        for cc, item in enumerate(self.tableModel._items):
            num_avg = float(self.measurement[item[1]].num_averages)
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                diff_spec = spectrum.Spectrum(
                    self.measurement[item[1]].spectrum.x,
                    self.measurement[item[1]].spectrum.y)
            elif cc == 1:
                diff_spec.y -= self.measurement[item[1]].spectrum.y


        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = num_avg
        self.measurement[-1].lo_frequency = lo_freq

        # self.data = self.measurement[-1]
        self.measurement[-1].spectrum = diff_spec
        self.measurement[-1].filename = "Difference_Spectrum"

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={# "FIDs": ["0°", "90°", "180°", "270°"],
                  # "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})


    def calc_difference_fid(self):
        """
        Calculate the difference between two spectra.
        """
        print(self.tableModel._items)
        fids = {}
        sum_avg = 0
        
        for cc, item in enumerate(self.tableModel._items):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase] = spectrum.FID(
                        self.measurement[item[1]].fids[phase].x,
                        self.measurement[item[1]].fids[phase].y)
            elif cc == 1:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase].y -= self.measurement[item[1]].fids[phase].y 
            else:
                pass

        # for phase in fids.keys():
        #     fids[phase].y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = num_avg
        self.measurement[-1].lo_frequency = lo_freq
        
        # self.data = self.measurement[-1]
        self.measurement[-1].fids = fids
        self.measurement[-1].filename = "Difference_TimeDomain"

        self.measurement[-1].calculate_spectrum()

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={"FIDs": ["0°", "90°", "180°", "270°"],
                  "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})
        
    def find_peaks(self):
        """
        """
        noise_scale = float(self.dSB_NoiseScale.value())
        peak_height = float(self.dSB_PeakHeight.value())
        peak_width = float(self.dSB_PeakWidth.value())
        ricker_width = int(self.sB_RickerWidth.value())
        ricker_points = int(self.sB_RickerPoints.value())

        self.data.find_peaks(peak_height=peak_height,
                             peak_width=peak_width,
                             noise_scale=noise_scale,
                             ricker_width=ricker_width,
                             ricker_points=ricker_points)
        
        # insert the data in the View
        print(self.data.peakfinder_properties.keys())

        # empty the table
        # self.peakModel._items = []        
        self.peakModel.removeRows(0, self.peakModel.rowCount())

        for pidx, peak in enumerate(self.data.peakfinder_properties['frequency']):
            self.peakModel.insertRow(
                self.peakModel.rowCount(),
                [1,  # clickbox
                 pidx,  # idx
                 float(peak * 1.0e-6 + self.data.lo_frequency),  # frequency
                 float(self.data.peakfinder_properties['peak_heights'][pidx]),  # height
                 ]) 
                # [1, pidx, peak * 1.0e-6 + self.data.lo_frequency]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])
            print("Peak: ", peak * 1.0e-6 + self.data.lo_frequency)

        if hasattr(self, 'plt_peaks'):
            idx = np.array([np.abs((self.data.spectrum.x-freq)).argmin() for freq in self.data.peakfinder_properties['frequency']])

            self.plt_peaks.setData(
                x = self.data.spectrum.x[idx] + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum.y[idx])
                # y = self.data.spectrum.convolved_spec[idx])
                # x=self.data.spectrum.x[self.data.peakfinder_properties['peaks']] + 1.0e6 * self.data.lo_frequency,
                # y=self.data.spectrum.convolved_spec[self.data.peakfinder_properties['peaks']])
            
            
    def update_peaks_table(self):

        # empty the table
        self.peakModel.removeRows(0, self.peakModel.rowCount())

        if hasattr(self.data, 'peakfinder_properties') and self.data.peakfinder_properties is not None:
            for pidx, peak in enumerate(self.data.peakfinder_properties['frequency']):
                self.peakModel.insertRow(
                    self.peakModel.rowCount(),
                    [1,
                     pidx,
                     float(peak * 1.0e-6 + self.data.lo_frequency),
                     float(self.data.peakfinder_properties['peak_heights'][pidx]),
                     ]) 

    def update_fit_table(self):

        # empty the table
        self.fitModel.removeRows(0, self.fitModel.rowCount())

        if hasattr(self.data.fit_data, 'properties') \
               and self.data.fit_data.properties is not None \
               and 'frequency' in self.data.fit_data.properties:
            
            for pidx, peak in enumerate(self.data.fit_data.properties['frequency']):
                pars = self.data.fit_data.properties['parameters'][pidx]
                if pars is None:
                    pars = self.data.get_init_parameter()
                    pars.getByName('frequency').set(float(peak))  # * 1.0e-6 + self.data.lo_frequency))

                row_data = [1, pidx, pars.getByName('frequency')() * 1.0e-6 + self.data.lo_frequency] + \
                            [pars.getByName(key)() for key in ['splitting', 'tau', 'tau2',
                                                               'amplitude_i_peak1', 'amplitude_i_peak2',
                                                               'dt_i_peak1', 'dt_i_peak2',
                                                               'amplitude_q_peak1', 'amplitude_q_peak2',
                                                               'dt_q_peak1', 'dt_q_peak2']]
                # else:
                #     row_data = [1, pidx, float(peak * 1.0e-6 + self.data.lo_frequency)] + [None] * 11                                  

                self.fitModel.insertRow(
                    self.fitModel.rowCount(),
                    row_data)

    def update_line_table(self):
        
        # empty the table
        self.linModel.removeRows(0, self.linModel.rowCount())
        len_cols = self.linModel.columnCount()
        print(len_cols)
        # insert the data in the View
        if hasattr(self, 'line_data') and self.line_data is not None:
            for pidx, data in enumerate(self.line_data):
                
                row = [1, pidx] + list(data) + [None] * (len_cols - len(data) - 2)
                self.linModel.insertRow(
                    self.linModel.rowCount(), row)
                
    def update_line_plot(self):
        """
        Update the line plot with the current data.
        """
        if hasattr(self, 'line_data') and self.line_data is not None:

            # remove previous simulation
            if hasattr(self.data, 'fid_iq_lines'):
                del(self.data.fid_iq_lines)

            self.data.fid_iq_lines = {}

            for data in self.line_data:
                p =  Parameters([Parameter(name='frequency', value=float(data[1]), locked=False),  # freq
                                 Parameter(name='splitting', value=float(data[2]), locked=False),  # splitting
                                 Parameter(name='tau', value=float(data[3]), locked=False),  # tau
                                 Parameter(name='tau2', value=float(data[4]), locked=False),  # tau2
                                 Parameter(name='amplitude_i_peak1', value=float(data[5]), locked=False),  # amplitude_i_peak1
                                 Parameter(name='amplitude_i_peak2', value=float(data[6]), locked=False),  # amplitude_i_peak2
                                 Parameter(name='dt_i_peak1', value=float(data[7]), locked=False),  # dt_i_peak1
                                 Parameter(name='dt_i_peak2', value=float(data[8]), locked=False),  # dt_i_peak2
                                 Parameter(name='amplitude_q_peak1', value=float(data[9]), locked=False),  # amplitude_q_peak1
                                 Parameter(name='amplitude_q_peak2', value=float(data[10]), locked=False),  # amplitude_q_peak2
                                 Parameter(name='dt_q_peak1', value=float(data[11]), locked=False),  # dt_q_peak1
                                 Parameter(name='dt_q_peak2', value=float(data[12]), locked=False)])  # dt_q_peak2
                
                fname = data[13]
                tag = data[14]

                # plot only the lines that belong to the current measurement
                # if self.data.filename != fname:
                #     continue

                if tag not in self.data.fid_iq_lines.keys():
                    self.data.fid_iq_lines[tag] = spectrum.IQSpectrum(
                        self.data.fid_iq.t,
                        (np.zeros_like(self.data.fid_iq.t),
                         np.zeros_like(self.data.fid_iq.t))
                    )

                time_window = (self.data.fid_iq.t > self.data.tstart * 1.0e-6) & (self.data.fid_iq.t < self.data.tstop * 1.0e-6)
            
                yi, yq = self.data.simulate_fid_iq(
                    self.data.fid_iq.t[time_window],
                    np.ones_like(self.data.fid_iq.t[time_window]),
                    p)

                self.data.fid_iq_lines[tag].i[time_window] += yi
                self.data.fid_iq_lines[tag].q[time_window] += yq

            self.data.calculate_spectrum_lines()    

            
                
    def export_peaks(self):
        """
        Export the peaks to a file.
        """
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Peaks", "peaks.dat",
            filter="Peaks files (*.dat);;All files (*)",
            )

        with open(filename, 'w') as f:
            for pidx, peak in enumerate(self.data.spectrum.properties['frequency']):
                for key in self.data.spectrum.properties.keys():
                    f.write(f"{self.data.spectrum.properties[key][pidx]:.6f} ")
                f.write("\n")                       

                # self.data.spectrum.export_peaks(filename)

    def export_lin_file(self):
        """
        Export lines to a lin-file (spfit).
        """    
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export lin-file (spfit)", "lin-file.lin",
            filter="Peaks files (*.lin);;All files (*)",
            )

        with open(filename, 'w') as f:
            for pidx, peak in enumerate(self.line_data):
                qn_up = peak[15]
                qn_low = peak[16]
                if qn_up is None:
                    qn_up = ""
                else:                    
                    qn_up = "".join(
                        ["%3d" % int(qn_up[i:(i+2)]) if qn_up[i:(i+2)].strip() != "" else "" for i in range(0, len(qn_up), 2)])
                if qn_low is None:
                    qn_low = ""
                else:
                    qn_low = "".join(
                        ["%3d" % int(qn_low[i:(i+2)]) if qn_low[i:(i+2)].strip() != "" else "" for i in range(0, len(qn_low), 2)])
                    
                tag = peak[14]
                if tag is None:
                    tag = ""
                line = "%-36s" % (qn_up + qn_low)
                line += "%16.4lf" % float(peak[0])  # frequency
                line += " 0.02"  # uncertainty
                line += " 1.0"  # intensity
                line += " %16.4lf" % (float(peak[1]) * 1.0e-6)  # if frequency
                line += " %s" % tag
                
                f.write(line + "\n")
                


    def show_peaks(self):
        """
        Show the peaks in the spectrum.
        """
        if self.cB_ShowPeaks.isChecked():
            if hasattr(self, 'plt_peaks'):
                self.plt_peaks.show()
        #    else:
        #        self.plt_peaks = self.FID.plot(
        #            self.data.spectrum.x[self.data.spectrum.peaks] + 1.0e6 * self.data.lo_frequency,
        #            self.data.spectrum.convolved_spec[self.data.spectrum.peaks],
        #            pen=None, #(10,10),
        #            symbol='o') #, connect=None)
                        
        else:
            if hasattr(self, 'plt_peaks'):
                self.plt_peaks.hide()
        #    else:
        #        self.plt_peaks = self.FID.plot(pen=None, symbol='o')


    def show_info(self):
        self.lE_filename.setText(self.data.filename)
        if hasattr(self.data, 'num_averages'):
            self.lE_NumAverages.setText(str(self.data.num_averages))
        else:
            self.lE_NumAverages.setText("1")

    def set_num_averages(self):
        """
        Set the number of averages for the selected measurement.
        """
        num_avg = int(self.lE_NumAverages.text())
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            parentIndex = selected_indexes[0]

        mindex = self.tv_model.getUppermostParentBelowRoot(parentIndex)
        self.measurement[mindex.row()].num_averages = num_avg

    def open_file(self, title='Select File', filter="All files (*)"):
        """
        Select a file with FileDialog and returns filename.
         :returns: filepath
        """
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, title,
                filter=filter,
            )

        return filename

    def load_measurement(self):
        """
        Load a measurement from a file.
        """
        filename = self.open_file(
            title='Select Measurement File',
            filter="4 Phases (*_0deg*.npy);;All files (*)",
            )
        filename = filename.replace('_0deg', '_%%phasedeg')

        self.measurement.append(Measurement())
        self.data = self.measurement[-1]

        self.data.load_fid(filename, phases=(0, 90, 180, 270))
 
        # determine if there is an integer followed by 'deg' in the filename!
        # and get the integer number and its position
        
        self.data.calculate_spectrum()
        self.plot_fid(phases=self.data.fids.keys())
        self.plot_fid_iq()
        self.cB_SelectViewerObject.setCurrentIndex(0)
        # self.data.plot_spectrum(pwidget=self.FID)

        new_row = [0, 1, 2, self.measurement[-1].filename]
        # self.model.insertRow(self.model.rowCount(), new_row)
        # self.add_new_item()
        self.add_item_below_last_child(name=filename)

    def load_catalog(self):
        """
        Load a catalog from a file.
        """
        filename = self.open_file(
            title='Select Measurement File',
            filter='spcat-file (*.cat);;All files (*)',
            )
        
        # dname = os.path.dirname(filename)
        fname = os.path.basename(filename)

        self.catalogs['catalog'].append(catalog.load_predictions(filename))
        self.catalogs['filename'].append(filename)

        self.catalogs['calc_freqs'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx].calc_freq
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
        self.catalogs['transitions'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx]
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
            
        self.cB_SelectCatalog.addItem(fname)
        self.cB_SelectCatalog.setCurrentIndex(self.cB_SelectCatalog.count()-1)

        # new_row = [0, 1, 2, self.measurement[-1].filename]       
        # self.add_item_below_last_child(name=filename)

        # create stick diagram for the catalog
        self.add_stick_diagram(len(self.catalogs['transitions'])-1)


    def add_new_item(self):
        selectedIndexes = self.tV_Measurements.selectionModel().selectedIndexes()
        if selectedIndexes:
            parentIndex = selectedIndexes[0]
        else:
            parentIndex = QtCore.QModelIndex()
        self.tv_model.insertItem(parentIndex, ["New Item"])

    def add_item_below_last_child(self, name="New Item", data=None):
        rootIndex = QtCore.QModelIndex()
        if data is None:
            self.tv_model.insertDict(rootIndex,
                {"FIDs": ["0°", "90°", "180°", "270°"],
                 "IQ-FID": ["I", "Q"],
                 "Spectrum": ["Default"]
                },
                name)
        else:
            self.tv_model.insertDict(rootIndex, data, name)

    def save_spectrum(self):
        """
        Save the spectrum to a file.
        """
        default_filename = self.data.filename.replace('.npy', '_spec.dat')

        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Spectrum",default_filename,
            filter="Spectrum files (*_spec.dat);;All files (*)",
            )
        s = spectrum.Spectrum(
            self.data.spectrum.x * 1.0e-6 + self.data.lo_frequency,
            self.data.spectrum.y)

        if filename:
            # self.data.spectrum.save(filename)
            s.save(filename)

    def create_menu(self):
        """
        Creates the menu for the main widget
        """
        ActOpen = QtGui.QAction("&Load Measurement (4 phases)", self)
        #ActLoad.setShortcut("Ctrl+L")
        ActOpen.setShortcuts(QtGui.QKeySequence.Open)
        ActOpen.setStatusTip("Load Measurement")
        ActOpen.triggered.connect(self.load_measurement)

        ActSave = QtGui.QAction("&Save Spectrum", self)
        #ActSave.setShortcut("Ctrl+L")
        ActSave.setShortcuts(QtGui.QKeySequence.Open)
        ActSave.setStatusTip("Save Spectrum")
        ActSave.triggered.connect(self.save_spectrum)

        CatOpen = QtGui.QAction("&Load Catalog", self)
        #ActLoad.setShortcut("Ctrl+L")
        # CatOpen.setShortcuts(QtGui.QKeySequence.Open)
        CatOpen.setStatusTip("Load Catalog")
        CatOpen.triggered.connect(self.load_catalog)

        AnaOpen = QtGui.QAction("&Load Analysis", self)
        AnaOpen.setStatusTip("Load Analysis")
        AnaOpen.triggered.connect(self.open_line_table_data)

        AnaSave = QtGui.QAction("&Save Analysis", self)
        AnaSave.setStatusTip("Save Analysis")
        AnaSave.triggered.connect(self.save_line_table_data)

        Assign = QtGui.QAction("&Assign Transitions", self)
        Assign.setStatusTip("Assign Transitions")
        Assign.triggered.connect(self.assign_transitions)

        ExportLin = QtGui.QAction("&Export Lines to lin-file", self)
        ExportLin.setStatusTip("Export Lines to lin-file")
        ExportLin.triggered.connect(self.export_lin_file)
        
        mainMenu = self.menuBar()
        fileMenu = mainMenu.addMenu('&File')
        fileMenu.addAction(ActOpen)
        fileMenu.addAction(ActSave)
        fileMenu.addAction(CatOpen)
        fileMenu.addAction(AnaOpen)
        fileMenu.addAction(AnaSave)
        
        AssMenue = mainMenu.addMenu('&Assign')
        AssMenue.addAction(Assign)
        AssMenue.addAction(ExportLin)


    def calculate_spectrum(self):

        self.data.tstart = float(self.dSB_StartTime.value())
        self.data.tstop = float(self.dSB_StopTime.value())
        self.data.raise_time = float(self.dSB_RaiseTime.value())
        self.data.fall_time = float(self.dSB_FallTime.value())

        self.data.lo_frequency = float(self.dSB_LOFrequency.value())
        self.data.window_function = self.cB_WindowFunction.currentText()
        self.data.tau = float(self.dSB_Tau.value())

        print("LO Frequency: ", self.data.lo_frequency, type(self.data.lo_frequency))

        self.data.calculate_spectrum()
        # self.data.plot_spectrum(pwidget=self.FID)
        self.plt_spectrum.setData(
            x=self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
            y=self.data.spectrum.y,
            connect='finite')
        # self.plt.update()

        self.data.calculate_spectrum_sim()
        self.plot_spectrum_sim()
        self.data.calculate_spectrum_lines()
        self.plot_spectrum_lines()
        self.plot_residual()
        if self.cB_CatalogCutoutLines.isChecked():
            self.update_stick_diagram()

    def show_spectrum(self):
        self.FID.setLabel('bottom', 'Frequency', 'Hz')
        self.FID.setLabel('left', 'Intensity', 'V')
        for p in self.plt_fids.values():
            p.hide()
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()

        self.plt_spectrum.show()
        self.plt_spectrum_sim.show()
        for plot in self.plt_lines.values():
            plot.show()
            print("Show Lines")

        self.plt_residual.show()

        cutout_lines = self.cB_CatalogCutoutLines.isChecked()
        cutout_width = self.dSB_CatalogCutoutWidth.value() * 1.0e6

        self.plt_spectrum.setData(
            x=self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
            y=self.data.spectrum.y)

        

    def show_fids(self):

        self.FID.setLabel('bottom', 'Time', 's')
        self.FID.setLabel('left', 'Intensity', 'V')
        
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()
        self.plt_spectrum.hide()
        self.plt_spectrum_sim.hide()
        self.plt_peaks.hide()

        for plot in self.plt_lines.values():
            plot.hide()
        self.plt_residual.hide()

        for p in self.plt_fids.values():
            p.show()

        # self.data.plot_fid_iq(pwidget=self.FID)

    def show_fid_iq(self):

        self.FID.setLabel('bottom', 'Time', 's')
        self.FID.setLabel('left', 'Intensity', 'V')
        for p in self.plt_fids.values():
            p.hide()
        self.plt_spectrum.hide()
        self.plt_peaks.hide()
        self.plt_spectrum_sim.hide()

        for plot in self.plt_lines.values():
            plot.hide()
        self.plt_residual.hide()

        self.plt_iq_i.show()
        self.plt_iq_q.show()

    def plot_spectrum(self):
        """
        """
        if hasattr(self.data, 'spectrum') is True:
            
            self.plt_spectrum.setData(
                x=self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
                y=self.data.spectrum.y)
        # self.plt.update()
        #self.plt_spectrum = self.FID.plot(
        #    self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
        #    self.data.spectrum.y)
        
    def plot_spectrum_sim(self):
        if hasattr(self.data, 'spectrum_sim') is True:
            self.plt_spectrum_sim.setData(
            # self.plt_spectrum_sim = self.FID.plot(
                x = self.data.spectrum_sim.x + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum_sim.y)
            # , pen='r')
            # self.plt_spectrum_sim.show()

    def plot_spectrum_lines(self):
        """
        Plot the fitted lines in the spectrum.
        """

        # number of tags found
        try:
            num_tags = len(self.data.spectrum_lines)
            print("Number of tags: ", num_tags)
        except Exception:
            print("No tags found.")
            num_tags = 0

        # plot the simulated spectrum of the fitted / assigned lines
        # if len(self.line_data) == 0:
        if num_tags == 0:
            return
        
        for idx, tag in enumerate(self.data.spectrum_lines.keys()):
            if tag in self.plt_lines:
                self.plt_lines[tag].setData(
                    x = self.data.spectrum_lines[tag].x + 1.0e6 * self.data.lo_frequency,
                    y = self.data.spectrum_lines[tag].y
                )
                self.plt_lines[tag].show()
            else:
                self.plt_lines[tag] = self.FID.plot(
                    x = self.data.spectrum_lines[tag].x + 1.0e6 * self.data.lo_frequency,
                    y = self.data.spectrum_lines[tag].y,
                    pen=(idx, num_tags))

    def plot_residual(self):
        """
        Plot the residual of the spectrum.
        """

        if hasattr(self.data, 'spectrum') and hasattr(self.data, 'residual'):
            self.plt_residual.setData(
                x=self.data.residual.x + 1.0e6 * self.data.lo_frequency,
                y=-self.data.residual.y,
                pen=0.5)
                
    def plot_peaks(self):
        """
        Plot the peaks in the spectrum.
        """
        try:
            if (hasattr(self.data, 'spectrum')
                and hasattr(self.data.spectrum, 'peaks')
                 and hasattr(self.data.spectrum, 'convolved_spec')):
                self.plt_peaks = self.FID.plot(
                    self.data.spectrum.x[self.data.spectrum.peaks] + 1.0e6 * self.data.lo_frequency,
                    self.data.spectrum.convolved_spec[self.data.spectrum.peaks],
                    pen=None, #(10,10),
                    symbol='o')
        except AttributeError:
            self.plt_peaks = self.FID.plot(pen=None, symbol='o')

    def plot_fid(self, phases=None):
        """
        Plot the FID.
        """
        i = 1
        print("Phases: ", phases)
        if phases is None:
            return

        for phase in phases:
            if phase not in self.plt_fids.keys():
                self.plt_fids[phase] = self.FID.plot(
                    self.data.fids[phase].x,
                    self.data.fids[phase].y,
                    pen=(i,len(phases)))
            else:
                self.plt_fids[phase].setData(
                    x=self.data.fids[phase].x,
                    y=self.data.fids[phase].y)
                self.plt_fids[phase].setPen((i,len(phases)))
            i += 1
        # remove phases that are not in the data
        for phase in self.plt_fids.keys():
            if phase not in phases:
                self.FID.remove(self.plt_fids[phase])
                del(self.plt_fids[phase])


    def plot_fid_iq(self):
        """
        Plot the FID.
        """
        if not hasattr(self.data, 'fid_iq'):
            return
         
        self.plt_iq_i.setData(
            x=self.data.fid_iq.t,
            y=self.data.fid_iq.i)
        self.plt_iq_i.setPen((1,5))
        self.plt_iq_i.hide()

        self.plt_iq_q.setData(
            x=self.data.fid_iq.t,
            y=self.data.fid_iq.q,
            )
        self.plt_iq_q.setPen((2,5))
        self.plt_iq_q.hide()

        
    def select_viewer_object(self):
        """
        Select the object to be viewed in the plotwidget.
        """
        if self.cB_SelectViewerObject.currentText() == "Single FIDs":
            self.show_fids()
        elif self.cB_SelectViewerObject.currentText() == "IQ - FID":
            self.show_fid_iq()
        elif self.cB_SelectViewerObject.currentText() == "Spectrum":
            self.show_spectrum()
            self.show_peaks()

    # Catalog Model / Treatment
    def update_catalog_table(self):

        # empty the table
        idx = self.cB_SelectCatalog.currentIndex()
        if idx >= 0:
            self.catModel.removeRows(0, self.catModel.rowCount())

            # for pidx, peak in enumerate(self.catalogs['calc_freqs'][idx]):
            for pidx, trans in enumerate(self.catalogs['transitions'][idx]):
                self.catModel.insertRow(
                    self.catModel.rowCount(),
                    [1, pidx,
                     float(trans.calc_freq),
                     np.log10(float(trans.intensity)),
                     trans.qn_up.cat_str(),
                     trans.qn_low.cat_str(),
                     ])
                
    def add_stick_diagram(self, idx):
        """
        Add a stick diagram to the plot.
        """
        freqs = np.array([float(trans.calc_freq) * 1.0e6 for trans in self.catalogs['transitions'][idx]])
        intensities = np.array([float(trans.intensity) for trans in self.catalogs['transitions'][idx]])

        print("Number of transitions: ", len(freqs), len(intensities))

        # Use pairs so each transition is drawn as an independent stick.

        #bars = pg.BarGraphItem(x=freqs, height=intensities * 1.0e9, width = 1000.0, pen='r', brush='b')
        #self.plt_catalogs[idx] = bars
        #self.FID.addItem(bars)
        x = np.zeros(2 * len(freqs))
        y = np.zeros(2 * len(freqs))
        x[0::2] = freqs
        x[1::2] = freqs
        # y[0::2] = 0
        y[1::2] = intensities

        try:
            scale = self.expSB_CatalogScale.value()
        except Exception as e:
            print(e)
            scale = 1.0

        self.plt_catalogs[idx] = self.FID.plot(x=x, y=y*scale, connect='pairs', pen=(idx, len(self.catalogs['transitions'])))

    def update_stick_diagram(self):
        """
        Update the stick diagram in the plot.
        """

        idx = self.cB_SelectCatalog.currentIndex()
        if idx < 0:
            return

        freq_from = self.dSB_CatalogFreqFrom.value()
        freq_to = self.dSB_CatalogFreqTo.value()
        min_intensity = 10**self.dSB_CatalogMinIntensity.value()

        freqs = np.array([float(trans.calc_freq) * 1.0e6
                          for trans in self.catalogs['transitions'][idx]
                          if trans.calc_freq > freq_from
                            and trans.calc_freq < freq_to
                            and trans.intensity > min_intensity])
        
        intensities = np.array([float(trans.intensity)
                                for trans in self.catalogs['transitions'][idx]
                                if trans.calc_freq > freq_from
                                  and trans.calc_freq < freq_to
                                  and trans.intensity > min_intensity])

        print("Number of transitions: ", len(freqs), len(intensities))

        # self.plt_catalogs[idx].setOpts(x=freqs, height=intensities)

        x = np.zeros(2 * len(freqs))
        y = np.zeros(2 * len(freqs))
        x[0::2] = freqs
        x[1::2] = freqs
        # y[0::2] = 0
        y[1::2] = intensities

        try:
            scale = self.expSB_CatalogScale.value()
        except:
            scale = 1.0

        if idx not in self.plt_catalogs:
            self.add_stick_diagram(idx)

        self.plt_catalogs[idx].setData(x=x, y=y*scale, connect='pairs')
        
        # cutout catalog lines from spectrum
        cutout_lines = self.cB_CatalogCutoutLines.isChecked()
        cutout_width = self.dSB_CatalogCutoutWidth.value() * 1.0e6

        if cutout_lines is False:
            return

        self.data.connection_spec = np.ones(len(self.data.spectrum.x), dtype=int)
        for f in freqs:
            idx1 = np.abs(self.data.spectrum.x + 1.0e6 * self.data.lo_frequency - f + 0.5*cutout_width).argmin()
            idx2 = np.abs(self.data.spectrum.x + 1.0e6 * self.data.lo_frequency - f - 0.5*cutout_width).argmin()
            if cutout_lines is True:
                self.data.connection_spec[idx1:idx2] = 0
            else:
                self.data.connection_spec[idx1:idx2] = 1

        spectrum_y = self.data.spectrum.y.copy()
        spectrum_y[self.data.connection_spec == 0] = np.nan
        self.plt_spectrum.setData(x=self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
                                  y=spectrum_y,
                                  connect='finite')

       
    def fit_peaks(self):
        """
        Fit the peaks in the spectrum.
        """
        # self.data.fit_peaks()
        # set the initial parameters
        self.data.default_parameters = {
            'frequency': 0.0,
            'frequency_locked': self.cB_fixFrequency.isChecked(), 
            'splitting': self.dSB_Splitting.value() * 1.0e6,
            'splitting_locked': self.cB_fix_Splitting.isChecked(),
            'tau': self.dSB_tau.value(),
            'tau_locked': self.cB_fixTau.isChecked(),
            'tau2': self.dSB_tau2.value(),
            'tau2_locked': self.cB_fixTau2.isChecked(),
            'amplitude_i_peak1': self.dSB_AmplitudePeak1_i.value(),
            'amplitude_i_peak1_locked': self.cB_fixAmplitudePeak1_i.isChecked(),
            'amplitude_i_peak2': self.dSB_AmplitudePeak2_i.value(),
            'amplitude_i_peak2_locked': self.cB_fixAmplitudePeak2_i.isChecked(),
            'dt_i_peak1': self.dSB_dtPeak1_i.value(),
            'dt_i_peak1_locked': self.cB_fix_dtPeak1_i.isChecked(),
            'dt_i_peak2': self.dSB_dtPeak2_i.value(),
            'dt_i_peak2_locked': self.cB_fix_dtPeak2_i.isChecked(),
            'amplitude_q_peak1': self.dSB_AmplitudePeak1_q.value(),
            'amplitude_q_peak1_locked': self.cB_fixAmplitudePeak1_q.isChecked(),
            'amplitude_q_peak2': self.dSB_AmplitudePeak2_q.value(),
            'amplitude_q_peak2_locked': self.cB_fixAmplitudePeak2_q.isChecked(),
            'dt_q_peak1': self.dSB_dtPeak1_q.value(),
            'dt_q_peak1_locked': self.cB_fix_dtPeak1_q.isChecked(),
            'dt_q_peak2': self.dSB_dtPeak2_q.value(),
            'dt_q_peak2_locked': self.cB_fix_dtPeak2_q.isChecked(),
            }

        fitResidual = self.cB_fitResidual.isChecked()
        self.data.fit_peaks(fitResidual=fitResidual)
        try:
            self.plot_spectrum_sim()
        except Exception as e:
            print(e)

    def fit_multi_peaks(self):
        """
        Fit the peaks in the spectrum.
        """
        self.data.default_parameters = {
            'frequency': 0.0,  # will be replaced during the fit
            'frequency_locked': self.cB_fixFrequency.isChecked(),
            'splitting': self.dSB_Splitting.value() * 1.0e6,
            'splitting_locked': self.cB_fix_Splitting.isChecked(),
            'tau': self.dSB_tau.value(),
            'tau_locked': self.cB_fixTau.isChecked(),
            'tau2': self.dSB_tau2.value(),
            'tau2_locked': self.cB_fixTau2.isChecked(),
            'amplitude_i_peak1': self.dSB_AmplitudePeak1_i.value(),
            'amplitude_i_peak1_locked': self.cB_fixAmplitudePeak1_i.isChecked(),
            'amplitude_i_peak2': self.dSB_AmplitudePeak2_i.value(),
            'amplitude_i_peak2_locked': self.cB_fixAmplitudePeak2_i.isChecked(),
            'dt_i_peak1': self.dSB_dtPeak1_i.value(),
            'dt_i_peak1_locked': self.cB_fix_dtPeak1_i.isChecked(),
            'dt_i_peak2': self.dSB_dtPeak2_i.value(),
            'dt_i_peak2_locked': self.cB_fix_dtPeak2_i.isChecked(),
            'amplitude_q_peak1': self.dSB_AmplitudePeak1_q.value(),
            'amplitude_q_peak1_locked': self.cB_fixAmplitudePeak1_q.isChecked(),
            'amplitude_q_peak2': self.dSB_AmplitudePeak2_q.value(),
            'amplitude_q_peak2_locked': self.cB_fixAmplitudePeak2_q.isChecked(),
            'dt_q_peak1': self.dSB_dtPeak1_q.value(),
            'dt_q_peak1_locked': self.cB_fix_dtPeak1_q.isChecked(),
            'dt_q_peak2': self.dSB_dtPeak2_q.value(),
            'dt_q_peak2_locked': self.cB_fix_dtPeak2_q.isChecked(),
            }


        fitResidual = self.cB_fitResidual.isChecked()
        # self.data.fit_peaks()
        self.data.fit_multi_peaks(fitResidual=fitResidual)
        try:
            self.plot_spectrum_sim()
        except Exception as e:
            print(e)

    def copy_fit_to_analysis(self):
        """
        Copy fitted peaks to the analysis/line - view.
        """
        # self.line_data = []
        for pidx, pars in enumerate(self.data.fit_data.properties['parameters']):
            properties = {param.name: param.value for param in pars.params}

            fname = self.data.filename

            # make sure that all properties are present
            for prop in ['frequency', 'splitting', 'tau', 'tau2',
                         'amplitude_i_peak1', 'amplitude_i_peak2',
                         'dt_i_peak1', 'dt_i_peak2',
                         'amplitude_q_peak1', 'amplitude_q_peak2',
                         'dt_q_peak1', 'dt_q_peak2']:
                if prop not in properties.keys():
                    properties[prop] = None

            # check intensities of both sidebands to derive the transition frequency
            idx1 = np.abs(self.data.spectrum.x - properties['frequency']).argmin()
            idx2 = np.abs(self.data.spectrum.x + properties['frequency']).argmin()
            if self.data.spectrum.y[idx1] > self.data.spectrum.y[idx2]:
                properties['trans_frequency'] = self.data.lo_frequency + 1.0e-6 * properties['frequency']
            else:
                properties['trans_frequency'] = self.data.lo_frequency - 1.0e-6 * properties['frequency']

           
            self.line_data.append([float(properties['trans_frequency']),  # frequency of the line in MHz"
                                   float(properties['frequency']),  # frequency of the peak in MHz (IF)
                                   float(properties['splitting']),
                                   float(properties['tau']),
                                   float(properties['tau2']),
                                   float(properties['amplitude_i_peak1']),
                                   float(properties['amplitude_i_peak2']),
                                   float(properties['dt_i_peak1']),
                                   float(properties['dt_i_peak2']),
                                   float(properties['amplitude_q_peak1']),
                                   float(properties['amplitude_q_peak2']),
                                   float(properties['dt_q_peak1']),
                                   float(properties['dt_q_peak2']),
                                   fname,
                                   None,  # "Tag",
                                   None,  # "QN-Up",
                                   None,  # "QN-Low"
                                      ])

        self.update_line_table()
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()
        # remove lines from fit table.
        self.data.fit_data.properties = {}
        self.update_fit_table()

    def save_line_table_data(self):
        """
        Save the line table data to a file.
        """
        
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Line Table", "fid_line_analysis.dat",
            filter="Line files (*.dat);;All files (*)",
            )

        with open(filename, 'w') as f:
            for pidx, line in enumerate(self.line_data):
                for prop in line:
                    if prop is not None:
                        f.write(f"{prop} ")
                    else:
                        f.write("None ")
                    
                f.write("\n")

    def open_line_table_data(self):
        """
        Open a line table data file.
        """
        filename = self.open_file(
            title='Select Line Table File',
            filter='Line files (*.dat);;All files (*)',
            )

        with open(filename, 'r') as f:
            self.line_data = []
            for line in f:
                data = []
                for val in line.split():
                    if val == 'None':
                        data.append(None)
                    else:
                        try:
                            if '.' in val:
                                data.append(float(val))
                            else:
                                data.append(int(val))
                        except:
                            data.append(val)
                while len(data) < 17:
                    data.append(None)

                # parse quantum numbers
                
                if data[15] is not None:
                    qns = data[15:]    
                    num_qns = len(qns) // 2
                    qn_up = ''.join(["%2d" % qn for qn in qns[:num_qns]])
                    qn_low = ''.join(["%2d" % qn for qn in qns[num_qns:]])
                    data = data[:15] + [qn_up, qn_low]
                
                self.line_data.append(data)
            self.line_data = sorted(self.line_data)


        self.update_line_table()
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()


class CustomTableModel(QtCore.QAbstractTableModel):

    def __init__(self, data, headers, parent=None):
        super().__init__(parent)
        self._data = data
        self._headers = headers
        
    def data(self, index, role=QtCore.Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == QtCore.Qt.DisplayRole:
            return self._data[index.row()][index.column()]
        return None

    def rowCount(self, parent=QtCore.QModelIndex()):
        return len(self._data)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return len(self._data[0]) if self._data else 0

    def headerData(self, section, orientation, role):
        if role == QtCore.Qt.DisplayRole:
            if orientation == QtCore.Qt.Horizontal:
                return self._headers[section]
            if orientation == QtCore.Qt.Vertical:
                return section + 1
        return None

    def insertRow(self, position, row_data, parent=QtCore.QModelIndex()):
        self.beginInsertRows(parent, position, position)
        self._data.insert(position, row_data)
        self.endInsertRows()
        return True

class TableModel(QtCore.QAbstractTableModel):
    """
    General class to handle data in a table.
    """
    def __init__(self, data=None, header=None, checkableColumns=None):
        super(TableModel, self).__init__()
        self._items = [] if data == None else data
        self._header = header
        self._columns_floats = []
        self._columns_float_format = []
        
        if checkableColumns is None:
            checkableColumns = []
        elif isinstance(checkableColumns, int):
            checkableColumns = [checkableColumns]
        self.checkableColumns = set(checkableColumns)
    
    def setColumnFloat(self, column, format='{:.2f}'):
        self._columns_floats.append(column)
        self._columns_float_format.append(format)

    def setColumnCheckable(self, column, checkable=True):
        if checkable:
            self.checkableColumns.add(column)
        else:
            self.checkableColumns.discard(column)
        self.dataChanged.emit(
            self.index(0, column), self.index(self.rowCount() - 1, column))

    def rowCount(self, parent = QtCore.QModelIndex):
        return len(self._items)

    def columnCount(self, parent = QtCore.QModelIndex):
        return len(self._header)

    def flags(self, index):
        flags = QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsDropEnabled
        if index.column() in self.checkableColumns:
            # only this flag is required
            flags |= QtCore.Qt.ItemIsUserCheckable
        return flags

    def headerData(self, section, orientation, role):
        if role == QtCore.Qt.DisplayRole:
            if orientation == QtCore.Qt.Horizontal:
                return self._header[section]
            if orientation == QtCore.Qt.Vertical:
                return section + 1
        return None

    def data(self, index, role = QtCore.Qt.DisplayRole):
        if not index.isValid():
           return None
        if (role == QtCore.Qt.CheckStateRole and 
            index.column() in self.checkableColumns):
                value = self._items[index.row()][index.column()]
                return QtCore.Qt.Checked if value else QtCore.Qt.Unchecked
        elif (index.column() not in self.checkableColumns and 
            role in (QtCore.Qt.DisplayRole, QtCore.Qt.EditRole)):
                if (index.column() in self._columns_floats):
                    return self._columns_float_format[self._columns_floats.index(index.column())].format(
                        self._items[index.row()][index.column()])
                else:
                    return self._items[index.row()][index.column()]
        else:
            return None

    def setData(self, index, value, role = QtCore.Qt.EditRole):
        if (role == QtCore.Qt.CheckStateRole and 
            index.column() in self.checkableColumns):
                self._items[index.row()][index.column()] = bool(value)
                self.dataChanged.emit(index, index)
                return True
        if value is not None and role == QtCore.Qt.EditRole:
            self._items[index.row()][index.column()] = value
            self.dataChanged.emit(index, index)
            return True
        return False

    def insertRow(self, position, row_data, parent=QtCore.QModelIndex()):
        self.beginInsertRows(parent, position, position)
        self._items.insert(position, row_data)
        self.endInsertRows()
        return True

    def removeRow(self, position, parent=QtCore.QModelIndex()):
        self.beginRemoveRows(parent, position, position)
        self._items.pop(position)
        self.endRemoveRows()
        return True

    def removeRows(self, row, count, parent=QtCore.QModelIndex()):
        self.beginRemoveRows(parent, row, row + count - 1)
        del self._items[row:row + count]
        self.endRemoveRows()
        return True    

class TreeItem:
    def __init__(self, data, parent=None):
        self.parentItem = parent
        self.itemData = data
        self.childItems = []

    def appendChild(self, item):
        self.childItems.append(item)

    def child(self, row):
        return self.childItems[row]

    def childCount(self):
        return len(self.childItems)

    def columnCount(self):
        return len(self.itemData)

    def data(self, column):
        if column < len(self.itemData):
            return self.itemData[column]
        return None

    def parent(self):
        return self.parentItem

    def row(self):
        if self.parentItem:
            return self.parentItem.childItems.index(self)
        return 0

    def removeChild(self, position):
        if 0 <= position < len(self.childItems):
            self.childItems.pop(position)
            return True
        return False

class MeasurementsModel(QtCore.QAbstractItemModel):
    """
    Class to handle measurements organized in a treeview.
    """
    def __init__(self, data, headers, parent=None):
        super().__init__(parent)
        self.rootItem = TreeItem(headers)
        self.setupModelData(data, self.rootItem)

    def columnCount(self, parent):
        if parent.isValid():
            return parent.internalPointer().columnCount()
        return self.rootItem.columnCount()

    def data(self, index, role):
        if not index.isValid():
            return None
        if role == QtCore.Qt.DisplayRole:
            item = index.internalPointer()
            return item.data(index.column())
        if role == QtCore.Qt.UserRole:
            item = index.internalPointer()
            return item.data(index.column())
        return None


    def flags(self, index):
        if not index.isValid():
            return QtCore.Qt.NoItemFlags
        return QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsDragEnabled


    def supportedDropActions(self):
        return QtCore.Qt.CopyAction | QtCore.Qt.MoveAction

    def mimeTypes(self):
        return ['application/x-qabstractitemmodeldatalist']
        # return ['text/plain']

    def mimeData(self, indexes):
        mimeData = QtCore.QMimeData()
        encodedData = QtCore.QByteArray()
        stream = QtCore.QDataStream(encodedData, QtCore.QIODevice.WriteOnly)

        for index in indexes:
            if index.isValid():
                text = self.data(index, QtCore.Qt.UserRole)
                pindex = self.getUppermostParentBelowRoot(index)
                # determine the measurement index
                mid = pindex.row()

                if index == pindex:
                    # determine the type of spectrum
                    stype = 'All'
                    idx = 0
                elif pindex == index.parent():
                    # determine the type of spectrum
                    if text == 'FIDs':
                        stype = 'FID'
                        idx = 0 # take the first item
                    elif text == 'IQ-FID':
                        stype = 'IQ'
                        idx = 0 # take the first item
                    elif text == 'Spectrum':
                        stype = 'Spectrum'
                        idx = 0 # take the first item
                else:
                    ptext = self.data(index.parent(), QtCore.Qt.UserRole)
                    if ptext == 'FIDs':
                        stype = 'FID'
                        idx = index.row()
                    elif ptext == 'IQ-FID':
                        stype = 'IQ'
                        idx = index.row()
                    elif ptext == 'Spectrum':
                        stype = 'Spectrum'
                        idx = index.row() 
                    else:
                        stype = 'Unknown'
                        idx = 0                

                stream.writeInt32(mid)  # measurement index
                stream.writeInt32(idx)  # index of the spectrum
                stream.writeQVariant(stype)  # type of the spectrum
                stream.writeQVariant(text)  # text / name

        mimeData.setData('application/x-qabstractitemmodeldatalist', encodedData)
        # mimeData.setText(text)
        return mimeData



    def headerData(self, section, orientation, role):
        if orientation == QtCore.Qt.Horizontal and role == QtCore.Qt.DisplayRole:
            return self.rootItem.data(section)
        return None

    def index(self, row, column, parent):
        if not self.hasIndex(row, column, parent):
            return QtCore.QModelIndex()
        if not parent.isValid():
            parentItem = self.rootItem
        else:
            parentItem = parent.internalPointer()
        childItem = parentItem.child(row)
        if childItem:
            return self.createIndex(row, column, childItem)
        return QtCore.QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QtCore.QModelIndex()
        childItem = index.internalPointer()
        parentItem = childItem.parent()
        if parentItem == self.rootItem:
            return QtCore.QModelIndex()
        return self.createIndex(parentItem.row(), 0, parentItem)

    def rowCount(self, parent):
        if parent.column() > 0:
            return 0
        if not parent.isValid():
            parentItem = self.rootItem
        else:
            parentItem = parent.internalPointer()
        return parentItem.childCount()

    def setupModelData(self, data, parent):
        for key, values in data.items():
            parentItem = TreeItem([key], parent)
            parent.appendChild(parentItem)
            for value in values:
                childItem = TreeItem([value], parentItem)
                parentItem.appendChild(childItem)

    def getItemData(self, index):
        if not index.isValid():
            return None
        item = index.internalPointer()
        return item.data(index.column())

    def getUppermostParentBelowRoot(self, index):
        if not index.isValid():
            return None
        current = index
        parent = self.parent(current)
        while parent.isValid():
            current = parent
            parent = self.parent(current)
        return current

    def insertItem(self, parentIndex, itemData):
        parentItem = self.rootItem if not parentIndex.isValid() else parentIndex.internalPointer()
        position = parentItem.childCount()
        self.beginInsertRows(parentIndex, position, position)
        newItem = TreeItem(itemData, parentItem)
        parentItem.appendChild(newItem)
        self.endInsertRows()

    def insertDict(self, parentIndex, data, name="New Item"):
        parentItem = self.rootItem if not parentIndex.isValid() else parentIndex.internalPointer()
        position = parentItem.childCount()
        self.beginInsertRows(parentIndex, position, position)
        # newItem = TreeItem([list(data.keys())[0]], parentItem)
        newItem = TreeItem([name], parentItem)
        parentItem.appendChild(newItem)
        self.endInsertRows()

        for key, value in data.items():
            childItem = TreeItem([key], newItem)
            newItem.appendChild(childItem)
            if isinstance(value, dict):
                self.insertDict(self.index(newItem.row(), 0, parentIndex), value)
            else:
                for val in value:
                    grandChildItem = TreeItem([val], childItem)
                    childItem.appendChild(grandChildItem)

    def removeRow(self, row, parent=QtCore.QModelIndex()):
        parentItem = self.rootItem if not parent.isValid() else parent.internalPointer()
        self.beginRemoveRows(parent, row, row)
        parentItem.removeChild(row)
        self.endRemoveRows()
        return True

if __name__ == '__main__':
    # monkey-patch the system exception hook so that it doesn't totally crash
    sys._excepthook = sys.excepthook

    def exception_hook(exctype, value, traceback):
        sys._excepthook(exctype, value, traceback)
    sys.excepthook = exception_hook

    # define GUI elements
    qApp = QtWidgets.QApplication(sys.argv)
    mainGUI = FIDViewerGUI()

    # parse arguments
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-d", "--debug", action='store_true',
        help="whether to add extra print messages to the terminal")
    parser.add_argument("-c", "--config", help="a file from which to load settings")
    args = parser.parse_args()
    if args.debug:
        log.debug("debugging was been activated")
        mainGUI.debugging = True
    if args.config and os.path.isfile(args.config):
        # mainGUI.settingsLoad(filename=args.config)
        pass

    # start GUI
    mainGUI.show()
    
    qApp.exec_()
    qApp.deleteLater()
    sys.exit()
