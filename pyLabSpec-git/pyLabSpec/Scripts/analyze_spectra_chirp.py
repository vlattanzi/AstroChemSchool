#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys, os, time
if not os.path.dirname(os.path.dirname(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))


import numpy as np
import copy
import requests
import re

from scipy import signal
from scipy import fftpack
from scipy.signal import find_peaks
from scipy.optimize import curve_fit
from scipy.optimize import least_squares
from numpy.linalg import pinv

import scipy.interpolate as interp

import pyqtgraph as pg
from matplotlib import pylab # as plt

from pyLabSpec.Spectrum import spectrum as spec
from pyLabSpec.Catalog import catalog as cat
from pyLabSpec.Fit.fit import Parameters
from pyLabSpec.Fit.fit import Parameter
from pyLabSpec.Spectrum import constants

fit_control_parameters = {'x_scale': 'jac', 'ftol': 1.0e-12, 'gtol': 1.0e-12, 'xtol': 1.0e-12, 'method': 'lm', 'jac': '2-point'}


def phase(freq, freq_start, freq_stop, pulse_duration):
    return (freq - freq_start) / (freq_stop - freq_start) * pulse_duration

def peak(t, freq, tau, freq_start, freq_stop, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau * (t + dt)) * np.sin(2.0 * np.pi * freq * (t + dt))

def peak2(t, freq, tau1, tau2, freq_start, freq_stop, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau1 * (t )-tau2 * (t )**2) * np.sin(2.0 * np.pi * freq * (t + dt))

def peak3(t, freq, tau1, tau2, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau1 * t - tau2 * t**2) * np.sin(2.0 * np.pi * (freq * t + dt))

def doublepeak(t, freq, splitting, tau, freq_start, freq_stop, amplitude1, amplitude2, dt): #pulse_duration):
    return (amplitude1 * peak(t, freq - 0.5 * splitting, tau, freq_start, freq_stop, dt) #, pulse_duration)
            + amplitude2 * peak(t, freq + 0.5 * splitting, tau, freq_start, freq_stop, dt)) #pulse_duration))

#def doublepeak2(t, freq, splitting, tau1, tau2, freq_start, freq_stop, amplitude1, amplitude2, dt1, dt2): #pulse_duration):
#    return (amplitude1 * peak2(t, freq - 0.5 * splitting, tau1, tau2, freq_start, freq_stop, dt1) #, pulse_duration)
#            + amplitude2 * peak2(t, freq + 0.5 * splitting, tau1, tau2, freq_start, freq_stop, dt2)) #pulse_duration))
def doublepeak2(t, freq, splitting, tau1, tau2, amplitude1, amplitude2, dt1, dt2): #pulse_duration):
    return (amplitude1 * peak3(t, freq - 0.5 * splitting, tau1, tau2, dt1) #, pulse_duration)
            + amplitude2 * peak3(t, freq + 0.5 * splitting, tau1, tau2, dt2)) #pulse_duration))

def line(p0, t, window=1.0):
    """
    Calculate a line in the time domain.
    """
    freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2 = p0
    return window * doublepeak2(t, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2)

def slope(x, a, b):
    return a * x + b

def fit(function, parameters, y, x=None, output = 'raw'):
    """
    Fits x,y data points to the function using parameters.

    :param function: Function which is used in the fit
    :type function: method
    :param parameters: list of parameters
    :type parameters: list of type Parameter
    :param y: y-datapoints
    :type y: list of float
    :param x: x-datapoints
    :type x: list of float
    :param output: Controls wether only the output is return as retrieved from
                   the optimize-package (raw) or only the parameters including
                   errrors (param) are returned.
    :type output: str
    :returns: fit result from leastsq
    """
    def f(params):
        i = 0
        for p in parameters:
            if p.locked == False:
                p.set(params[i])
                i += 1
        return y - function(x)

    if x is None:
        y = np.array(y)
        x = np.arange(y.shape[0])
    p = [param() for param in parameters if param.locked == False]


    res= least_squares(f, p,
                       x_scale=fit_control_parameters['x_scale'],
                       ftol=fit_control_parameters['ftol'],
                       gtol=fit_control_parameters['gtol'],
                       xtol=fit_control_parameters['xtol'],
                       method=fit_control_parameters['method'],
                       jac=fit_control_parameters['jac'],
                       )

    if output == 'raw':
        return res

    pfinal = res['x']

    try:
        jT = res['jac'].transpose()
        j = res['jac']
        covar = np.linalg.inv(np.dot(jT, j))
        try_pinv = False
    except Exception as e:
        print("Error while calculating covariances: %s" % e)
        print("Try again with pinv!")
        try_pinv = True

    if try_pinv:
        try:
            # jT = out['jac'].transpose()
            # j = out['jac']
            covar = pinv(np.dot(jT, j))
        except Exception:
            print("Does not work either!")
            print(res)

    info = res['status']
    mesg = res['message']
    success = res['success']

    if (len(y) > len(p)) and covar is not None:
        s_sq = (f(pfinal)**2.0).sum() / float(len(y) - len(p))
        covar = covar * s_sq
    else:
        covar = np.inf
    err = []
    p = [param for param in parameters if param.locked == False]

    for i in range(len(pfinal)):
        try:
            err.append(np.sqrt(np.absolute(covar[i][i])))
            p[i].error = np.sqrt(np.absolute(covar[i][i]))
            p[i].unc = np.sqrt(np.absolute(covar[i][i]))
        except:
            err.append(0.00)
    
    return pfinal, err, res

def fit_functions(functions, parameters, y, x=None, output = 'raw'):
    """
    Fits x,y data points to multiple functions using parameters.

    :param functions: list of Functions used in the fit
    :type function: list of methods
    :param parameters: list of parameters
    :type parameters: list of type Parameter
    :param y: y-datapoints
    :type y: list of float
    :param x: x-datapoints
    :type x: list of float
    :param output: Controls wether only the output is return as retrieved from
                   the optimize-package (raw) or only the parameters including
                   errrors (param) are returned.
    :type output: str
    :returns: fit result from leastsq
    """
    def f(params):
        i = 0
        for p in parameters:
            if p.locked == False:
                p.set(params[i])
                i += 1
        
        return np.concatenate([(y[i] - functions[i](x)) for i in range(len(functions))])

    if x is None:
        y = np.array(y)
        x = np.arange(y.shape[0])
    p = [param() for param in parameters if param.locked == False]

    res= least_squares(f, p, 
                       x_scale=fit_control_parameters['x_scale'],
                       ftol=fit_control_parameters['ftol'],
                       gtol=fit_control_parameters['gtol'],
                       xtol=fit_control_parameters['xtol'],
                       method=fit_control_parameters['method'],
                       jac=fit_control_parameters['jac'],               
                       )

    if output == 'raw':
        return res

    pfinal = res['x']

    try:
        jT = res['jac'].transpose()
        j = res['jac']
        covar = np.linalg.inv(np.dot(jT, j))
        try_pinv = False
    except Exception as e:
        print("Error while calculating covariances: %s" % e)
        print("Try again with pinv!")
        try_pinv = True

    if try_pinv:
        try:
            # jT = out['jac'].transpose()
            # j = out['jac']
            covar = pinv(np.dot(jT, j))
        except Exception:
            print("Does not work either!")
            print(res)

    info = res['status']
    mesg = res['message']
    success = res['success']

    if (len(y) > len(p)) and covar is not None:
        s_sq = (f(pfinal)**2.0).sum() / float(len(y) - len(p))
        covar = covar * s_sq
    else:
        # covar = np.inf
        pass
    err = []
    p = [param for param in parameters if param.locked == False]

    for i in range(len(pfinal)):
        try:
            p_unc = np.sqrt(np.abs(covar[i,i]))
            # err.append(np.sqrt(np.absolute(covar[i][i])))
            # p[i].error = np.sqrt(np.absolute(covar[i][i]))
            # p[i].unc = np.sqrt(np.absolute(covar[i][i]))
        except Exception as e:
            print("Error while calculating uncertainties: %s" % e)
            p_unc = np.inf

        err.append(p_unc)
        p[i].unc = p_unc
    
    return pfinal, err, res

class Analysis:

    def __init__(self):
        self.peaks = []
        self.properties = {}

    def load(self, fname, wdir=''):
        """
        Load stored results from previous analysis.
        """
        filename = wdir + fname

        try:
            fin = open(filename, 'rb')
            self.properties = np.load(fin, allow_pickle=True).item()
            self.peaks = self.properties['peaks']
            fin.close()
        except FileNotFoundError:
            pass

    def save(self, fname, wdir=''):
        """
        Save the properties of the peaks that have been fitted already
        """
        filename = wdir + fname

        fout = open(filename, 'wb')
        np.save(fout, self.properties)
        fout.close()

    def get_fit_parameter(self, idx):
        """
        Get the fit parameters of a peak
        """
        fit_p = np.array(self.properties['fit_parameter'][idx])
        try:
            fit_p_unc = np.array(self.properties['fit_parameter_unc'][idx])
        except:
            fit_p_unc = np.zeros_like(fit_p)

        fit_p_locked = fit_p_unc == 0.0

        pFreq = Parameter(name='frequency', value=fit_p[0], unc=fit_p_unc[0], locked=fit_p_locked[0])
        pSplitting = Parameter(name='splitting', value=fit_p[1], unc=fit_p_unc[1], locked=fit_p_locked[1])
        pTau = Parameter(name='tau', value=fit_p[2], unc=fit_p_unc[2], locked=fit_p_locked[2])
        pTau2 = Parameter(name='tau2', value=fit_p[3], unc=fit_p_unc[3], locked=fit_p_locked[3])

        amplitude_i1 = Parameter(name='amplitude_i_peak1', value=fit_p[4], unc=fit_p_unc[4], locked=fit_p_locked[4])
        amplitude_i2 =  Parameter(name='amplitude_i_peak2', value=fit_p[5], unc=fit_p_unc[5], locked=fit_p_locked[5])
        dt_i1 = Parameter(name='dt_i_peak1', value=fit_p[6], unc=fit_p_unc[6], locked=fit_p_locked[6])
        dt_i2 = Parameter(name='dt_i_peak2', value=fit_p[7], unc=fit_p_unc[7], locked=fit_p_locked[7])
#
        amplitude_q1 = Parameter(name='amplitude_q_peak1', value=fit_p[8], unc=fit_p_unc[8], locked=fit_p_locked[8])
        amplitude_q2 =  Parameter(name='amplitude_q_peak2', value=fit_p[9], unc=fit_p_unc[9], locked=fit_p_locked[9])
        dt_q1 = Parameter(name='dt_q_peak1', value=fit_p[10], unc=fit_p_unc[10], locked=fit_p_locked[10])
        dt_q2 = Parameter(name='dt_q_peak2', value=fit_p[11], unc=fit_p_unc[11], locked=fit_p_locked[11])

        p =  Parameters([pFreq, pSplitting, pTau, pTau2,
                         amplitude_i1, amplitude_i2, dt_i1, dt_i2,
                         amplitude_q1, amplitude_q2, dt_q1, dt_q2])
        
        return p

    def create_lin_file(self, filename=None, tag=None, lo_freq=13000.0, wdir=''):
        """
        Create a lin file from the fit results
        """

        if filename is None:
            filename = wdir + filename
            fout = open(filename)

        for idx in range(len(self.properties['peaks'])):

            if self.properties['popts'][idx] is not None:
                freq_exp = self.properties['fit_parameter'][idx][0]*1.0e-6
                splitting = self.properties['fit_parameter'][idx][1]*1.0e-6
                
                trans = self.properties['transitions'][idx][0]
                if tag is not None and trans.tag != tag:
                    continue

                if (trans.calc_freq - lo_freq) > 0.0:
                    freq_exp = lo_freq + freq_exp
                else:
                    freq_exp = lo_freq - freq_exp

                # print("%16.4lf" % freq_exp, "%10.4lf" % (freq_exp - trans.calc_freq), trans)
                qn_str = "".join("%3d" % int(q) for q in trans.qn_str.split()) 

                if filename is not None:
                    fout.write("%-36s %16.4lf  0.02  %10.8lf %16.4lf  %10.4lf  %d \n"
                               % (qn_str, freq_exp, trans.intensity, trans.calc_freq, splitting, trans.tag))
                else:
                    print("%-36s %16.4lf  0.02  %10.8lf %16.4lf  %10.4lf  %d"
                          % (qn_str, freq_exp, trans.intensity, trans.calc_freq, splitting, trans.tag))
        if filename is not None:
            fout.close()


class Data:
    """
    Class to load and analyze FID data obtained with the Chirp Pulse Spectrometer connected to the Jet.
    """
    tstart = 1.2e-6
    tstop = 30.0e-6

    raise_time = 1.0e-6
    fall_time = 1.0e-6

    samplerate = 0.0

    center = 0.0
    tau = 2.0e6

    peakfinder = {'peak_height': 0.2,
                  'peak_width': 6.0,
                  'ricker_points': 45,
                  'ricker_width': 6.0
                  }

    def __init__(self):
        """
        Initialize the class
        """
        self.fids = []
        self.wdir = os.getcwd()

    def set_timings(self, tstart=1.2e-6, tstop=30.0e-6, raise_time=1.0e-6, fall_time=1.0e-6):

        self.tstart = tstart
        self.tstop = tstop
        self.raise_time = raise_time
        self.fall_time = fall_time

    def load(self, filename, wdir, min_idx=0, max_idx=10, ftype='npy', average=False):
        """
        Load FID data from a file or multiple files and average them.
        """

        self.filename = filename
        self.wdir = wdir
        
        if not '%d' in filename:
            print('Loading single file')
            self.fid_avg = spec.load_fid(self.wdir + self.filename, ftype=ftype)
            self.samplerate = 1.0 / (self.fid_avg.x[1] - self.fid_avg.x[0])

        else:
            # Load multiple files and average them
            for i in range(min_idx, max_idx):
                self.fids.append(spec.load_fid(self.wdir + self.filename % i, ftype=ftype))
                self.fids[i].name = self.filename % i
                self.fids[i].noise_scale = 1.0

            self.samplerate = 1.0 / (self.fids[i].x[1] - self.fids[i].x[0])
        
        if average is True:
            self.average(min_idx=min_idx, max_idx=max_idx)

        
        print("Samplerate :", self.samplerate)          

    def average(self, min_idx=0, max_idx=10, save=False):

        if len(self.fids) == 0:
            print('No data to average')
            return
        
        yy = np.zeros_like(self.fids[0].y)
        
        for i in range(min_idx, max_idx):
            yy += self.fids[i].y
        yy /= (i+1)

        self.fid_avg = spec.FID(self.fids[0].x, yy)
        self.fid_avg.name = self.filename.replace('%d', '%s') % 'avg'
        self.fid_avg.noise_scale = np.sqrt(1.0 / (i+1))


    def save_average(self):

        self.fid_avg.save(self.wdir + self.filename.replace('%d', '%s') % 'avg', ftype='npy')
        
    def calculate_spectrum(self, fid, limits=(8000, 18000)):

        # plt.plot(s_avg.x[(s_avg.x>tstart) & (s_avg.x<tstop)], s_avg.y[(s_avg.x>tstart) & (s_avg.x<tstop)])

        fid.tw = spec.FID(fid.x[(self.fid_avg.x>self.tstart) & (self.fid_avg.x<self.tstop)],
                          fid.y[(self.fid_avg.x>self.tstart) & (self.fid_avg.x<self.tstop)])

        if self.samplerate == 0.0:
            self.samplerate = 1.0 / (fid.tw.x[1] - fid.tw.x[0])
        print("Samplerate :", self.samplerate)

        N = len(fid.tw.x)
        N2 = int(N / 2.0)

        raise_time_points = int(self.raise_time * self.samplerate)
        fall_time_points = int(self.fall_time * self.samplerate)

        # w = np.ones(N)
        # w = signal.kaiser(N, 4)
        fid.window = np.ones(N)

        # Apply a raised cosine window to the FID
        if self.raise_time > 0.0:
            fid.window[:raise_time_points] *= 0.5 * np.cos(np.pi * (np.arange(raise_time_points)/raise_time_points + 1.0)) + 0.5
        if self.fall_time > 0.0:
            fid.window[-fall_time_points:] *= 0.5 * np.cos(np.pi * (np.arange(fall_time_points)/fall_time_points)) + 0.5

        #w[raise_time_points:] *= signal.exponential(NN, center=center, tau=tau, sym=False)

        # Add a zero padding to the FID and apply the window function
        yw = np.zeros(int(2 ** np.ceil(np.log2(N))))
        # fid.window = np.zeros_like(yw)
        fid.tw.y *= fid.window

        yw[:N] += fid.tw.y # * fid.window
        # fid.window[:N] += np.ones_like(window) * window

        xw = np.arange(int(2 ** np.ceil(np.log2(N)))) / self.samplerate

        time_step = 1.0 / self.samplerate

        # Calculate frequency and intensity (x,y) points
        x_fft = fftpack.fftfreq(len(xw), d=time_step)
        x_fft = fftpack.fftshift(x_fft)
        # y_fft = fftpack.fft(yy)
        # y_fft = fftpack.fftshift(y_fft)

        y_w_fft = fftpack.fft(yw)
        y_w_fft = fftpack.fftshift(y_w_fft)

        N2 = int(len(yw) / 2.0)

        x_data, y_data = x_fft[N2:] * 1.0e-6, np.sqrt(2.0) / N * np.sqrt(y_w_fft[N2:].real ** 2.0 + y_w_fft[N2:].imag ** 2.0)

        # store the FID with the window function and the new dimensions in fid.tw
        # fid.tw = spec.FID(xw, yw)
        
        if limits is not None:
            fid.spectrum = spec.Spectrum(x_data[(x_data > limits[0]) & (x_data < limits[1])],
                                          y_data[(x_data > limits[0]) & (x_data < limits[1])])
        else:
            fid.spectrum = spec.Spectrum(x_data, #[(x_data > 8000) & (x_data < 18000)],
                                          y_data) #[(x_data > 8000) & (x_data < 18000)])
        

    def save_spectrum(self, fid):
        fid.spectrum.save(self.wdir + #self.filename.replace('%d', '%s').replace('.npy', '_spec.dat') % 'avg',
                          fid.name.replace('.npy', '_spec.dat'),
                          ftype='xydata')


    def calculate_background_spectrum(self, fid, num_neighbors=350, num_points=20):
        """
        Calculate the background of the spectrum with poor man's approach.
        
        Calculate the average of the 'num_points' smallest values of the 'num_neighbors' neighbors.
        """
        if hasattr(fid, 'spectrum') is False:
            self.calculate_spectrum(fid)

        fid.backgr = np.array([
            np.sum(
                np.sort(fid.spectrum.y[idx-num_neighbors:idx+num_neighbors])[:num_points]
                    ) / float(num_points)
            for idx in range(len(fid.spectrum.y))
            ])
        
        fid.cal = copy.deepcopy(fid)
        fid.cal.spectrum.y *= np.average(fid.backgr) / fid.backgr
       

    def find_peaks(self, fid, printout=False, visualize=False, **kwds):
        """
        Run peak finding algorithm on the spectrum

        Parameters
        ----------
        fid : FID
            FID object containing the spectrum

        printout : bool
            If True, print out the found peaks

        visualize : bool
            If True, visualize the spectrum and the found peaks

        kwds : dict
            Additional keyword arguments to pass to the peak
            (peak_height, peak_width, ricker_points, ricker_width, etc.)
        """
        if 'peak_height' in kwds:
            self.peakfinder['peak_height'] = kwds['peak_height']
        if 'peak_width' in kwds:
            self.peakfinder['peak_width'] = kwds['peak_width']
        if 'ricker_points' in kwds:
            self.peakfinder['ricker_points'] = kwds['ricker_points']
        if 'ricker_width' in kwds:
            self.peakfinder['ricker_width'] = kwds['ricker_width']

        if visualize is True:
            try:
                plt.clear()
            except:
                plt = pg.plot()

            plt.plot(fid.spectrum.x, fid.spectrum.y)
    
        
        convolved_spec = signal.convolve(
            fid.spectrum.y,
            signal.ricker(self.peakfinder['ricker_points'],
                          self.peakfinder['ricker_width']),
            mode='same')
        
        #dspec = signal.deconvolve(yyt, # 1.0 + spectrum(xx[(xx>15015.0) & (xx<15015.3)]))
        #                            signal.ricker(15,3))
        # peaks = signal.find_peaks_cwt(s.y, np.arange(5,10), min_snr = 5) #height=0.5, width=2.0)
        fid.peaks, fid.properties = signal.find_peaks(
            convolved_spec,
            height=self.peakfinder['peak_height'] * fid.noise_scale,
            width=self.peakfinder['peak_width'])
        
        #peaks = peaks_info[0]

        if visualize is True:
            plt.plot(fid.spectrum.x[fid.peaks],
                    convolved_spec[fid.peaks],
                    pen=None, #(10,10),
                    symbol='o') #, connect=None)
            
            plt.plot(fid.spectrum.x, convolved_spec, pen=(2,10))
                 

        # Add peaks and centerfrequencies to properties
        fid.properties['peaks'] = fid.peaks
        fid.properties['frequency'] = fid.spectrum.x[fid.peaks]

        if printout is True:
            for i, peak in enumerate(fid.peaks):
                print('Peak %d: %16.4f MHz'
                       % (i, fid.spectrum.x[peak]))
                

    def line2(self, t, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1=1.0e-8, dt2=1.0e-8, window=1.0):
        """
        Calculate a line in the time domain.
        """
        print("Calc line at freq: %f" % freq)
        return window * doublepeak2(t, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2)

    def line(self, p0, t, wy, window=1.0):
        """
        Calculate a line in the time domain.
        """
        freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2 = p0
        
        # print("Calc line at freq: %f" % freq)
        return window * doublepeak2(t, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2) - wy

    def fit_line(self, t, wy, window, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1=1.0e-8, dt2=1.0e-8):
        """
        Fit a line int the time domain to the FID signal.

        Parameters
        ----------
        t : array
            Time axis of the FID signal

        wy : array
            FID signal

        freq : float
            Frequency of the line to fit

        splitting : float
            Splitting of the line (Doppler splitting in the case of the Jet)

        tau : float
            Lifetime of the line

        tau2 : float
            quadratic term of the lifetime

        amplitude1 : float
            Amplitude of the first peak

        amplitude2 : float
            Amplitude of the second peak

        dt1 : float
            Phase shift of the first line

        dt2 : float
            Phase shift of the second line

        Returns
        -------
        popt : array
            Optimal values for the parameters so that the sum of the squared residuals of
            ``f(xdata, *popt) - ydata`` is minimized.
        
        """
        
        # tmax = 30.0e-6
        freq_start = 13.0e9
        freq_stop = 17.0e9
        pulse_duration = 2.0e-6
        print("Fit line at freq: %f" % freq)

        # num_points = int(self.samplerate * self.tstop)
        # print(num_points)

        #def line(t, freq, splitting, tau, amplitude1, amplitude2, dt=1.0e-8):
        #    return w*doublepeak(t, freq, splitting, tau, freq_start, freq_stop, amplitude1, amplitude2, dt) #pulse_duration)


        #def line(t, freq, splitting, tau, amplitude1, amplitude2, dt1=1.0e-8, dt2=1.0e-8):
        #    return w*doublepeak2(t, freq, splitting, tau, freq_start, freq_stop, amplitude1, amplitude2, dt1,dt2) #pulse_duration)


        # phase = np.pi / 40.0
        #phase = ((freq - freq_start) / (freq_stop - freq_start) * pulse_duration)
        # 1.50151417e+10 8.60184215e+04 4.41613256e+04 2.27646898e+01  1.00000000e+00 9.97885426e-09
        initial_params = [freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2]

        result = least_squares(self.line,
                               initial_params,
                               method='lm',
                               #x_scale=initial_params, #'jac',
                               x_scale='jac',
                               # full_output=True,
                               args=(t, wy, window),
                               )

        # popt = result['x']
        # print(result)
        return result

    def load_properties(self, fid):
        """
        Load the properties of the peaks that have been fitted already
        """
        try:
            fin = open(self.wdir + fid.name.replace('.npy', '_lines.npy'), 'rb')
            fid.properties = np.load(fin, allow_pickle=True).item()
            fid.peaks = fid.properties['peaks']
            fin.close()
        except FileNotFoundError:
            pass

    def save_properties(self, fid):
        """
        Save the properties of the peaks that have been fitted already
        """
        fout = open(self.wdir + fid.name.replace('.npy', '_lines.npy'), 'wb')
        np.save(fout, fid.properties)
        fout.close()

    def fit_peaks(self, fid, **kwds):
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
            freq_start, freq_stop = fid.spectrum.x[0], fid.spectrum.x[-1]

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
            printout = False

        if 'save' in kwds:
            save = kwds['save']
        else:
            save = False

        if 'load' in kwds:
            load = kwds['load']
        else:
            load = False

        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(fid.peaks)


        freq = 15015.15e6
        splitting = 0.1e6    
        tau = 0.030 * 1.0e6
        tau2 = 0.001 * 1.0e6
        amplitude1 = 20.0
        amplitude2 = 20.0
        dt1 = 0.2
        dt2 = 0.2

        # check if the properties dictionary exists
        if 'popts' in fid.properties:
            pass
        else:
            fid.properties['popts'] = [None] * len(fid.peaks)
        
        if 'fitresult' in fid.properties:
            pass
        else:
            fid.properties['fitresult'] = [None] * len(fid.peaks)

        # copy the original fid to residual, which will be used to store the residual signal
        fid.residual = copy.deepcopy(fid.tw)
        # fid.wy_residual = copy.deepcopy(fid.wy)

        # create a plot window if visualize is True
        if visualize is True:
            try:
                self.plt2.clear()
            except:
                self.plt2 = pg.plot()

            # plot the original signal
            self.plt2.plot(fid.tw.x, fid.tw.y, pen=(1,10))
        
        # load the properties of the peaks that have been fitted already
        if load is True:
            try:
                fin = open(self.wdir + self.name.replace('.npy', '_lines.npy'), 'rb')
                fid.properties = np.load(fin, allow_pickle=True).item()
                fid.peaks = fid.properties['peaks']
                fin.close()

            except FileNotFoundError:
                pass
                # popts = {}

        # simulate the lines that have been stored
        for popt in fid.properties['popts']:
            # print(popt)
            if popt is None:
                continue

            y = self.line(
                    popt,
                    fid.tw.x,
                    np.zeros_like(fid.tw.y),
                    fid.window,)
                    #freq = popt[0],
                    #splitting=popt[1],
                    #tau=popt[2],
                    #tau2=popt[3],
                    #amplitude1=popt[4],
                    #amplitude2=popt[5],
                    #dt1=popt[6],
                    #dt2=popt[7])
            
            if visualize is True:
                self.plt2.plot(fid.tw.x, y, pen=(8,10))
            
            fid.residual.y -= y

            pg.QtGui.QGuiApplication.processEvents()

        # fit strongest peaks and plot the fitted signal
        for idx in np.flip(fid.properties['peak_heights'].argsort())[:max_num_lines]:

            # skip peak if it has been fitted already
            if fid.properties['popts'][idx] is not None:
                continue
            else:
                if printout is True:
                    print('Fit peak %d' % idx)

            if printout is True:
                print(idx, fid.spectrum.x[fid.peaks[idx]],
                      fid.properties['peak_heights'][idx])

            #amplitude1 = 5.0 * properties['peak_heights'][idx]
            #amplitude2 = 5.0 * properties['peak_heights'][idx]
            result = self.fit_line( 
                fid.tw.x,
                fid.tw.y,
                fid.window,
                fid.spectrum.x[fid.peaks[idx]] * 1.0e6,
                splitting,
                tau,
                tau2,
                amplitude1,
                amplitude2,
                dt1,
                dt2)
            
            #popts[idx] = fit_line(freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2)
            fid.properties['popts'][idx] = result['x'] 
            fid.properties['fitresult'][idx] = result
            
            if printout is True:
                print("  Fitted frequency: %16.6lf " % (1.0e-6 * result['x'][0]))
                print("  Fitted splitting: %16.6lf " % (1.0e-6 * result['x'][1]))
                print("  Fitted tau: %16.6lf " % result['x'][2])
                print("  Fitted amplitude: %10.6lf  %10.6lf" % (result['x'][4], result['x'][5]))
                print("  Status: ", result['message'])
                print("  Success: ", result['success'])
                print("\n")

            y = self.line(result['x'],
                          fid.tw.x,
                          np.zeros_like(fid.tw.y),
                          fid.window,
                          #freq = popt[0],
                          #splitting=popt[1],
                          #tau=popt[2],
                          #tau2=popt[3],
                          #amplitude1=popt[4],
                          #amplitude2=popt[5],
                          #dt1=popt[6],
                          #dt2=popt[7]
                          )

            fid.residual.y -= y

            if visualize is True:
                # plot the fitted line
                self.plt2.plot(fid.tw.x, y, pen=(0,10))
                pg.QtGui.QGuiApplication.processEvents()
            
                # plot the residual signal
                self.plt2.plot(fid.residual.x, fid.residual.y, pen=(3,10))


class DataIQ:
    """
    Class to load and analyze IQ-FID data obtained with the Chirp Pulse Spectrometer connected to the Jet.
    """
    tstart = 1.2e-6
    tstop = 30.0e-6

    raise_time = 1.0e-6
    fall_time = 1.0e-6

    samplerate = 0.0

    center = 0.0
    tau = 2.0e6

    peakfinder = {'peak_height': 0.2,
                  'peak_width': 6.0,
                  'ricker_points': 45,
                  'ricker_width': 6.0
                  }

    def __init__(self, lo_frequency=0.0):
        """
        Initialize the class
        """
        self.fids_i = []
        self.fids_q = []

        self.wdir = os.getcwd()
        self.set_lo_frequency(lo_frequency)

    def set_lo_frequency(self, lo_frequency=0.0):
        """
        Set the local oscillator frequency
        """
        self.lo_frequency = lo_frequency

    def set_timings(self, tstart=1.2e-6, tstop=30.0e-6, raise_time=1.0e-6, fall_time=1.0e-6):

        self.tstart = tstart
        self.tstop = tstop
        self.raise_time = raise_time
        self.fall_time = fall_time
        if hasattr(self, 'chirp_i'):
            self.chirp_i.set_timings(tstart, tstop, raise_time, fall_time)
        if hasattr(self, 'chirp_q'):
            self.chirp_q.set_timings(tstart, tstop, raise_time, fall_time)

    def load(self, filenames, wdir, min_idx=0, max_idx=10, ftype='npy', average=False):
        """
        Load FID data from a file or multiple files and average them.
        """
        chirp = {}
        self.filenames = filenames

        if len(filenames) == 4:
            for idx, filename in enumerate(filenames):

                chirp[idx] = Data()
                chirp[idx].load(filename, wdir, min_idx=min_idx, max_idx=max_idx, ftype=ftype, average=average)

            self.chirp_i = copy.deepcopy(chirp[0])
            self.chirp_q = copy.deepcopy(chirp[2])

            for idx, fid in enumerate(chirp[0].fids):
                self.chirp_i.fids[idx].y = (chirp[0].fids[idx].y - chirp[2].fids[idx].y) * 0.5
                self.chirp_q.fids[idx].y = (chirp[1].fids[idx].y - chirp[3].fids[idx].y) * 0.5

            if average is True:
                self.average(min_idx=min_idx, max_idx=max_idx)

            if hasattr(chirp[0], 'fid_avg'):
                self.chirp_i.fid_avg.y = (chirp[0].fid_avg.y - chirp[2].fid_avg.y) * 0.5
                self.chirp_q.fid_avg.y = (chirp[1].fid_avg.y - chirp[3].fid_avg.y) * 0.5

        elif len(filenames) == 2:

            self.chirp_i = Data()
            self.chirp_i.load(filenames[0], wdir, min_idx=min_idx, max_idx=max_idx, ftype=ftype, average=average)

            self.chirp_q = Data()
            self.chirp_q.load(filenames[1], wdir, min_idx=min_idx, max_idx=max_idx, ftype=ftype, average=average)

            if average is True:
                self.average(min_idx=min_idx, max_idx=max_idx)

        else:
            print("Wrong number of files")
            return
        
        print("Samplerate :", self.samplerate)          

    def average(self, min_idx=0, max_idx=10, save=False):

        self.chirp_i.average(min_idx=min_idx, max_idx=max_idx, save=save)
        self.chirp_q.average(min_idx=min_idx, max_idx=max_idx, save=save)


    def save_average(self):

        self.chirp_i.fid_avg.save(self.wdir + self.chirp_i.filename.replace('%d', '%s') % 'avg', ftype='npy')
        self.chirp_q.fid_avg.save(self.wdir + self.chirp_q.filename.replace('%d', '%s') % 'avg', ftype='npy')
        
    def calculate_spectrum(self, fid_iq, time_start=0.0, time_stop=60.0e-6,
                           zero_filling=True, window_function='Boxcar', limits=(-5000, 5000)):
        """
        Calculate the spectrum of the IQ-FID signal

        Parameters
        ----------
        fid_iq : tuple
            Tuple containing the FID signals of the I and Q channels
        time_start : float
            Start time of the spectrum
        time_stop : float
            Stop time of the spectrum
        zero_filling : bool
            If True, zero fill the spectrum
        window_function : str
            Window function to apply to the spectrum
        """
        self.iqspec = spec.IQSpectrum(fid_iq[0].x, (fid_iq[0].y, fid_iq[1].y))

        self.iqspec.calc_amplitude_spec(time_start=time_start * 1.0e-6, time_stop=time_stop * 1.0e-6,
                                        zero_filling = True,
                                        window_function=window_function)


    def save_spectrum(self, fname):
        self.iqspec.spectrum.save(self.wdir + fname, ftype='xydata')


    def get_init_parameter(self):
        """
        Get the initial parameters for the fit
        """

        pFreq = Parameter(name='frequency', value=1.40562e9, locked=False)
        pSplitting = Parameter(name='splitting', value=6.378e4, locked=False)
        pTau = Parameter(name='tau', value=6.777e4, locked=False)
        pTau2 = Parameter(name='tau2', value=-3.184e8, locked=False)

        amplitude_i1 = Parameter(name='amplitude_i_peak1', value=-3.472e-5, locked=False)
        amplitude_i2 =  Parameter(name='amplitude_i_peak2', value=3.846e-5, locked=False)
        dt_i1 = Parameter(name='dt_i_peak1', value=-3.603e-2, locked=False)
        dt_i2 = Parameter(name='dt_i_peak2', value=3.674e-1, locked=False)
#
        amplitude_q1 = Parameter(name='amplitude_q_peak1', value=-3.472e-5, locked=False)
        amplitude_q2 =  Parameter(name='amplitude_q_peak2', value=3.846e-5, locked=False)
        dt_q1 = Parameter(name='dt_q_peak1', value=-3.603e-2, locked=False)
        dt_q2 = Parameter(name='dt_q_peak2', value=3.674e-1, locked=False)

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

#        param_line_i = [p.getByName('frequency')(),
#                        p.getByName('splitting')(),
#                        p.getByName('tau')(),
#                        p.getByName('tau2')(),
#                        p.getByName('amplitude_i_peak1')(),
#                        p.getByName('amplitude_i_peak2')(),
#                        p.getByName('dt_i_peak1')(),
#                        p.getByName('dt_i_peak2')()]
#
#        param_line_q = [p.getByName('frequency')(),
#                        p.getByName('splitting')(),
#                        p.getByName('tau')(),
#                        p.getByName('tau2')(),
#                        p.getByName('amplitude_q_peak1')(),
#                        p.getByName('amplitude_q_peak2')(),
#                        p.getByName('dt_q_peak1')(),
#                        p.getByName('dt_q_peak2')()]

        func_i = lambda x: line([p.getByName('frequency')(),
                                 p.getByName('splitting')(),
                                 p.getByName('tau')(),
                                 p.getByName('tau2')(),
                                 p.getByName('amplitude_i_peak1')(),
                                 p.getByName('amplitude_i_peak2')(),
                                 p.getByName('dt_i_peak1')(),
                                 p.getByName('dt_i_peak2')()],
                                 # param_line_i,
                                x, window_iq[0])
        
        func_q = lambda x: line([p.getByName('frequency')(),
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
        out = fit_functions((func_i, func_q), p.params, wy_iq, x=t, output='param')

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

        yi = line(param_line_i, t, window_iq[0])        
        yq = line(param_line_q, t, window_iq[1])
        
        return yi, yq
        

    def refit_transition_iq(self, t, wy_iq, window_iq, p, pold, **kwds):

        if hasattr(self, 'residual_i') is False:
            self.residual_i = copy.deepcopy(wy_iq[0])
        if hasattr(self, 'residual_q') is False:
            self.residual_q = copy.deepcopy(wy_iq[1])

        if pold is not None:
            yi, yq = self.simulate_fid_iq(t, window_iq, pold)

            self.residual_i.y += yi
            self.residual_q.y += yq

        result = self.fit_iq_line(t, wy_iq, window_iq, p)

        yi, yq = self.simulate_fid_iq(t, window_iq, p)

        self.residual_i.y -= yi
        self.residual_q.y -= yq

        try:
            self.plt_i.clear()
            self.plt_q.clear()
        except:
            self.plt_i = pg.plot(title='Time Domain I-Channel')
            self.plt_q = pg.plot(title='Time Domain Q-Channel')

        self.plt_i.plot(t, wy_iq[0], pen=(2,10))
        self.plt_i.plot(t, yi, pen=(0,10))
        self.plt_i.plot(t, self.residual_i.y, pen=(3,10))

        self.plt_q.plot(t, wy_iq[1], pen=(2,10))
        self.plt_q.plot(t, yq, pen=(0,10))
        self.plt_q.plot(t, self.residual_q.y, pen=(3,10))

        pg.QtGui.QGuiApplication.processEvents()

        return result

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


    def fit_peaks(self, fid_iq, **kwds):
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
            freq_start, freq_stop = fid_iq[0].spectrum.x[0], fid_iq[0].spectrum.x[-1]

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
            printout = False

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

        # if 'properties' in kwds:
        #     properties = kwds['properties']

        if 'fit_data' in kwds:
            fit_data = kwds['fit_data']
        else:
            fit_data = Analysis()

        if 'max_num_lines' in kwds:
            max_num_lines = kwds['max_num_lines']
        else:
            max_num_lines = len(fit_data.properties['peaks'])

        # check if the properties dictionary exists
        if 'popts' in fit_data.properties:
            pass
        else:
            fit_data.properties['popts'] = [None] * len(fit_data.properties['peaks'])
        
        if 'fitresult' in fit_data.properties:
            pass
        else:
            fit_data.properties['fitresult'] = [None] * len(fit_data.properties['peaks'])

        if 'transitions' in fit_data.properties:
            pass
        else:
            fit_data.properties['transitions'] = [None] * len(fit_data.properties['peaks'])

        if 'fit_parameter' in fit_data.properties:
            pass
        else:
            fit_data.properties['fit_parameter'] = [None] * len(fit_data.properties['peaks'])
            
        if 'fit_parameter_unc' in fit_data.properties:
            pass
        else:
            fit_data.properties['fit_parameter_unc'] = [None] * len(fit_data.properties['peaks'])
 
        # copy the original fid to residual, which will be used to store the residual signal
        self.residual_i = copy.deepcopy(fid_iq[0].tw.y)
        self.residual_q = copy.deepcopy(fid_iq[1].tw.y)
        self.residual_t = copy.deepcopy(fid_iq[0].tw.x)

        # create a plot window if visualize is True
        if visualize is True:

            try:
                self.plt_i.clear()
                self.plt_q.clear()
            except:
                self.plt_i = pg.plot(title='Time Domain I-Channel')
                self.plt_q = pg.plot(title='Time Domain Q-Channel')

            # plot the original signal
            self.plt_i.plot(fid_iq[0].tw.x, fid_iq[0].tw.y, pen=(1,10))
            self.plt_q.plot(fid_iq[1].tw.x, fid_iq[1].tw.y, pen=(1,10))
        
        # load the properties of the peaks that have been fitted already
        #if load is True:
        #    try:
        #        fin = open(self.wdir + self.name.replace('.npy', '_lines.npy'), 'rb')
        #        fid.properties = np.load(fin, allow_pickle=True).item()
        #        fid.peaks = fid.properties['peaks']
        #        fin.close()
#
#            except FileNotFoundError:
#                pass
                # popts = {}

        # simulate the lines that have been stored           
        #for idx in range(len(properties['peaks'])):
        #    if properties['fit_parameter'][idx] is not None:
        for idx, fit_p in enumerate(fit_data.properties['fit_parameter']):
            if fit_p is not None:
                p = fit_data.get_fit_parameter(idx)
                yi, yq = self.simulate_fid_iq(fid_iq[0].tw.x,
                                              (fid_iq[0].window, fid_iq[1].window),
                                               p)

                self.residual_i -= yi
                self.residual_q -= yq

        if visualize is True:
            self.plt_i.plot(fid_iq[0].tw.x, self.residual_i - fid_iq[0].tw.y, pen=(0,10))
            self.plt_q.plot(fid_iq[0].tw.x, self.residual_q - fid_iq[1].tw.y, pen=(0,10))

            self.plt_i.plot(fid_iq[0].tw.x, self.residual_i, pen=(3,10))
            self.plt_q.plot(fid_iq[0].tw.x, self.residual_q, pen=(3,10))
            
            
            pg.QtGui.QGuiApplication.processEvents()

        # fit strongest peaks and plot the fitted signal
        for idx in np.flip(fit_data.properties['peak_heights'].argsort())[:max_num_lines]:
            if tag is not None:
                if fit_data.properties['transitions'][idx] is None:
                    continue
                elif fit_data.properties['transitions'][idx][0].tag != tag:
                    continue

            # skip peak if it has been fitted already
            if fit_data.properties['popts'][idx] is not None:
                continue
            else:
                if printout is True:
                    print('Fit peak %d' % idx)

            if printout is True:
                print(idx, #fid.spectrum.x[fid.peaks[idx]],
                      fit_data.properties['frequency'][idx],
                      fit_data.properties['peak_heights'][idx])

            p = self.get_init_parameter()
            p.getByName('frequency').set(fit_data.properties['frequency'][idx] * 1.0e6)

            result, pnew = self.fit_iq_line(fid_iq[0].tw.x,
                                            (fid_iq[0].tw.y, fid_iq[1].tw.y),
                                            (fid_iq[0].window, fid_iq[1].window),
                                            p)
            
            fit_data.properties['popts'][idx] = result[2]['x'] 
            fit_data.properties['fitresult'][idx] = result[2]
            fit_data.properties['fit_parameter'][idx] = [param() for param in p.params]
            try:
                fit_data.properties['fit_parameter_unc'][idx] = [param.unc for param in p.params]
            except:
                fit_data.properties['fit_parameter_unc'][idx] = [0.0 for param in p.params]
            
            if printout is True:
                # print("  Fitted frequency: %16.6lf " % (1.0e-6 * result['x'][0]))
                # print("  Fitted splitting: %16.6lf " % (1.0e-6 * result['x'][1]))
                # print("  Fitted tau: %16.6lf " % result['x'][2])
                # print("  Fitted amplitude: %10.6lf  %10.6lf" % (result['x'][4], result['x'][5]))
                # print("  Status: ", result['message'])
                # print("  Success: ", result['success'])
                # print("\n")
                print(p.pprint())

            yi, yq = self.simulate_fid_iq(fid_iq[0].tw.x,
                                          (fid_iq[0].window, fid_iq[1].window),
                                          p)
            self.residual_i -= yi
            self.residual_q -= yq

            
            if visualize is True:
                # plot the fitted line
                # self.plt_i.clear()
                # self.plt_q.clear()

                #self.plt_i.plot(fid_iq[0].tw.x, fid_iq[0].tw.y, pen=(2,10))
                #self.plt_i.plot(fid_iq[0].tw.x, yi, pen=(0,10))
                #self.plt_i.plot(fid_iq[0].tw.x, self.residual_i, pen=(3,10))

                #self.plt_q.plot(fid_iq[1].tw.x, fid_iq[1].tw.y, pen=(2,10))
                #self.plt_q.plot(fid_iq[1].tw.x, yq, pen=(0,10))
                #self.plt_q.plot(fid_iq[1].tw.x, self.residual_q, pen=(3,10))

                ## self.plt_i.plotItem.dataItems[0].setData(fid_iq[0].tw.x, fid_iq[0].tw.y)
                self.plt_i.plotItem.dataItems[1].setData(fid_iq[0].tw.x, yi)
                self.plt_i.plotItem.dataItems[2].setData(fid_iq[0].tw.x, self.residual_i)

                # self.plt_q.plotItem.dataItems[0].setData(fid_iq[1].tw.x, fid_iq[1].tw.y)
                self.plt_q.plotItem.dataItems[1].setData(fid_iq[1].tw.x, yq)
                self.plt_q.plotItem.dataItems[2].setData(fid_iq[1].tw.x, self.residual_q)

                pg.QtGui.QGuiApplication.processEvents()
            
            
class Assignement:
    qrs = {108501: np.exp(5.4525),  # Anisole
            94901: 147386.4303,  # C6H6O - 24
            94902: 147629.1800,  # C6H6O - 25 
            30501: np.exp(3.4598), # H2CO
           }

    def __init__(self):
        self.catalogs = {'filename': [],
                         'catalog': [],
                         'calc_freqs': [],
                         'transitions': []}
        
    def parse_catalog(self, data_str): 
        p = {'calc_freq': [],
            'calc_unc': [],
            'intensity': [],
            'dof': [],
            'egy_low': [],
            'gup': [],
            'tag': [],
            'qntag': [],
            'qn_up_1': [],
            'qn_up_2': [],
            'qn_up_3': [],
            'qn_up_4': [],
            'qn_up_5': [],
            'qn_up_6': [],
            'qn_low_1': [],
            'qn_low_2': [],
            'qn_low_3': [],
            'qn_low_4': [],
            'qn_low_5': [],
            'qn_low_6': [],
            'qn_str': [],
            'name': []}

        tunit = 'MHz'
        unit = 'MHz'

        for line in data_str.split('\n'):

            try:
                calc_freq = float(line[0:13])
                calc_unc = float(line[13:24])
                intensity = float(line[24:35])
                dof = int(line[35:37])
                egy_low = float(line[37:47])
                gup = cat.parse_calpgm_int(line[47:50])
                tag = int(line[50:57])
                qntag = int(line[57:61])
                qn_str = line[61:85]
                name = line[85:]

                if (len(line[85:]) and
                        re.search(r'[0-9]', line[85:]) and
                        not re.search(r'[a-zA-Z]', line[85:])):
                    qn_str = line[61:]
                qn_up_str = qn_str[:len(qn_str) // 2].rstrip()
                qn_low_str = qn_str[len(qn_str) // 2:].rstrip()


                qn_up = [None, None, None, None, None, None]
                qn_low = [None, None, None, None, None, None]

                for i in range(len(qn_up_str) // 2):
                    qn_up[i] = cat.parse_calpgm_int(qn_up_str[2 * i:2 * i + 2])
                    qn_low[i] = cat.parse_calpgm_int(qn_low_str[2 * i:2 * i + 2])

                # qn_up = cat.QuantumNumbers(tuple(parse_calpgm_int(qn_up_str[2 * i:2 * i + 2])
                #                              for i in xrange(len(qn_up_str) // 2)))
                # qn_low = cat.QuantumNumbers(tuple(parse_calpgm_int(qn_low_str[2 * i:2 * i + 2])
                #                               for i in xrange(len(qn_low_str) // 2)))

                # Convert unit to what is requested (MHz or wvn)
                if tunit is None:
                    tunit = 'wvn' if (calc_unc < 0) else 'MHz'
                if unit != tunit:
                    if unit == 'MHz':
                        calc_freq = constants.wvn2mhz * calc_freq
                        calc_unc = constants.wvn2mhz * calc_freq
                    else:
                        calc_freq = constants.mhz2wvn * calc_freq
                        calc_unc = constants.mhz2wvn * calc_unc

                p['calc_freq'].append(calc_freq)
                p['calc_unc'].append(calc_unc)
                p['intensity'].append(intensity)
                p['dof'].append(dof)
                p['egy_low'].append(egy_low)
                p['gup'].append(gup)
                p['tag'].append(tag)
                p['qntag'].append(qntag)

                p['qn_up_1'].append(qn_up[0])
                p['qn_up_2'].append(qn_up[1])
                p['qn_up_3'].append(qn_up[2])
                p['qn_up_4'].append(qn_up[3])
                p['qn_up_5'].append(qn_up[4])
                p['qn_up_6'].append(qn_up[5])

                p['qn_low_1'].append(qn_low[0])
                p['qn_low_2'].append(qn_low[1])
                p['qn_low_3'].append(qn_low[2])
                p['qn_low_4'].append(qn_low[3])
                p['qn_low_5'].append(qn_low[4])
                p['qn_low_6'].append(qn_low[5])
                p['qn_str'].append(qn_str)
                p['name'].append(name)

                #p['unit'] = unit

                ## self.transitions[qns] = {'freq': freq, 'intensity': intensity, 'unit': tunit, 'flag': 0}
                #trans = cat.Transition(qn_up=qn_up, qn_low=qn_low, qn_str=qn_str,
                #                calc_freq=calc_freq, calc_unc=np.abs(calc_unc),
                #                intensity=intensity, egy_low=egy_low, gup=gup,
                #                tag=tag, qntag=qntag, unit=unit)
                #p.add_transition(trans)
                #p.unit = unit
            except Exception as e:
                print('Error in parsing line: ', line)

        p['calc_freq'] = np.array(p['calc_freq'])
        p['calc_unc'] = np.array(p['calc_unc'])
        p['intensity'] = np.array(p['intensity'])
        p['dof'] = np.array(p['dof'])
        p['egy_low'] = np.array(p['egy_low'])
        p['gup'] = np.array(p['gup'])
        p['tag'] = np.array(p['tag'])
        p['qntag'] = np.array(p['qntag'])
        p['qn_up_1'] = np.array(p['qn_up_1'])
        p['qn_up_2'] = np.array(p['qn_up_2'])
        p['qn_up_3'] = np.array(p['qn_up_3'])
        p['qn_up_4'] = np.array(p['qn_up_4'])
        p['qn_up_5'] = np.array(p['qn_up_5'])
        p['qn_up_6'] = np.array(p['qn_up_6'])

        p['qn_low_1'] = np.array(p['qn_low_1'])
        p['qn_low_2'] = np.array(p['qn_low_2'])
        p['qn_low_3'] = np.array(p['qn_low_3'])
        p['qn_low_4'] = np.array(p['qn_low_4'])
        p['qn_low_5'] = np.array(p['qn_low_5'])
        p['qn_low_6'] = np.array(p['qn_low_6'])

        p['qn_str'] = np.array(p['qn_str'])
        p['name'] = np.array(p['name'])
        
        return p

    def query_cdms(self, temp=9.375, min_freq=8000.0, max_freq=18000.0, intensity_limit=-10, unit='GHz'):
        """
        Query the CDMS database for molecular transitions (ascii-version)
        """

        url = 'https://cdms.astro.uni-koeln.de/cgi-bin/cdmssearch'

        postvars = {'MinNu': '%d' % (min_freq / 1.0e3),
                    'MaxNu': '%d' % (max_freq / 1.0e3),
                    'UnitNu': unit,
                    'StrLim': '%d' % intensity_limit,
                    'Moleculesgrp': 'all species',
                    'temp': '%s' % temp,
                    'output': 'text',
                    'sort': 'frequency',
                    'mol_sort_query': 'tag',
                    'logscale': 'yes',
                    'but_action': 'Submit',
                    '.cgifields': 'mol_sort_query',
                    '.cgifields': 'sort',
                    }

        x = requests.post(url, data = postvars)
        for line in x.text.split('\n'):
            if '/classic/predictions/cdmscache/' in line:
                url_result = 'https://cdms.astro.uni-koeln.de' + line[line.find('href=')+6:line.find('tabular')-2]
                print("Query: ", url_result)
            
        x = requests.get(url_result)
        data_str = x.text
        start = data_str.find('<pre>') + 6
        end = data_str.find('</pre>')

        self.p = self.parse_catalog(data_str[start:end])
               

    def load_catalogs(self, filenames):

        for filename in filenames:
            dname = os.path.dirname(filename)
            fname = os.path.basename(filename)

            self.catalogs['catalog'].append(cat.load_predictions(filename))
            self.catalogs['filename'].append(filename)

            self.catalogs['calc_freqs'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx].calc_freq
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
            self.catalogs['transitions'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx]
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
            
            
    def assign_transitions(self, properties, catalog_id, max_offset = 0.1, lo_frequency=0.0):
        """
        Assign transitions to detected peaks based on the catalog - frequencies.

        catalog_id: str
            Index of the catalog to use for the assignment
        max_offset: float
            Maximum allowed frequency offset for a transition to be assigned to a peak in MHz
        lo_frequency: float
            Local oscillator frequency in MHz to take into account for the assignment.
            This value is subtracted from the transition frequency before the assignment.
        """

        # Create an empty list of for transitions assigned to the detected peaks
        if 'transitions' not in properties:
            properties['transitions'] = [None for idx in range(len(properties['frequency']))]

        # Assign transitions based on some simple criteria (frequency offset)
        for idx, freq in enumerate(properties['frequency']):
            popt = properties['popts'][idx]
            trans_found = []

            if popt is None:
                # peak was detected by the peak finder, but not fitted
                trans_found = self.catalogs['transitions'][catalog_id][
                    np.abs(np.abs(self.catalogs['calc_freqs'][catalog_id] - lo_frequency) - freq) < max_offset]
                
                if len(trans_found) > 0:
                    if properties['transitions'][idx] is not None:
                        print('Warning: Transition ', idx, ' already assigned to peak!')
                        print('Experimental line (peak finder): ', idx, freq, '\n')
                        print('Current assigment: \n', properties['transitions'][idx])
                        print('Possible assigment: \n', trans_found)
                        print('\n')
                    else:
                        properties['transitions'][idx] = trans_found
                        print(idx, freq, '\n',trans_found, '\n')
                #else:
                    # properties['transitions'][idx] = None
                    # print(idx, freq, 'not found \n')
                
            else:
                # peak was found by the peak finder and has been fitted
                trans_found = self.catalogs['transitions'][catalog_id][
                    np.abs(np.abs(self.catalogs['calc_freqs'][catalog_id] - lo_frequency) - popt[0] * 1.0e-6) < max_offset]
                
                if len(trans_found) > 0:
                    if properties['transitions'][idx] is not None:
                        print('Warning: Transition ', idx, ' already assigned to peak!')
                        print('Experimental line (fit): \n', popt[0] * 1.0e-6, popt[1], popt[2], '\n')
                        print('Current assigment: \n', properties['transitions'][idx])
                        print('Possible assigment: \n', trans_found)
                        print('\n')
                    else:
                        properties['transitions'][idx] = trans_found
                        print(popt[0] * 1.0e-6, popt[1], popt[2], '\n', trans_found, '\n')
                #else:
                    # properties['transitions'][idx] = None
                    # print(popt[0] * 1.0e-6, popt[1], popt[2], 'not found \n')

    def list_molecules(self, properties):
        """
        List the molecules found in the assignment
        """
        molecules_found = []
        for idx, translist in enumerate(properties['transitions']):
            if translist is not None:
                for t in translist:
                    if abs(t.tag) not in molecules_found:
                        molecules_found.append(abs(t.tag))


    def list_unassigned_transitions(self, properties):
        """
        List the unassigned transitions
        """

        print('Unassigned transitions:')
        for idx, trans in enumerate(properties['transitions']):
            if trans is None:
                print(idx, properties['frequency'][idx], ' No transition assigned')

    def list_assigned_transitions(self, properties):
        """
        List the assigned transitions
        """

        print('Assigned transitions:')
        for idx, trans in enumerate(properties['transitions']):
            if trans is not None:
                if properties['popts'][idx] is not None:
                    print(idx, properties['popts'][idx][0] * 1.0e-6, properties['transitions'][idx])
                else:
                    print(idx, properties['frequency'][idx], properties['transitions'][idx])


    def generate_rotational_diagram(self, properties, tag, lo_freq=0.0, max_obs_calc=0.01):

        rot_diag_list_x = []
        rot_diag_list_y = []

        k = 0.69503476 # cm^-1 / K

        def einsteinA(freq, intensity, Eup, Elow, gup, Qrs, T=300.0):
            return intensity * freq**2.0 * Qrs / gup / (np.exp(-Elow / (k * T)) - np.exp(-Eup / (k * T))) * 2.7964e-16

        for idx, trans in enumerate(properties['transitions']):
            if trans is None:
                continue
            
            #print(trans[0])
            for t in trans:
                if t.tag != tag:
                    continue
                # print(properties['popts'][idx])
                if properties['popts'][idx] is not None:
                    # print(idx, properties['popts'][idx][0] * 1.0e-6 - t.calc_freq)
                    if np.abs(properties['popts'][idx][0] * 1.0e-6 - np.abs(t.calc_freq - lo_freq)) > max_obs_calc:
                        print('Transition not included: ', t)
                    else:
                        # y = t.intensity / (t.gup)
                        egy_up = t.egy_low + t.calc_freq / 29979.2458
                        a = einsteinA(t.calc_freq, t.intensity, egy_up, t.egy_low, t.gup, self.qrs[abs(t.tag)], T=300.0)
                        #print(a)
                        y = (np.abs(properties['popts'][idx][4]) + np.abs(properties['popts'][idx][5])) / ( a * t.gup) 
                        #print(y*t.gup)
                        x = t.egy_low / k
                        rot_diag_list_x.append(x)
                        rot_diag_list_y.append(y)
                else:
                    # print(idx, properties['frequency'][idx] - t.calc_freq)
                    if np.abs(properties['frequency'][idx] - np.abs(t.calc_freq - lo_freq)) > max_obs_calc:
                        print('Transition not included: ', t)
                    else:
                        pass


        rot_diag_list_x = np.array(rot_diag_list_x)
        rot_diag_list_y = np.array(rot_diag_list_y)

        return rot_diag_list_x, rot_diag_list_y


    def determine_rotational_temperature(self, properties, lo_freq=0.0, max_obs_calc=0.01):

        molecules_found = []
        for translist in properties['transitions']:
            if translist is None:
                continue
            for t in translist:
                if abs(t.tag) not in molecules_found:
                    molecules_found.append(abs(t.tag))

        for tag in molecules_found:

            rot_diag_list_x, rot_diag_list_y = self.generate_rotational_diagram(
                properties, tag, lo_freq=lo_freq, max_obs_calc=max_obs_calc)

            if len(rot_diag_list_x) > 1:
                popt, pcov = curve_fit(slope, rot_diag_list_x, np.log(rot_diag_list_y))
                print(popt)

                temp_fitted = -1.0 / popt[0]
                print("Rot. temperature (%s)= %.2f K" % (tag, temp_fitted))
            
            else:
                print("Not enough data points for molecule ", tag)

    def plot_rotational_diagram(self, properties, tag):

        rot_diag_list_x, rot_diag_list_y = self.generate_rotational_diagram(properties, tag)

        if len(rot_diag_list_x) > 1:
            popt, pcov = curve_fit(slope, rot_diag_list_x, np.log(rot_diag_list_y))
            temp_fitted = -1.0 / popt[0]

            print("Rot. temperature (%s)= %.2f K" % (tag, temp_fitted))
        
        else:
            print("Not enough data points for molecule ", tag)
            return

        fig = pylab.figure(figsize=(6, 3))
        ax1 = fig.add_axes([0.1, 0.1, 0.8, 0.8])
        ax1.plot(rot_diag_list_x, np.log(rot_diag_list_y), 'o')
        ax1.plot(rot_diag_list_x, slope(rot_diag_list_x, popt[0], popt[1]))
        pylab.show()


