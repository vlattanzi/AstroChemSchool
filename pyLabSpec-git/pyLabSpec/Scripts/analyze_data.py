#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys, os, glob, shutil
from pyqtgraph import exporters
import collections

from scipy.integrate import quad
# import QtGui

if not os.path.dirname(os.path.dirname(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from Spectrum import spectrum
from Fit import fit
import numpy as np

if sys.version_info[0] == 3:
    xrange = range

decay = lambda x, a, b, c: b * (1.0 - np.exp(a*x + c))
decay2 = lambda x, a, b: b * np.exp(a*x)

NH3_DATA = {'11': {'freq': 23694.496, 'up':3, 'low':2, 'rmstest': (23740.0,23840.0) },
            '21': {'freq': 23098.819, 'up':8, 'low':7, 'rmstest': (23105.0,23190.0) },
            '31': {'freq': 22234.506, 'up':15, 'low':14, 'rmstest': (22245.0,22290.0) },
            '41': {'freq': 21134.311, 'up':24, 'low':23, 'rmstest': (21010.0,21060.0) },
            '51': {'freq': 19838.346, 'up':37, 'low':36, 'rmstest': (19865.0,19910.0)} ,
            '61': {'freq': 18391.562, 'up':50, 'low':49, 'rmstest': (19865.0,19910.0) },
            '22': {'freq': 23722.633, 'up':6, 'low':5 },
            '32': {'freq': 22834.185, 'up':13, 'low':12 },
            '42': {'freq': 21703.358, 'up':22, 'low':21 },
            '52': {'freq': 20371.450, 'up':34, 'low':32 },
            '62': {'freq': 18884.695, 'up':48, 'low':47 },
            '72': {'freq': 17291.493, 'up':65, 'low':64 },
            '33': {'freq': 23870.129, 'up':11, 'low':10, 'rmstest': (23760.0, 23850.0) },
            '43': {'freq': 22688.312, 'up':20, 'low':19, 'rmstest': (22380.0, 22460.0) },
            '53': {'freq': 21285.275, 'up':31, 'low':30, 'rmstest': (21400.0, 21500.0) },
            '63': {'freq': 19757.538, 'up':46, 'low':45, 'rmstest': (19550.0, 19740.0) },
            '73': {'freq': 18017.337, 'up':61, 'low':60 },
            '44': {'freq': 24139.416, 'up':18, 'low':17 },
            '54': {'freq': 22653.022, 'up':29, 'low':28 },
            '64': {'freq': 20994.617, 'up':42, 'low':41 },
            '74': {'freq': 19218.465, 'up':58, 'low':59 },
            '55': {'freq': 24532.989, 'up':27, 'low':26 },
            '65': {'freq': 22732.429, 'up':40, 'low':39 },
            '75': {'freq': 20804.830, 'up':55, 'low':54 },
            '66': {'freq': 25056.025, 'up':35, 'low':33 },
            '76': {'freq': 22924.940, 'up':53, 'low':52 },
            '86': {'freq': 20719.221, 'up':70, 'low':69 },

}

fft_time_start = 5.0e-7
fft_time_stop = 4.0e-6
chirp_span = 2500.0


hfs =  {'31': [[22233.0810, -7.0668],
           [22233.1960, -6.8999],
           [22233.1999 ,-8.3886],       
           [22233.4009  , -8.5943],                                                                                                                
           [22233.4048  , -7.0191],
           [22233.5040  , -6.9190],
           [22234.2547  ,-10.1808],
           [22234.4306  , -6.2072],
           [22234.4355  , -7.1583],
           [22234.4390  , -7.3698],
           [22234.4431  , -7.3668],
           [22234.4470  , -6.0289],
           [22234.4596  , -5.8490],
           [22234.5421  , -5.7486],
           [22234.5495  , -7.1440],
           [22234.5518  , -5.8990],
           [22234.5544  , -6.0169],
           [22234.5557  , -7.3548],
           [22234.5627  , -7.3815],
           [22234.7593  ,-10.4046],
           [22235.5018  ,-7.0240],
           [22235.5898  , -6.9230],
           [22235.6105  ,-8.3235],
           [22235.7966  ,-7.0786],
           [22235.8015  ,-8.0595],
           [22235.9102 ,-6.9077]],
           '21': 
           [[ 23097.7787, -6.2991],
            [ 23097.8537, -7.1582], 
            [ 23097.8632, -6.5786], 
            [ 23098.1036, -7.4992], 
            [ 23098.1196, -6.3153], 
            [ 23098.1786, -6.4543], 
            [ 23098.5252, -9.5449], 
            [ 23098.7801, -6.8314], 
            [ 23098.7873, -5.8618], 
            [ 23098.7885, -5.6613], 
            [ 23098.7908, -6.8435], 
            [ 23098.7961, -5.4173],
            [ 23098.7968, -6.5335], 
            [ 23098.8501, -5.5503], 
            [ 23098.8635, -6.8673],
            [ 23098.8658, -5.8514], 
            [ 23098.8661, -6.8144], 
            [ 23098.8735, -6.5533], 
            [ 23098.8830, -6.2545], 
            [ 23099.1122, -9.2738], 
            [ 23099.4650, -6.3099], 
            [ 23099.5350, -7.6863], 
            [ 23099.5373, -6.4476], 
            [ 23099.7971, -6.2881], 
            [ 23099.7993, -7.3633], 
            [ 23099.8855, -6.5576] 
           ],
        '11': [
            [23692.9262, -5.8504],
            [23692.9686, -5.5472],
            [23693.5345, -8.8849],
            [23693.8720, -5.7560],
            [23693.9049, -5.4874],
            [23693.9144, -6.5144],
            [23694.4590, -6.1717],
            [23694.4699, -6.3839],
            [23694.4708, -6.2417],
            [23694.4803, -5.2336],
            [23694.4971, -9.3596],
            [23694.5014, -6.4123],
            [23694.5059, -5.0488],
            [23694.5123, -5.7648],
            [23694.5153, -6.2157],
            [23695.0673, -5.7607],
            [23695.0782, -6.4424],
            [23695.1132, -5.4921],
            [23695.4429, -8.7082],
            [23696.0299, -5.8366],
            [23696.0408, -5.5541],
        ],
        '33': [
            [23867.6735, -8.0325],
            [23867.6825, -7.8514],
            [23867.7446, -6.6854],
            [23867.7456, -6.5690],
            [23867.7637, -6.6719],
            [23867.8051, -5.7430],
            [23867.8167, -5.9059],
            [23867.8245, -6.2688],
            [23867.8268, -6.0786],
            [23868.4382, -6.0055],
            [23868.4403, -5.8698],
            [23868.4461, -6.1484],
            [23868.4501, -5.7537],
            [23868.5008, -6.9202],
            [23868.5092, -6.9437],
            [23868.5092, -6.8114],
            [23868.5697, -8.3915],
            [23868.5803, -8.3176],
            [23869.3650, -9.9907],
            [23869.3660, -9.8877],
            [23869.4340, -9.2452],
            [23869.4370, -9.0977],
            [23869.4472, -9.3242],
            [23870.0491, -5.5468],
            [23870.0568, -5.6646],
            [23870.0582, -5.6338],
            [23870.0586, -5.8654],
            [23870.0607, -5.7417],
            [23870.0648, -5.7926],
            [23870.0674, -5.7773],
            [23870.0694, -5.6928],
            [23870.0790, -5.8550],
            [23870.1279, -5.2100],
            [23870.1279, -5.1029],
            [23870.1279, -4.9312],
            [23870.1279, -4.7503],
            [23870.1296, -4.9312],
            [23870.1296, -4.8470],
            [23870.1296, -4.7328],
            [23870.1296, -4.6080],
            [23870.1303, -5.6875],
            [23870.1303, -5.4782],
            [23870.1303, -5.1444],
            [23870.1303, -4.8497],
            [23870.1803, -5.8550],
            [23870.1883, -5.7773],
            [23870.1909, -5.7926],
            [23870.1911, -5.6928],
            [23870.1986, -5.7417],
            [23870.1989, -5.6645],
            [23870.2007, -5.8654],
            [23870.2023, -5.6338],
            [23870.2115, -5.5468],
            [23870.8127, -9.3240],
            [23870.8229, -9.0976],
            [23870.8259, -9.2452],
            [23870.8939, -9.8870],
            [23870.8949, -9.9892],
            [23871.6772, -8.3180],
            [23871.6877, -8.3918],
            [23871.7482, -6.8115],
            [23871.7483, -6.9439],
            [23871.7567, -6.9203],
            [23871.8073, -5.7536],
            [23871.8113, -6.1482],
            [23871.8172, -5.8696],
            [23871.8193, -6.0053],
            [23872.4313, -6.0784],
            [23872.4336, -6.2686],
            [23872.4415, -5.9057],
            [23872.4530, -5.7429],
            [23872.4944, -6.6718],
            [23872.5126, -6.5689],
            [23872.5135, -6.6853],
            [23872.5756, -7.8515],
            [23872.5846, -8.0326],
        ],
        '41': [
            [21132.7860, -7.4539],
            [21132.9279, -8.7689],
            [21132.9287, -7.5810],
            [21133.0166, -9.0053],
            [21133.0413, -7.4673],
            [21133.1584, -7.5457],
            [21134.1401, -11.0248],
            [21134.2347, -7.8903],
            [21134.2430, -7.8609],
            [21134.2445, -6.2845],
            [21134.2453, -7.6980],
            [21134.2518, -6.1958],
            [21134.2595, -6.0861],
            [21134.3706, -6.1671],
            [21134.3848, -6.2950],
            [21134.3936, -7.8705],
            [21134.3954, -7.8802],
            [21134.3960, -7.7114],
            [21134.3968, -6.4140],
            [21134.4750, -10.8020],
            [21135.4700, -7.4634],
            [21135.5970, -7.5410],
            [21135.6058, -9.4084],
            [21135.7014, -9.3078],
            [21135.7103, -7.4465],
            [21135.8529, -7.5709],
        ]
}

try:
    hfs = eval(open('Scripts/hfs.py').read().strip())
except Exception as e:
    print("Could not load hfs-info")
    print(e)

def load_spectrum_deep_integration(fname, num_averages, wdir = './'):

    fname_p1 = wdir + fname + '_%d_probe1.dat'
    fname_p2 = wdir + fname + '_%d_probe2.dat'
    fname_diff = wdir + fname + '_%d_diff.dat'

    p1 = spectrum.load_fid(fname_p1 % (0), ftype = 'xydata')
    p2 = spectrum.load_fid(fname_p2 % (0), ftype = 'xydata')
    diff = spectrum.load_fid(fname_diff % (0), ftype = 'xydata')

    for i in xrange(1, num_averages):
        pp1 = spectrum.load_fid(fname_p1 % i, ftype = 'xydata')
        pp2 = spectrum.load_fid(fname_p2 % i, ftype = 'xydata')
        pdiff = spectrum.load_fid(fname_diff % i, ftype = 'xydata')
        p1.y += pp1.y
        p2.y += pp2.y
        diff.y += pdiff.y
        
    return p1, p2, diff

def get_delay_correction(transition,
                         chirp_pulse_length = 0.2, 
                         chirp_freq_start = -2500.0,
                         chirp_span = 5000.0, 
                         chirp_raise_time = 0.05,
                         lo_frequency = 22000.0,
                         pump_raise_time = 0.05,
                         pump_fall_time = 0.05
                        ):
    """
    Calculates the delay between pump pulse and time when the transition is
    probed.
    """
    freq_probe = NH3_DATA[transition]['freq'] - lo_frequency
    # add time between start of the probe pulse and resonant excitation
    delay_time = np.abs(freq_probe - chirp_freq_start) * chirp_pulse_length / chirp_span
    # add rise time of the chirped pulse
    delay_time += chirp_raise_time
    # add half of the fall time of the pump pulse
    delay_time += 0.5 * pump_fall_time

    # pump pulse width is longer by about half the raise and fall time
    width_time = 0.5 * (pump_raise_time + pump_fall_time)

    return delay_time, width_time

def get_intensity_correction_factor(delay, decay):
    """
    """
    return np.exp(-decay * delay)

def get_power(fname, num_averages, frequency, delays = None, channel = 1, startpoint =
              0, numpoints = None, span = 10.0e6, wdir = './'):

    s_diff = []
    s_p1 = []
    s_p2 = []

    if not delays:
        fnames = glob.glob(wdir + fname +'_*')
        len_fname = len(fname) + 1
        pos_delay =fnames[0].rfind(fname)
        delays = [i for i in set([float(name[len_fname + pos_delay:][:8]) for name in
                      fnames])]
        delays.sort()

    for d in delays:
        fname_delay = fname + '_%lf_ch%d' % (d, channel)
        p1, p2, diff = load_spectrum_deep_integration(fname_delay, num_averages,
                                                      wdir = wdir)
        if startpoint > 0:
            if numpoints:
                p1 = spectrum.FID(p1.x[startpoint:startpoint+numpoints],
                                  p1.y[startpoint:startpoint+numpoints])
                p2 = spectrum.FID(p2.x[startpoint:startpoint+numpoints],
                                  p2.y[startpoint:startpoint+numpoints])
                diff = spectrum.FID(diff.x[startpoint:startpoint+numpoints],
                                  diff.y[startpoint:startpoint+numpoints])
            else:
                p1 = spectrum.FID(p1.x[startpoint:], p1.y[startpoint:])
                p2 = spectrum.FID(p2.x[startpoint:], p2.y[startpoint:])
                diff = spectrum.FID(diff.x[startpoint:], diff.y[startpoint:])

        s_p1.append(p1.get_max_power(frequency - 0.5 * span, 
                                     frequency + 0.5 * span))
        s_p2.append(p2.get_max_power(frequency - 0.5 * span, 
                                     frequency + 0.5 * span))
        s_diff.append(diff.get_max_power(frequency - 0.5 * span, 
                                         frequency + 0.5 * span))

    sig_p1 = spectrum.Spectrum(delays, np.array(s_p1))
    sig_p2 = spectrum.Spectrum(delays, np.array(s_p2))
    sig_diff = spectrum.Spectrum(delays, np.array(s_diff))
    sig_diff_norm = spectrum.Spectrum(delays, np.array(s_diff)/np.array(s_p2))
    
    return sig_p1, sig_p2, sig_diff, sig_diff_norm

def create_datafile_for_fit(fname, datafile, num_averages, frequency, delays = None, channel = 1, 
                            startpoint = 0, numpoints = None, span = 10.0e6,
                            wdir = './', upperstate = None, lowerstate = None,
                            pressure = 0.0, chirp_range = 4.0e9):

    specs = get_power(fname, num_averages, np.abs(frequency), delays = delays,
                         channel = channel, wdir = wdir, span = span, startpoint
                        = startpoint, numpoints = numpoints)

    corr_spec = (specs[1].y - specs[0].y) / specs[1].y
    delay_shift = (frequency/chirp_range)


    fout = open(datafile, 'w')
    for i in xrange(len(specs[0].x)):
        fout.write('%d  %d  %lf   %g   %lf \n' % (upperstate, lowerstate,
                                                  pressure, 1.0e-6 * (specs[0].x[i] +
                                                  delay_shift),
                                                  corr_spec[i]))
    fout.close()

class width_dependence():

    def __init__(self, wdir, fname, widths):
        self.widths = widths
        self.wdir = wdir
        self.fname = fname
        self.probe1 = {}
        self.probe2 = {}
        self.probe1_spec = {}
        self.probe2_spec = {}
        self.dependence_spectrum = {}

    def load_spectra(self, channel = None):

        for i in self.widths:
            if channel is None:
                filename1 = self.fname + '_%lf_probe1.dat' % (i * 1.0e6)
                filename2 = self.fname + '_%lf_probe2.dat' % (i * 1.0e6)
            else:
                filename1 = self.fname + '_%lf_ch%d_probe1.dat' % (i * 1.0e6,
                                                                   channel)
                filename2 = self.fname + '_%lf_ch%d_probe2.dat' % (i * 1.0e6,
                                                                   channel)
            key = int(i * 1.0e9)
            if not key in self.probe1:
                try:
                    self.probe1[key] = spectrum.load_fid(self.wdir + filename1, ftype = 'xydata')
                except:
                    print("could not load spectra %s for %d ns" % (filename1,
                                                                   key))
            if not key in self.probe2:
                try:
                    self.probe2[key] = spectrum.load_fid(self.wdir + filename2, ftype = 'xydata')
                except:
                    print("could not load spectra %s for %d ns" % (filename2,
                                                                   key))

    def calc_amplitude_spec(self, window_function = 'Hann', time_start = 500.0e-9,
                        time_stop = 1.0e9, recalc = False):

        for i in self.probe1.keys():
            if recalc or not hasattr(self.probe1[i], 'spec_win_x'):
                self.probe1[i].calc_amplitude_spec(window_function = 'Hann', 
                                                   time_start = time_start, 
                                                   time_stop = time_stop,
                                                   zero_filling = True)
            self.probe1_spec[int(i)] = spectrum.Spectrum(self.probe1[i].spec_win_x[100:],
                                                    self.probe1[i].spec_win_y[100:])
        for i in self.probe2.keys():
            if recalc or not hasattr(self.probe2[i], 'spec_win_x'):
                self.probe2[i].calc_amplitude_spec(window_function = 'Hann',
                                                   time_start = time_start,
                                                   time_stop = time_stop,
                                                   zero_filling = True)
            self.probe2_spec[int(i)] = spectrum.Spectrum(self.probe2[i].spec_win_x[100:],
                                                         self.probe2[i].spec_win_y[100:])

    def get_dependence(self, frequency, span = 10.0):

        x = []
        y = []
        freq_min = 1.0e6 * (frequency - 0.5 * span)
        freq_max = 1.0e6 * (frequency + 0.5 * span)

        for i in sorted(self.probe1_spec.keys()):
            x.append(i)
            max1 = self.probe1_spec[i].get_maximum(freq_min, freq_max)
            max2 = self.probe2_spec[i].get_maximum(freq_min, freq_max)
            y.append( (max2 - max1) / max2 )
 
        self.dependence_spectrum[frequency] = spectrum.Spectrum(x, y)


class width_dependence_qpsk():

    def __init__(self, wdir, filename, widths):
        self.widths = [0] + widths # add width 0 (reference without pump pulse)
        self.num_probes = len(self.widths)  * 4
        self.wdir = wdir
        self.fname = filename
        self.probe = {}
        self.spec_i = {}
        self.spec_q = {}
        self.iqspecs = {}
        self.specs = {}

        self.probe_spec = {}
        self.dependence_spectrum = {}

    def load_spectra(self, channels = [1,2], num_averages = 1):
        self.num_averages = num_averages

        for channel in channels:
            for i in xrange(self.num_probes):
                for j in xrange(self.num_averages):
                    fname = self.fname + '_ch%d_%d_probe%d.dat' % (channel, j, i)

                    if not 'channel%d' % channel in self.probe:
                        self.probe['channel%d' % channel] = {}

                    s = spectrum.load_fid(self.wdir + fname, 
                                          ftype = 'xydata')

                    if not i in self.probe['channel%d' % channel]:
                        self.probe['channel%d' % channel][i] = s
                    else:
                        self.probe['channel%d' % channel][i].y += s.y

        for w in xrange(len(self.widths)):
            width = self.widths[w]
            deg0 = w * 4.0
            deg90 = deg0 + 1
            deg180 = deg0 + 2
            deg270 = deg0 + 3

            x = self.probe['channel1'][deg0].x
            y = self.probe['channel1'][deg0].y
            y -= self.probe['channel1'][deg180].y
            y += self.probe['channel2'][deg90].y
            y -= self.probe['channel2'][deg270].y

            y = y / 4.0

            self.spec_i[width] = spectrum.FID(x, y)


            x = self.probe['channel2'][deg0].x
            y = self.probe['channel2'][deg0].y
            y -= self.probe['channel2'][deg180].y
            y -= self.probe['channel1'][deg90].y
            y += self.probe['channel1'][deg270].y

            y = y / 4.0

            self.spec_q[width] = spectrum.FID(x, y)

            self.iqspecs[width] = spectrum.IQSpectrum(self.spec_i[width].x, 
                                                  [self.spec_q[width].y,
                                                   self.spec_i[width].y
                                                  ])


    def calc_amplitude_spec(self, window_function = 'Hann', time_start = 500.0e-9,
                        time_stop = 1.0e9, recalc = False):

        for i in self.iqspecs.keys():
            if recalc or not hasattr(self.iqspecs[i], 'spec_win_x'):
                self.iqspecs[i].calc_amplitude_spec(time_start = time_start,
                                                    time_stop = time_stop,
                                                    window_function = window_function,
                                                    zero_filling = True)

                self.specs[i] = spectrum.Spectrum(self.iqspecs[i].spec_win_x,
                                                  self.iqspecs[i].spec_win_y)

    def get_dependence(self, frequency, span = 10.0):

        x = []
        y = []
        freq_min = 1.0e6 * (frequency - 0.5 * span)
        freq_max = 1.0e6 * (frequency + 0.5 * span)

        for i in sorted(self.specs.keys()):
            x.append(i)
            max1 = self.specs[0].get_maximum(freq_min, freq_max)
            max2 = self.specs[i].get_maximum(freq_min, freq_max)
            y.append( (max1 - max2) / max1 )
 
        self.dependence_spectrum[frequency] = spectrum.Spectrum(x, y)

def post_process_measurements(wdir, 
                              filename = 'List_Measurements',
                              lo_freq = 22000.0,
                              pressure = 0.01,
                              width_start = 0.2,
                              width_stop = 10.0,
                              width_start_at_pi_pulse = True,
                              delay_start = 0.0, 
                              delay_stop = 5.0,
                              correct_dependencies = False,
                              delay_corr_pump_start = 0.2, 
                              delay_corr_pump_stop = 0.6,
                              delay_corr_probe_start = 0.5, 
                              delay_corr_probe_stop = 2.0,
                              wdir_offset = None,
                              off_freq = 0,
                              overwrite = True,
                              fft_time_start = 5.0e-7,
                              fft_time_stop = 4.0e-6,
                              chirp_span = 2500.0,
                              probe_span = 1.0, 
                              channels = [1,2],
                              image_width = 800,
                              image_height = 600,
                              plot_results = False
                             ):
    """
    Processes all measurements in the working directory (wdir).

    :param wdir: Working directory
    :param filename: File that contains information about measurements
    :param pressure: Sample pressure
    :param width_start: Datapoints from this time on will be used to fit the
        excitation.
    :param width_stop: Datapoints up to this time will be used to fit the
        excitation.
    :param width_start_at_pi_pulse: Pi-Pulse length will be used as width_start
    :param delay_start: Datapoints from this time on will be used to fit the decay
    :param delay_stop: Datapoints up to this time will be used to fit the decay.
    :param wdir_offset: Directory that contains measurements at off-resonant frequencies
                        None if measurements have not been done.
    :param off_freq: Offset - frequencies
    :param overwrite: Overwrites previously processed data (True)
    :param fft_time_start: Time-Window for the FFT (start) [s]
    :param fft_time_stop: Time-Window for the FFT (stop) [s]
    :param probe_span: search range for maximum intensity of a transition [MHz]

    :param channels: list of channels used in the measurement [CH_I, CH_Q]
    
    """

    if wdir[-1] != '/':
        wdir = wdir + '/'

    mf = open(wdir + filename)
    ms = eval(mf.read().strip())
    mf.close()

    wf = open(wdir + 'Width_fits.dat', 'a')
    df = open(wdir + 'Delay_fits.dat', 'a')

    measurements_processed = []
    # ---------------------------------
    # Loop over all measurements 
    # ---------------------------------

    for i in ms:
        # check if key has been processed already
        if i in measurements_processed:
            continue
        print("PROCESS %s" % i)

        # -------------------------------
        # read settings
        # -------------------------------
 
        transition_list = []
        ainc = None
        adec = None

        # get keys for both probe directions
        test_segs = ms[i]['pump_seg_ids']

        # mark the measurement beeing processed in order to
        # avoid to process it another time (every measurment
        # occurs twice increasing / decreasing.
        for j in ms:
            if ms[j]['pump_seg_ids'] == test_segs:
                if ms[j]['probe_pulse_direction'] == 'increasing':
                    key_inc = j
                    measurements_processed.append(j)
                elif ms[j]['probe_pulse_direction'] == 'decreasing':
                    key_dec = j
                    measurements_processed.append(j)

        # determine transition - key
        for trans in NH3_DATA:
            if np.abs(NH3_DATA[trans]['freq'] - lo_freq \
                      - ms[i]['pump_pulse_frequency']) < 0.005:
                pump_trans = trans

        wdir_inc = wdir + ms[key_inc]['wdir']
        subdir = ms[key_inc]['wdir'][:ms[key_inc]['wdir'].find('/',1)]

        if wdir_offset is not None:
            wdir_inc_off = wdir_offset + ms[key_inc]['wdir']
        else:
            wdir_inc_off = None

        fname_inc = ms[key_inc]['fname']
        widths = ms[key_inc]['pump_pulse_widths']
        delays = ms[key_inc]['delays']

        # -------------------------------------------
        # PROCESS increasing 
        # -------------------------------------------

        try:
            # process measurement
            ainc = post_process_probe_spectra(wdir_inc, 
                                              fname_inc, 
                                              widths, 
                                              delays,
                                              pump_trans, 
                                              lo_frequency = lo_freq,
                                              pressure = pressure,
                                              fft_time_start = fft_time_start,
                                              fft_time_stop = fft_time_stop,
                                              chirp_span = chirp_span,
                                              probe_span = probe_span,
                                              channels = channels,
                                             )
 
            del(ainc.probe)
            del(ainc.probe_diff)
            # process offset measurement
            if wdir_inc_off is not None:
                ainc_off = post_process_probe_spectra(wdir_inc_off, 
                                                      fname_inc, 
                                                      widths, 
                                                      delays,
                                                      pump_trans, 
                                                      lo_frequency = lo_freq + off_freq,
                                                      pressure = pressure,
                                                      fft_time_start =
                                                      fft_time_start,
                                                      fft_time_stop =
                                                      fft_time_stop,
                                                      chirp_span = chirp_span,
                                                      probe_span = probe_span,
                                                      channels = channels,
                                                     )
                del(ainc_off.probe)
                del(ainc_off.probe_diff)

                # substract offset spectra (dependence)
                for ds in ainc.dependence_spectrum:
                    ainc.dependence_spectrum[ds].y -= ainc_off.dependence_spectrum[ds].y
                for ds in ainc.td_dependence_spectrum:
                    ainc.td_dependence_spectrum[ds].y -= ainc_off.td_dependence_spectrum[ds].y
                for ds in ainc.fd_dependence_spectrum:
                    ainc.fd_dependence_spectrum[ds].y -= ainc_off.fd_dependence_spectrum[ds].y

                del(ainc_off)

            # -------------------------------------------------------------------
            # correct spectra by taking decay between pump - probe (resonance)
            # into account
            # -------------------------------------------------------------------
            if correct_dependencies:
                 
                # FIRST PUMPED TRANSITION
                #
                # fit dependence spectra using time window (delay_corr_pump)
                ainc.fit_dependencies(width_start, width_stop, 
                                      delay_corr_pump_start, delay_corr_pump_stop,
                                      start_at_pi_pulse = width_start_at_pi_pulse)

                # correct spectra (pump)
                ainc.correct_dependences(pump_trans, 
                                         chirp_pulse_length = 
                                         ms[key_inc]['probe_pulse_length'],
                                         chirp_freq_start =  -0.5 *
                                         ms[key_inc]['probe_pulse_span'],
                                         chirp_span = ms[key_inc]['probe_pulse_span'],
                                         chirp_raise_time =
                                         ms[key_inc]['probe_pulse_rise_time'],
                                         lo_frequency = lo_freq,
                                         pump_raise_time =
                                         ms[key_inc]['pump_pulse_rise_time'],
                                         pump_fall_time =
                                         ms[key_inc]['pump_pulse_fall_time']
                                         )

                # THEN ALL OTHER TRANSITIONS

                # fit dependence spectra using time window (delay_corr_probe)
                ainc.fit_dependencies(width_start, width_stop, 
                                      delay_corr_probe_start, delay_corr_probe_stop,
                                      start_at_pi_pulse = width_start_at_pi_pulse)

                # correct all (probed) transitions
                for t in NH3_DATA:
                    if np.abs(NH3_DATA[t]['freq'] - lo_freq ) \
                       < 0.5 * ms[key_inc]['probe_pulse_span']:

                        if t == pump_trans:
                            continue

                        ainc.correct_dependences(t, 
                                                 chirp_pulse_length = 
                                                 ms[key_inc]['probe_pulse_length'],
                                                 chirp_freq_start =  -0.5 *
                                                 ms[key_inc]['probe_pulse_span'],
                                                 chirp_span = ms[key_inc]['probe_pulse_span'],
                                                 chirp_raise_time =
                                                 ms[key_inc]['probe_pulse_rise_time'],
                                                 lo_frequency = lo_freq,
                                                 pump_raise_time =
                                                 ms[key_inc]['pump_pulse_rise_time'],
                                                 pump_fall_time =
                                                 ms[key_inc]['pump_pulse_fall_time']
                                                 )
                # save the corrected data
                ainc.save_dependences(fname_adx = 'corr_')
        except Exception as e: 
            print("Could not process %s" % fname_inc)
            print(e)


 
        # -------------------------------------------
        # PROCESS decreasing 
        # -------------------------------------------

        wdir_dec = wdir + ms[key_dec]['wdir']
        fname_dec = ms[key_dec]['fname']
        widths = ms[key_dec]['pump_pulse_widths']
        delays = ms[key_dec]['delays']
        if wdir_offset is not None:
            wdir_dec_off = wdir_offset + ms[key_dec]['wdir']
        else:
            wdir_dec_off = None

        try:
            adec = post_process_probe_spectra(wdir_dec, 
                                              fname_dec, 
                                              widths, 
                                              delays,
                                              pump_trans, 
                                              lo_frequency = lo_freq,
                                              pressure = pressure,
                                              fft_time_start = fft_time_start,
                                              fft_time_stop = fft_time_stop,
                                              chirp_span = chirp_span,
                                              probe_span = probe_span,
                                              channels = channels,
                                             )
            del(adec.probe)
            del(adec.probe_diff)
            if wdir_dec_off is not None:
                adec_off = post_process_probe_spectra(wdir_dec_off, 
                                                      fname_dec, 
                                                      widths, 
                                                      delays,
                                                      pump_trans, 
                                                      lo_frequency = lo_freq + off_freq,
                                                      pressure = pressure,
                                                      fft_time_start =
                                                      fft_time_start,
                                                      fft_time_stop =
                                                      fft_time_stop,
                                                      chirp_span = chirp_span,
                                                      probe_span = probe_span,
                                                      channels = channels,
                                                     )
                del(adec_off.probe)
                del(adec_off.probe_diff)
                for ds in adec.dependence_spectrum:
                    adec.dependence_spectrum[ds].y -= adec_off.dependence_spectrum[ds].y
                for ds in adec.td_dependence_spectrum:
                    adec.td_dependence_spectrum[ds].y -= adec_off.td_dependence_spectrum[ds].y
                for ds in adec.fd_dependence_spectrum:
                    adec.fd_dependence_spectrum[ds].y -= adec_off.fd_dependence_spectrum[ds].y
                del(adec_off)
 
            # -------------------------------------------------------------------
            # correct spectra by taking decay between pump - probe (resonance)
            # into account
            # -------------------------------------------------------------------
            if correct_dependencies:
                 
                # FIRST PUMPED TRANSITION
                #
                # fit dependence spectra using time window (delay_corr_pump)
                adec.fit_dependencies(width_start, width_stop, 
                                      delay_corr_pump_start, delay_corr_pump_stop,
                                      start_at_pi_pulse = width_start_at_pi_pulse)   
                adec.correct_dependences(pump_trans, 
                                         chirp_pulse_length = 
                                         ms[key_inc]['probe_pulse_length'],
                                         chirp_freq_start =  0.5 *
                                         ms[key_inc]['probe_pulse_span'],
                                         chirp_span = ms[key_inc]['probe_pulse_span'],
                                         chirp_raise_time =
                                         ms[key_inc]['probe_pulse_rise_time'],
                                         lo_frequency = lo_freq,
                                         pump_raise_time =
                                         ms[key_inc]['pump_pulse_rise_time'],
                                         pump_fall_time =
                                         ms[key_inc]['pump_pulse_fall_time']
                                         )

 
                # THEN ALL OTHER TRANSITIONS

                # fit dependence spectra using time window (delay_corr_probe)
                adec.fit_dependencies(width_start, width_stop, 
                                      delay_corr_probe_start, delay_corr_probe_stop,
                                      start_at_pi_pulse = width_start_at_pi_pulse
                                     )
                for t in NH3_DATA:
                   if np.abs(NH3_DATA[t]['freq'] - lo_freq ) \
                       < 0.5 * ms[key_inc]['probe_pulse_span']:

                        if t == pump_trans:
                            continue

                        adec.correct_dependences(t, 
                                                 chirp_pulse_length = 
                                                 ms[key_inc]['probe_pulse_length'],
                                                 chirp_freq_start =  0.5 *
                                                 ms[key_inc]['probe_pulse_span'],
                                                 chirp_span = ms[key_inc]['probe_pulse_span'],
                                                 chirp_raise_time =
                                                 ms[key_inc]['probe_pulse_rise_time'],
                                                 lo_frequency = lo_freq,
                                                 pump_raise_time =
                                                 ms[key_inc]['pump_pulse_rise_time'],
                                                 pump_fall_time =
                                                 ms[key_inc]['pump_pulse_fall_time']
                                                 )
                # save the corrected data
                adec.save_dependences(fname_adx = 'corr_')
        except (Exception) as e:
            print("Could not process %s" % fname_dec)
            print(e)
            
        # continue with the next transition if both measurements are not
        # available.
        if ainc is None and adec is None:
            continue

        # copy ainc to adec if 'decreasing' - measurement is not available
        if adec is None:
            adec = ainc

        if ainc is None:
            ainc = adec

        # ---------------------------------------------------------------
        # Calculated averaged spectra (only if corrections are applied)
        # ---------------------------------------------------------------
        if correct_dependencies:

            avg_dir = wdir + subdir + '/avg'
            if not os.path.exists(avg_dir):
                os.makedirs(avg_dir)

            aavg = qpsk_pump_sequence(avg_dir, 'pump%s_avg' % pump_trans, 
                                      widths = widths,  
                                      delays = delays, 
                                      trans_pumped = pump_trans, 
                                      lo_frequency = lo_freq)

            
            for t in NH3_DATA:
                if np.abs(NH3_DATA[t]['freq'] - lo_freq ) \
                   < 0.5 * ms[key_inc]['probe_pulse_span']:
                    transition_list.append(t)

                    aavg.dependence_spectrum[t] = spectrum.Spectrum( 
                        ainc.dependence_spectrum[t].x, 
                        0.5 * (adec.dependence_spectrum[t].y  + ainc.dependence_spectrum[t].y) )
                    aavg.dependence_spectrum[t].dy = ainc.dependence_spectrum[t].dy
                    aavg.td_dependence_spectrum[t] = spectrum.Spectrum( 
                        ainc.td_dependence_spectrum[t].x, 
                        0.5 * (adec.td_dependence_spectrum[t].y  + ainc.td_dependence_spectrum[t].y) )
                    aavg.td_dependence_spectrum[t].dy = ainc.td_dependence_spectrum[t].dy
                    aavg.fd_dependence_spectrum[t] = spectrum.Spectrum( 
                        ainc.fd_dependence_spectrum[t].x, 
                        0.5 * (adec.fd_dependence_spectrum[t].y  + ainc.fd_dependence_spectrum[t].y) )
                    aavg.fd_dependence_spectrum[t].dy = ainc.fd_dependence_spectrum[t].dy
     


            aavg.save_dependences()
            aavg.fit_dependencies(width_start, width_stop, delay_start, delay_stop,
                                  start_at_pi_pulse = width_start_at_pi_pulse
                                 )

            try:
                aavg.save_fits()
            except Exception as e:
                print("Could not save Fits!")
            aavg.create_fitdata_file(aavg.wdir + '%s_colfit.dat' %
                                     ms[key_inc]['fname'], pressure, transition_list)

            for i in aavg.width_fits:
                wf.write('%lf  %s  %s  a= %10.4g (%10.4g)  b= %10.4g (%10.4g) \
                         c = %10.4g (%10.4g) max_offset = %10.4g \n' % (
                             ms[key_inc]['pump_pulse_amplitude'], 
                             pump_trans, 
                             i,
                             aavg.width_fits[i]['a'],
                             aavg.width_fits[i]['err_a'],
                             aavg.width_fits[i]['b'],
                             aavg.width_fits[i]['err_b'],
                             aavg.width_fits[i]['c'],
                             aavg.width_fits[i]['err_c'],
                             aavg.width_fits[i]['offset']
                         ))
                aavg.width_fits[i]['data'].save(aavg.wdir +
                                                'WidthFit_Pump%s_Probe%s.dat' %
                                                (pump_trans, i),
                                               overwrite = overwrite)

            for i in aavg.delay_fits:
                df.write('%lf   %s  %s  a= %10.4g (%10.4g)  b= %10.4g (%10.4g) \
                         exp(b) = %10.4g \n' %  (
                             ms[key_inc]['pump_pulse_amplitude'],
                             pump_trans, i,
                             aavg.delay_fits[i]['a'],
                             aavg.delay_fits[i]['err_a'],
                             aavg.delay_fits[i]['b'],
                             aavg.delay_fits[i]['err_b'],
                             np.exp(aavg.delay_fits[i]['b'])
                ))
                aavg.delay_fits[i]['data'].save(aavg.wdir +
                                                'DelayFit_Pump%s_Probe%s.dat' %
                                                (pump_trans, i),
                                               overwrite = overwrite)


        # -----------------------------------------------------------------
        # Plot results
        # -----------------------------------------------------------------
        if plot_results:

            pl = spectrum.pg.plot( title = '')
            pl.setLabel('left','')
            pl.setLabel('bottom','Time','s')
            pl.setBackground('w')
            pl.addLegend()
            
    #        fontForTickValues = QtGui.QFont()
    #        fontForTickValues.setPixelSize(20)
    #        fontForTickValues.setBold(True)
            a = pl.getAxis('bottom')
    #        a.tickFont = fontForTickValues
            b = pl.getAxis('left')
    #        b.tickFont = fontForTickValues #setStyle(fontForTickValues)
            a.setStyle(tickTextOffset = 13)
            b.setStyle(tickTextOffset = 13)

            pl.plot(ainc.dependence_spectrum[pump_trans].x,
                    ainc.dependence_spectrum[pump_trans].y, pen = (1,5), 
                    name = 'inc'
                   )
            
            pl.plot(adec.dependence_spectrum[pump_trans].x,
                    adec.dependence_spectrum[pump_trans].y, pen = (2,5),
                    name = 'dec'
                   )

            pl.plot(aavg.dependence_spectrum[pump_trans].x,
                    aavg.dependence_spectrum[pump_trans].y, pen = (3,5),
                    name = 'avg'
                   )


            exporter = exporters.ImageExporter(pl.plotItem)
            exporter.params.param('width').setValue(image_width,
                                                    blockSignal=exporter.widthChanged)
            exporter.params.param('height').setValue(image_height,
                                                     blockSignal=exporter.heightChanged)
    #        for pp in exporter.params:
    #            print(exporter.params[pp])
            exporter.export(aavg.wdir + '%s_pump.png' % ms[key_inc]['fname'])

            pl.parentWidget().close()
            pl = spectrum.pg.plot( title = '')
            pl.setLabel('left','')
            pl.setLabel('bottom','Time','s')
            pl.setBackground('w')
            pl.addLegend()
     
            c = 0
            j = int(int(pump_trans) / 10)
            k = np.mod(int(pump_trans),10)
            for tt in transition_list:
                dj = j- int(int(tt)/10) 
                dk = k - np.mod(int(tt),10)
                if (dk == 0) and (dj == 0 or dj == -1 or dj == 1):
                    # plot only dK = 0, dJ=0,+1,-1
                    pl.plot(aavg.dependence_spectrum[tt].x,
                            aavg.dependence_spectrum[tt].y, pen = (c,5),
                            name = tt
                           )
                    c+=1
            
            exporter = exporters.ImageExporter(pl.plotItem)
            exporter.params.param('width').setValue(image_width,
                                                    blockSignal=exporter.widthChanged)
            exporter.params.param('height').setValue(image_height,
                                                     blockSignal=exporter.heightChanged)
            exporter.export(aavg.wdir + '%s_all.png' % ms[key_inc]['fname'])
            
            # zoom in 
            pl.setYRange(-0.2, 0.05, padding=0)
            exporter = exporters.ImageExporter(pl.plotItem)
            exporter.params.param('width').setValue(image_width,
                                                    blockSignal=exporter.widthChanged)
            exporter.params.param('height').setValue(image_height,
                                                     blockSignal=exporter.heightChanged)
           
            exporter.export(aavg.wdir + '%s_all_zoom.png' % ms[key_inc]['fname'])

            del(aavg)
            del(ainc)
            del(adec)
            try:
                del(ainc_off)
            except: 
                pass
            try:
                del(adec_off)
            except:
                pass
            pl.parentWidget().close()

    df.close()
    wf.close()



def post_process_probe_spectra(wdir, 
                               filename, 
                               widths, 
                               delays,
                               trans_pumped,
                               lo_frequency,
                               pressure,
                               fft_time_start = 5.0e-7,
                               fft_time_stop = 4.0e-6,
                               chirp_span = 2500.0,
                               probe_span = 1.0, 
                               width_start = 0.2,
                               width_stop = 10.0,
                               delay_start = 0.0, 
                               delay_stop = 5.0,
                               channels = [1,2],
                               time_correction = False
                              ):
    """
    Method to post-process pump-probe experiments.

    :param wdir: working directory where files are stored
    :type wdir: string
    :param filename: base-filename to which endings will be attached.
    :type filename: string
    :param widths: list of widths-values that have been probed
    :type widths: list
    :param delays: list of delay-values that have been probed
    :type delays: list
    :param ftype: file format in which spectra are stored.
    :type ftype: string
    :param trans_pumped: Transition that has been pumped (if any)
    :type trans_pumped: str
    :param probe_span: search range for maximum intensity [MHz]
    :type probe_span: float
    """
    a = qpsk_pump_sequence(wdir, filename, 
                           widths = widths,
                           delays = delays,
                           trans_pumped = trans_pumped,
                           lo_frequency = lo_frequency)
    print("Load spectra")
    a.load_spectra(channels = channels)
    print("Calc FFT")
    a.calc_amplitude_spec(window_function = 'Hann',  
                          time_start = fft_time_start,
                          time_stop = fft_time_stop, 
                          recalc = False)
    a.save_specs()
    print("Create Dependency - Specs")
    a.create_dependences(lo_frequency, 
                         chirp_span=chirp_span,
                         probe_span = probe_span,
                         time_correction = time_correction
                        )
    a.save_dependences()

    print("Fit Dependencies")
    try: 
        a.fit_dependencies(width_start, 
                           width_stop, 
                           delay_start,
                           delay_stop)
        a.save_fits()
    except Exception as e:
        print(e)
        
    # Create fit-file for colfit
    a.create_fitdata_file('ColFit_' + filename + '.dat', pressure)
    print("Done")
    return a

class qpsk_pump_sequence():
    """
    This class is used to analyze the probe-spectra obtained by a sequence 
    of (pump)-probe experiments in dependence of a variable parameter (e.g. pump
    pulse width, amplitude). The probe spectra are assumed to be a multiple of
    four spectra (qpsk - segments: 0, 90, 180, 270 degree). The first four
    spectra are reference spectra and the following are in dependence of the
    parameters specified (e.g. pump pulse width)
    """

    def __init__(self, 
                 wdir, 
                 filename = None, 
                 widths = None,
                 delays = None, 
                 ftype = 'npy', 
                 trans_pumped = None, 
                 lo_frequency = None):
        """
        :param wdir: working directory where files are stored
        :type wdir: string
        :param filename: base-filename to which endings will be attached.
        :type filename: string
        :param widths: list of widths-values that have been probed
        :type widths: list
        :param delays: list of delay-values that have been probed
        :type delays: list
        :param ftype: file format in which spectra are stored.
        :type ftype: string
        :param trans_pumped: Transition that has been pumped (if any)
        :type trans_pumped: str
        """

        if wdir[-1] != '/':
            wdir = wdir + '/'

        if filename is None:
            fnames = [x for x in os.listdir(wdir) \
                      if x.endswith('.set') ]
            if len(fnames) == 1:
                filename = fnames[0][:-4]
            else:
                print("Filename could not be determined. Pleas specify!")
                return

        self.transition_pumped = trans_pumped
        self.lo_frequency = lo_frequency
        # set variables whose dependence is probed.
        self.delays = delays
        if widths is None:
            w0 = 0.0
            self.widths = [0]
        else:
            w0 = widths[-1]
            if widths[0] == 0:
                self.widths = widths
            else:
                self.widths = [0] + widths # add 0 for reference spectrum
        self.variable = [w for w in self.widths] + [d + w0 for d in self.delays]

        self.num_probes = len(self.variable)  * 4
        self.wdir = wdir
        self.fname = filename
        self.ftype = ftype

        self.probe = {}   # the raw averaged spectra
        self.probe_diff = {} # difference spectra of the raw averaged spectra
        self.iqspecs = {} # time domain spectra put together from qpsk-mod 
        self.diff_iqspecs = {} # time domain spectra put together from 
                               # for difference spectra qpsk-mod
        self.specs = {}   # final frequency domain spectra
        self.fd_diff_specs = {} # final difference spectra in the frequency
                                # domain
        self.diff_specs = {} # final frequency domain spectra of 
                             # difference spectra

        self.probe_spec = {}
        self.dependence_spectrum = {}    
        self.fd_dependence_spectrum = {} # calculated from freq.domain spectra 
        self.td_dependence_spectrum = {} # calculated from time domain spectra

        self.width_fits = {} # will contain results of width-dependence-fits
        self.delay_fits = {} # will contain results of delay-dependence-fits

    def load_spectra(self, channels = [1,2], num_averages = None, first = 0):
        """
        Loads probe spectra
        """
        # Load data from averaged probe spectra if available
        # generate averaged probe spectra otherwise from original probes
        wdir = self.wdir
        fname = self.fname
        fext = '.' + self.ftype

        probe_avg = [x for x in os.listdir(wdir) \
                     if x.startswith(fname + "_ch%d_probe0_avg" % (channels[0])) \
                     and x.endswith(fext)]

        if len(probe_avg) == 0:
            print("Generate averaged spectra")

            self.generate_averaged_probes(channels = channels, 
                          num_averages = num_averages,
                          first = first)
            self.save_averaged_probes()

        else:

            self.num_averages = max([
                int(x.replace(fname + "_ch%d_probe0_avg" % channels[0], \
                              '').replace(fext,'')) \
                for x in probe_avg \
                ])

            num_probes = max([\
                              int( 
                                  x.replace(fname \
                                            + "_ch%d_probe" % channels[0], ''
                                           ).replace('_avg%d' % (self.num_averages) \
                                            + fext, '' 
                                                     ) 
                                 )
                              for x in os.listdir(wdir) \
                              if x.startswith(fname + \
                                              "_ch%d_probe" % channels[0]) \
                              and x.endswith('avg%d' % (self.num_averages) + fext)
                             ])

            chprobes = [x for x in os.listdir(wdir) \
                        if x.startswith(fname + "_ch") \
                        and x.endswith(fext)]
            chids = set([int(x.replace(self.fname + '_ch', '')[0]) \
                        for x in chprobes])

            self.channels = [ch for ch in chids]

            # load spectra
            for channel in self.channels:
                self.probe['channel%d' % channel] = {}
                for probe in xrange(num_probes + 1):
                    filename = fname + "_ch%d_probe%d_avg%d%s" % (channel, 
                                                                  probe,
                                                                  self.num_averages,
                                                                  fext)
#                    print("Load: %s" % filename)

                    self.probe['channel%d' % channel][probe] = \
                            spectrum.load_fid(self.wdir + filename, ftype = self.ftype)

            self.iqspecs = self.calc_iq_specs(self.probe)

            # calculate difference spectra (time domain)
            self.calc_td_diff_specs()
            self.diff_iqspecs = self.calc_iq_specs(self.probe_diff)

    def generate_averaged_probes(self, channels = [1,2], num_averages = None, first = 0):
        """
        Load spectra and generate dictionary of final spectra 

        :param channels: Channels for i,q signal
        :type channel: list of int
        :param num_averages: Number of averages to load
        :type num_averages: int
        :param first: First spectra to load
        :type first: int
        """

        wdir = self.wdir
        fname = self.fname
        fext = '.' + self.ftype

        # determine number of averages 
        if num_averages is None:
            probes_ref = [x for x in os.listdir(wdir) \
                          if x.startswith( fname) \
                          and x.endswith('probe0'+fext) ]
            num_averages = sorted([int(x.replace(fname + '_ch', 
                                        '').replace('_probe0'+fext,'')[2:])\
                          for x in probes_ref])[-1]  
            # check if all spectra are available for the last average
            probes = [x for x in os.listdir(wdir) \
                      if x.startswith( fname + '_ch%d_%d_probe' % \
                                      (channels[-1], num_averages)) \
                      and x.endswith(fext) ]
            if len(probes) > 0:
                last_dep = sorted([int(x.replace(fname + '_ch%d_%d_probe' % \
                                             (channels[-1], num_averages, '')).replace(fext,'')) \
                               for x in probes])[-1]

                if len([x for x in os.listdir(wdir) \
                       if x.startswith( fname + '_ch%d_%d_probe%d' % \
                                    (channels[-1], num_averages, last_dep)) \
                                    and x.endswith(fext) ]) == 1:
                   num_averages = num_averages + 1
                

        self.num_averages = num_averages
        self.first = first

        for channel in channels:
            for i in xrange(self.num_probes):
                count_avg = 0
                for j in xrange(self.first, self.first + self.num_averages):
                    try:
                        if not 'channel%d' % channel in self.probe:
                            self.probe['channel%d' % channel] = {}

                        if self.ftype == 'npy':
                            fname = self.fname + '_ch%d_%d_probe%d.npy' % (channel,
                                                                           j, i)
                            s = spectrum.load_fid(self.wdir + fname, ftype = 'npy')
                        else:
                            fname = self.fname + '_ch%d_%d_probe%d.dat' % (channel, j, i)
                            s = spectrum.load_fid(self.wdir + fname, ftype = 'xydata')
                        
                        if not i in self.probe['channel%d' % channel]:
                            self.probe['channel%d' % channel][i] = s
                        else:
                            self.probe['channel%d' % channel][i].y += s.y

                        count_avg += 1

                    except:
                        print("Could not load spectrum %s probe %d scan %d \
                                channel %s " % (fname, i, j, channel))
                self.probe['channel%d' % channel][i].y = \
                        self.probe['channel%d' % channel][i].y / \
                        float(count_avg)

        self.iqspecs = self.calc_iq_specs(self.probe)

        # calculate difference spectra (time domain)
        self.calc_td_diff_specs()
        self.diff_iqspecs = self.calc_iq_specs(self.probe_diff)

    def save_averaged_probes(self, ftype = 'npy'):
        """
        Saves the averaged probe - spectra.
        """

        if ftype == 'npy':
            fext = '.npy'
        elif ftype == 'xydata':
            fext = '.dat'
        else:
            fext = '.dat'

        for channel in self.probe:
            ch = int(channel[-1])
            for idx in self.probe[channel]:
                filename = self.fname + \
                        '_ch%d_probe%d_avg%d' % (ch, idx, self.num_averages) + \
                        fext
                self.probe[channel][idx].save(self.wdir + filename, ftype = ftype)

    def archive_rawdata(self, archive_dir):
        """
        Move probe spectra to archive and just keep average spectra.
        """
        # Check if archive dir exists, abort if so.
        if os.path.exists(archive_dir):
            print("Directory already exists!")
            return


        os.makedirs(archive_dir)
        if archive_dir[-1] != '/':
            archive_dir += '/'

        probes = [x for x in os.listdir(self.wdir) \
                  if x.startswith(self.fname)]

        num_files = len(probes)
        print("Archive %d Files to %s\n" % (num_files, archive_dir))
        per_done = 0
        count = 0
        for f in probes:
            if not '_avg' in f \
               and not f.endswith('.set') \
               and not f.endswith('pressure.dat'):
                shutil.move(self.wdir + f, archive_dir + f)
                count += 1
                if int(count * 100.0 / float(num_files)) > per_done:
                    per_done = int(count * 100.0 / float(num_files))
                    i = int(per_done / 5)
                    sys.stdout.write('\r')
                    sys.stdout.write("[%-20s] %d%%" % ('='*i, per_done))
                    sys.stdout.flush()
        # make sure, that 100 % is also printed
        per_done = int(count * 100.0 / float(num_files))
        i = int(per_done / 5)
        sys.stdout.write('\r')
        sys.stdout.write("[%-20s] %d%%" % ('='*i, per_done))
        sys.stdout.flush()
        sys.stdout.write('\n')
 
 
    def calc_td_diff_specs(self):
        """
        Calculated difference spectra in the time domain.
        """

        for i in self.probe.keys():
            self.probe_diff[i] = {}

            for j in self.probe[i].keys():
                self.probe_diff[i][j] = spectrum.FID(self.probe[i][j].x, \
                                                     self.probe[i][np.mod(j,4)].y                        
                                                     - self.probe[i][j].y)

    def calc_iq_specs(self, probe):
        
        iqspecs = {}

        for w in xrange(len(self.variable)):
            amp = self.variable[w]
            deg0 = w * 4.0
            deg90 = deg0 + 1
            deg180 = deg0 + 2
            deg270 = deg0 + 3

            x = probe['channel%d' % self.channels[0]][deg0].x
            y = np.zeros(len(x))
            y += probe['channel%d' % self.channels[0]][deg0].y
            y -= probe['channel%d' % self.channels[0]][deg180].y
            if len(self.channels) > 1:
                y += probe['channel%d' % self.channels[1]][deg90].y
                y -= probe['channel%d' % self.channels[1]][deg270].y
                y = y / 4.0
            else:
                y = y / 2.0

            spec_i = spectrum.FID(x, y)


            x = probe['channel%d' % self.channels[0]][deg0].x
            y = np.zeros(len(x))
            y -= probe['channel%d' % self.channels[0]][deg90].y
            y += probe['channel%d' % self.channels[0]][deg270].y
            if len(self.channels) > 1:
                y += probe['channel%d' % self.channels[1]][deg0].y
                y -= probe['channel%d' % self.channels[1]][deg180].y
                y = y / 4.0
            else:
                y = y / 2.0

            spec_q = spectrum.FID(x, y)

            iqspecs[amp] = spectrum.IQSpectrum(spec_i.x, 
                                               [spec_q.y,
                                                spec_i.y
                                                  ])

        return iqspecs


    def calc_amplitude_spec(self, window_function = 'Hann', time_start = 500.0e-9,
                        time_stop = 1.0e9, recalc = False):

        x_axis = sorted(self.iqspecs.keys())
        ref = x_axis[0]

        for i in x_axis:
            if recalc or not hasattr(self.iqspecs[i], 'spec_win_x'):
                self.iqspecs[i].calc_amplitude_spec(time_start = time_start,
                                                    time_stop = time_stop,
                                                    window_function =
                                                    window_function,
                                                    zero_filling = True
                                                   )

                self.specs[i] = spectrum.Spectrum(self.iqspecs[i].spec_win_x,
                                                  self.iqspecs[i].spec_win_y)

                self.fd_diff_specs[i] = spectrum.Spectrum(self.specs[i].x,
                                                          self.specs[ref].y \
                                                          - self.specs[i].y)

                self.diff_iqspecs[i].calc_amplitude_spec(time_start = time_start,
                                                         time_stop = time_stop,
                                                         window_function = window_function,
                                                         zero_filling = True
                                                        )

                self.diff_specs[i] = spectrum.Spectrum(self.diff_iqspecs[i].spec_win_x,
                                                       self.diff_iqspecs[i].spec_win_y)
 

    def save_specs(self, ftype = 'npy', overwrite = True):

        if ftype == 'npy':
            fext = '.npy'
        elif ftype == 'xydata':
            fext = '.dat'
        else:
            fext = '.dat'

        for i in self.iqspecs.keys():
            self.iqspecs[i].save('IQSpecs_' + self.fname \
                                 + '_%g%s' % (i, fext), self.wdir, ftype =
                                 ftype, overwrite = overwrite)
        for i in self.diff_iqspecs.keys():
            self.diff_iqspecs[i].save('Diff_IQSpecs_' + self.fname \
                                 + '_%g%s' % (i, fext), self.wdir, ftype =
                                      ftype, overwrite = overwrite)
        for i in self.specs.keys():
            self.specs[i].save(self.wdir + 'Specs_' + self.fname \
                                 + '_%g%s' % (i, fext), ftype = ftype, 
                               overwrite = overwrite)
        for i in self.fd_diff_specs.keys():
            self.fd_diff_specs[i].save(self.wdir + 'FD_Diff_Specs_' + self.fname \
                                       + '_%g%s' % (i, fext), ftype = ftype, 
                                       overwrite = overwrite)
        for i in self.diff_specs.keys():
            self.diff_specs[i].save(self.wdir + 'Diff_Specs_' + self.fname \
                                 + '_%g%s' % (i, fext), ftype = ftype,
                                   overwrite = overwrite)

    def load_specs(self, ftype = 'npy'):
        """
        Loads all post-processed spectra stored in the working directory.
        """
        if ftype == 'npy':
            fext = '.npy'
        elif ftype == 'xydata':
            fext = '.dat'
        else:
            fext = '.dat'

        iqspecs = [x for x in os.listdir(self.wdir) \
                   if x.startswith('IQSpecs_' + self.fname) \
                   and x.endswith(fext) ]
        diff_iqspecs = [x for x in os.listdir(self.wdir) \
                   if x.startswith('Diff_IQSpecs_' + self.fname) \
                   and x.endswith(fext) ]
        specs = [x for x in os.listdir(self.wdir) \
                   if x.startswith('Specs_' + self.fname) \
                   and x.endswith(fext) ]
        diff_specs = [x for x in os.listdir(self.wdir) \
                   if x.startswith('Diff_Specs_' + self.fname) \
                   and x.endswith(fext) ]

        idx_start = len('IQSpecs_' + self.fname) + 1
        for spec in iqspecs:
            i = float(spec[idx_start:-4])
            self.iqspecs[i] = spectrum.load_iqspectrum(self.wdir + spec,
                                                     ftype = ftype)
            print("Load: %s" % spec)

        idx_start = len('Diff_IQSpecs_' + self.fname) + 1
        for spec in diff_iqspecs:
            i = float(spec[idx_start:-4])
            self.diff_iqspecs[i] = spectrum.load_iqspectrum(self.wdir + spec,
                                                     ftype = ftype)
            print("Load: %s" % spec)

        idx_start = len('Specs_' + self.fname) + 1
        for spec in specs:
            i = float(spec[idx_start:-4])
            self.specs[i] = spectrum.load_spectrum(self.wdir + spec,
                                                     ftype = ftype)
            print("Load: %s" % spec)

        idx_start = len('Diff_Specs_' + self.fname) + 1
        for spec in diff_specs:
            i = float(spec[idx_start:-4])
            self.diff_specs[i] = spectrum.load_spectrum(self.wdir + spec,
                                                     ftype = ftype)
            print("Load: %s" % spec)
 
    def get_dependence(self, 
                       frequency, 
                       chirp_span = 2000.0,
                       chirp_pulse_length = 0.2,
                       span = 10.0, 
                       key = None, 
                       rms_test_range = None,
                       time_correction = True,
                      ):
        """
        Create a spectrum which probes (I - I0) / I0 as a function of the
        key -> delay/width
        """

        # calculate time-correction (additional delay due to chirp-pulse length)
        if time_correction:
            chirp_delay = ( (float(chirp_span) + frequency) / \
                           float(2.0 *chirp_span) ) * chirp_pulse_length
        else:
            chirp_delay = 0.0

        if key is None:
            key = frequency

        x_axis = sorted(self.specs.keys())
        ref = x_axis[0]
        last = x_axis[-1]
        x = []
        y = []
        dy = []
        freq_min = 1.0e6 * (frequency - 0.5 * span)
        freq_max = 1.0e6 * (frequency + 0.5 * span)

        # determine position of the maximum around the rest frequency
        # use only max. intensity and not integrated intensity, because
        # hfs structure / blended lines would perturb the result
        idx_max = self.specs[ref].get_maximum_position(xmin = freq_min, 
                                                       xmax = freq_max, 
                                                       unit = 'idx')
        #max1 = self.specs[ref].get_maximum(freq_min, freq_max)

        # determine noise level (background = noise)
        # the noise is determined from the deference spectrum of the last
        # and reference spectrum, which is the pure noise spectrum if both
        # signals would be exaclty the same. 
        # The background level (there can be closely neighbored lines) has 
        # to be determined separately (to correct the peak intensity).

        if rms_test_range is not None:
            print("RMS-Test-Range:")
            print(rms_test_range)
            fmin = rms_test_range[0] * 1.0e6
            fmax = rms_test_range[1] * 1.0e6
            # automated determination of background signal could be quite,
            # wrong, so it might be better to not correct the background now.
#            background = self.specs[ref].get_rms_noise(xmin = fmin,\
#                                                       xmax = fmax)
            background = 0.0 
            rms_noise_ds = self.diff_specs[last].get_rms_noise(xmin = fmin,\
                                                               xmax = fmax)
            rms_noise = self.fd_diff_specs[last].get_rms_noise(xmin = fmin, \
                                                               xmax = fmax)           
        else:
            rms_noise = self.fd_diff_specs[last].get_rms_noise()
            background = 0.0
            rms_noise_ds = 0.0 #self.get_rms_noise()

        # determine intensity (max intensity - background)
        max1 = self.specs[ref].y[idx_max] - background

        for i in x_axis:
            if i == ref:
                x.append(i)
            else:
                x.append(i + chirp_delay)
            #max2 = self.specs[i].get_maximum(freq_min, freq_max)
            max2 = self.specs[i].y[idx_max] - background
            y.append( (max1 - max2) / max1 )
            # dy.append( np.sqrt(2) * np.abs(rms_noise / max1) )
            dy.append(np.abs(rms_noise / max1))
 
        self.fd_dependence_spectrum[key] = spectrum.Spectrum(x, y)
        self.fd_dependence_spectrum[key].dy = np.array(dy)


        xdiff = []
        ydiff = []

        for i in x_axis:
#            if rms_test_range is not None:
#                rms_noise_ds = self.diff_specs[i].get_rms_noise(xmin = fmin, 
#                                                                xmax = fmax)
            if i == ref:
                xdiff.append(i)
            else:
                xdiff.append(i + chirp_delay)
            # max_diff = self.diff_specs[i].get_maximum(freq_min, freq_max)
            max_diff = self.diff_specs[i].y[idx_max] - rms_noise_ds
            ydiff.append(max_diff / max1 )

        self.td_dependence_spectrum[key] = spectrum.Spectrum(xdiff, ydiff)
        self.td_dependence_spectrum[key].dy = np.array(dy)

        # finally the dependence is created from the frequency domain spectra,
        # except for the width dependence of the pumped transition (and also for
        # the delay dependence if the intensity is above 20 %) ,because the
        # phase information is lost (important due to population inversion
        # info).
        # The time domain spectra always have some noise background which is
        # removed in the frequency domain (substraction of two frequency spectra
        # with same noise.
        self.dependence_spectrum[key] = \
                spectrum.Spectrum(self.fd_dependence_spectrum[key].x,
                                  self.fd_dependence_spectrum[key].y)
        self.dependence_spectrum[key].dy = np.array(dy)

        if key == self.transition_pumped:
            for i in xrange(len(self.widths)):
                self.dependence_spectrum[key].y[i] = \
                        self.td_dependence_spectrum[key].y[i]
            for i in xrange(len(self.delays)):
                j = len(self.widths) + i
                if self.td_dependence_spectrum[key].y[j] \
                   > 0.2:
                    self.dependence_spectrum[key].y[j] = \
                            self.td_dependence_spectrum[key].y[j]

    def create_dependences(self, 
                           lo_frequency, 
                           probe_span = 10.0, 
                           chirp_span = 2000.0,
                           chirp_pulse_length = 0.2,
                           time_correction = True,
                          ):
        """
        Create the dependence files for all ammonia frequencies listed above.
        """
        for i in NH3_DATA:
            freq = round(NH3_DATA[i]['freq'] - lo_frequency, 3)
            if np.abs(freq) < chirp_span:
                if 'rmstest' in NH3_DATA[i]:
                    rms_from = NH3_DATA[i]['rmstest'][0] - lo_frequency
                    rms_to= NH3_DATA[i]['rmstest'][1] - lo_frequency
                    self.get_dependence(freq, 
                                        chirp_span = chirp_span,
                                        chirp_pulse_length = chirp_pulse_length,
                                        span = probe_span, 
                                        key = i,
                                        rms_test_range = (rms_from, rms_to),
                                        time_correction = time_correction,
                                       )
                else:
                    self.get_dependence(freq, 
                                        chirp_span = chirp_span,
                                        chirp_pulse_length = chirp_pulse_length,
                                        span = probe_span, 
                                        key = i,
                                        time_correction = time_correction,
                                       )

    def correct_all_dependences(self, 
                            chirp_pulse_length = 0.2, 
                            chirp_freq_start = -2500.0,
                            chirp_span = 5000.0, 
                            chirp_raise_time = 0.0005,
                            lo_frequency = 22000.0,
                            pump_raise_time = 0.0005,
                            pump_fall_time = 0.0005
                            ):
        """
        """
        for key in self.dependence_spectrum:

            self.correct_dependences(key, 
                                     chirp_pulse_length = chirp_pulse_length, 
                                     chirp_freq_start = chirp_freq_start,
                                     chirp_span = chirp_span,
                                     chirp_raise_time = chirp_raise_time,
                                     lo_frequency = lo_frequency,
                                     pump_raise_time = pump_raise_time,
                                     pump_fall_time = pump_fall_time)

    def correct_dependences(self,
                            key, 
                            chirp_pulse_length = 0.2, 
                            chirp_freq_start = -2500.0,
                            chirp_span = 5000.0, 
                            chirp_raise_time = 0.0005,
                            lo_frequency = 22000.0,
                            pump_raise_time = 0.0005,
                            pump_fall_time = 0.0005
                            ):
        """
        """
        # determine correction of times, based on chirp shapes and transition
        # frequencies (time between pump and probe - resonance)
        delay_corr = get_delay_correction(key, 
                                          chirp_freq_start = chirp_freq_start,
                                          chirp_pulse_length = chirp_pulse_length, 
                                          chirp_span = chirp_span,
                                          chirp_raise_time = chirp_raise_time,
                                          lo_frequency = lo_frequency,
                                          pump_raise_time = pump_raise_time,
                                          pump_fall_time = pump_fall_time)
        for i in xrange(len(self.td_dependence_spectrum[key].x)):
            # correct time axis of dependence spectra during excitation (add
            # additional width due to finit raise and fall times.)
            if (self.dependence_spectrum[key].x[i] <= max(self.widths) \
                and self.dependence_spectrum[key].x[i]>0.0):

                self.td_dependence_spectrum[key].x[i] = \
                        self.td_dependence_spectrum[key].x[i] + delay_corr[1]
                self.fd_dependence_spectrum[key].x[i] = \
                        self.fd_dependence_spectrum[key].x[i] + delay_corr[1]
                self.dependence_spectrum[key].x[i] = \
                        self.dependence_spectrum[key].x[i] + delay_corr[1]


            # correct y-value to account for the decay between pump pulse and
            # probe resonance. 
            if key not in self.delay_fits.keys():
                continue

            self.td_dependence_spectrum[key].y[i] = \
                    self.td_dependence_spectrum[key].y[i] * \
                    get_intensity_correction_factor(self.delay_fits[key]['a'],\
                             delay_corr[0])
            self.fd_dependence_spectrum[key].y[i] = \
                    self.fd_dependence_spectrum[key].y[i] * \
                    get_intensity_correction_factor(self.delay_fits[key]['a'],\
                             delay_corr[0])
            self.dependence_spectrum[key].y[i] = \
                    self.dependence_spectrum[key].y[i] * \
                    get_intensity_correction_factor(self.delay_fits[key]['a'],\
                             delay_corr[0])



    def save_dependences(self, fname_adx = '', overwrite = True):
        """
        Save all spectra of dependence - plots.
        """
        for i in self.dependence_spectrum:
            self.dependence_spectrum[i].save(self.wdir + "Dependence_" \
                                             + fname_adx + self.fname
                                             + "_Probe_%s.dat" % i, 
                                             overwrite = overwrite)
            self.td_dependence_spectrum[i].save(self.wdir + "TimeDomain_Dependence_" \
                                                + fname_adx + self.fname +
                                                "_Probe_%s.dat" % i,
                                               overwrite = overwrite)
            self.fd_dependence_spectrum[i].save(self.wdir + "FreqDomain_Dependence_" \
                                                + fname_adx + self.fname +
                                                "_Probe_%s.dat" % i,
                                               overwrite = overwrite)


    def load_dependences(self):
        """
        Load all dependence spectra from files.
        """
        wdir = self.wdir
        fname = self.fname

        probes = [x for x in os.listdir(wdir) \
                  if x.startswith( 'Dependence_' + fname ) \
                  and x.endswith('.dat') ]
        keys = [x.replace('Dependence_' + fname + '_Probe_',
                          '').replace('.dat','') for x in probes]
        for i in keys:
            try:
                self.dependence_spectrum[i] = \
                        spectrum.load_spectrum(self.wdir + "Dependence_" \
                                               + self.fname + "_Probe_%s.dat" %
                                               i, ftype = 'xydata')
            except:
                print("Could not load Dep-Spectrum for tranistion %s" % i)
                pass
            try:
                self.td_dependence_spectrum[i] = \
                        spectrum.load_spectrum(self.wdir + "TimeDomain_Dependence_"\
                                               + self.fname + "_Probe_%s.dat" %
                                               i, ftype = 'xydata')
            except:
                print("Could not load TD-Dep-Spectrum for tranistion %s" % i)
                pass
            try:
                self.fd_dependence_spectrum[i] = \
                        spectrum.load_spectrum(self.wdir + "FreqDomain_Dependence_"\
                                               + self.fname + "_Probe_%s.dat" %
                                               i, ftype = 'xydata')
            except:
                print("Could not load FD-Dep-Spectrum for tranistion %s" % i)
                pass
                                                                 

    def get_rms_noise(self, freq_start=180.0e6, freq_stop=200.0e6):
        """
        Determines the rms noise of the reference spectrum in the defined
        frequency regime.
        """
        return self.specs[0].get_rms_noise(freq_start, freq_stop)

    def save_fits(self):
        """
        Saves a report with fit details.
        """
        f = open(self.wdir + "Fit_Report_" + self.fname +".fit", "w")

        if not hasattr(self, "pi_pulse_pump"):
            self.determine_pi_pulse()

        f.write("\n\nTime-Pi-Pulse: %lf\n\n" % self.pi_pulse_pump)

        f.write("Results of Width Fits\n")
        f.write("y = b ( 1 - exp(ax) ) \n")
        f.write("--------------------------------\n")
        f.write(" Transition pumped: %s \n" % self.transition_pumped)
        f.write("\n\n %10s %23s %23s %23s \n" % ("Trans.", 
                                            "a",
                                            "b",
                                            "c"
                                           ))


        for i in self.width_fits:
            f.write("%10s %10.4g (%10.4g) %10.4g (%10.4g) %10.4g (%10.4g) \n" % (i,
                                           self.width_fits[i]['a'],
                                           self.width_fits[i]['err_a'],
                                           self.width_fits[i]['b'],
                                           self.width_fits[i]['err_b'],
                                           self.width_fits[i]['c'],
                                           self.width_fits[i]['err_c']
                                          ))
            self.width_fits[i]['data'].save(self.wdir + "Dependence_fit_width_" + self.fname +
                                      "_Probe_%s.dat" % i, overwrite = True)

        f.write("\n\n\n")
        f.write("Results of Delay Fits\n")
        f.write("y = exp(a x + b) ) \n")
        f.write("--------------------------------\n")
        f.write(" Transition pumped: %s \n" % self.transition_pumped)
        f.write("\n\n %10s %23s %23s %s \n" % ("Trans.", 
                                               "a",
                                               "b",
                                               "exp(b)"
                                              ))


        for i in self.delay_fits:
            f.write("%10s %10.4g (%10.4g)  %10.4g (%10.4g)  %10.4g \n" % (i,
                                                                          self.delay_fits[i]['a'],
                                                                          self.delay_fits[i]['err_a'],
                                                                          self.delay_fits[i]['b'],
                                                                          self.delay_fits[i]['err_b'],
                                                                          np.exp(self.delay_fits[i]['b'])
                                                                         ))
            self.delay_fits[i]['data'].save(self.wdir + "Dependence_fit_delay_" + self.fname +
                                      "_Probe_%s.dat" % i, overwrite = True)


        f.close()


    def fit_dependencies(self, width_start, width_stop, delay_start,
                         delay_stop, start_at_pi_pulse = False):
        """
        Fit dependencies for all transitions.
        """
        for i in self.dependence_spectrum:
            self.fit_width_dependency(i, width_start, width_stop,
                                      start_at_pi_pulse = start_at_pi_pulse)
            self.fit_delay_dependency(i, delay_start, delay_stop)
        print("Fit done")

    def fit_width_dependency(self, key, start = 0.0, stop = 1.0e6, function =
                             'decay', start_at_pi_pulse = False):
        """
        Fits the data in the dependency - spectrum.
        """
        s = self.dependence_spectrum[key]

        if start_at_pi_pulse:
            try:
                start = self.pi_pulse_pump
            except:
                print("Pi-Pulse not determined yet. Start time will be used \
                      instead")

        # determine wether the population increases or decreases
        avg_val = np.average(s.y)
        if avg_val > 0.0:
            offset = max(s.y)
            direction = 'up'
        else:
            offset = min(s.y)
            direction = 'down'

        xx = []
        yy = []

        for i in xrange(len(s.x)):
            if s.x[i] > start and s.x[i] < stop:
                if function == 'decay':
                    yy.append(s.y[i])
                else:
                    y = 1.0 - s.y[i] / offset
                    if y > 0.0:
                        yy.append(np.log(y))
                xx.append(s.x[i])

        xx = np.array(xx)
        yy = np.array(yy)

        if function == 'decay':
            a = fit.Parameter(value = -0.5, locked = False)
            b = fit.Parameter(value = offset, locked = False)
            c = fit.Parameter(value = 0.0, locked = False)
            func = lambda x: decay(x, a(), b(), c())
            res = fit.fit(func, [a, b, c], yy, xx, output = 'param')
            c = res[0][2]
            err_c = res[1][2]
        else:
            res = fit.fit_linear(y = yy, x = xx, init_b = 0.0, init_a = -1.0,
                                 output = 'param')
            c = 0.0
            err_c = 0.0

        a = res[0][0]
        b = res[0][1]
        err_a = res[1][0]
        err_b = res[1][1]

        plot_x = np.array(self.delays)

        if function == 'decay':
            ydata = decay(plot_x, a, b, c)
        else:
            ydata = fit.linear(plot_x, a, b)
            ydata = offset * (1.0 - np.exp(ydata))
        fitspec = spectrum.Spectrum(plot_x, ydata)

        self.width_fits[key] = {'a': a, 'b': b, 'c': c, 'offset': offset, 'data':
                                fitspec, 'err_a': err_a, 'err_b': err_b,
                                'err_c': err_c}
        return a, b, ydata, c, err_a, err_b, err_c

    def fit_delay_dependency(self, key, start = 0.0, stop = 1.0e6, function =
                             'log'):
        """
        Fits the delay data in the dependency - spectrum.
        """
        s = self.dependence_spectrum[key]

        # determine wether the population increases or decreases
        avg_val = np.average(s.y)
        # determine the zero - position of the delay
        pump_length = self.widths[-1]
        idx_delay_zero = len(self.widths) - 1

        if avg_val > 0.0:
            fac = 1.0
        else:
            fac = -1.0

        xx = []
        yy = []

        for i in xrange(idx_delay_zero, len(s.x)):
            delay = s.x[i] - pump_length
            if delay >= start and delay < stop:
                if function == 'decay':
                    yy.append(s.y[i])
                    xx.append(delay)
                else:
                    if fac * s.y[i] > 0:
                        yy.append(np.log(fac * s.y[i]))
                        xx.append(delay)


        xx = np.array(xx)
        yy = np.array(yy)
        plot_x = np.array(self.delays)
        if key == '11':
            print("pump-length:", pump_length)
            print("xx=", xx)
            print("yy=", yy)
            print("widths=", self.widths)
            print("delays=", self.delays)

        if len(xx) < 2:
            print("Not enough data points for key: %s" % key)
            return 0.0, 0.0, []

        if function == 'decay':
            a = fit.Parameter(value = -0.5, locked = False)
            b = fit.Parameter(value = yy[0], locked = False)
            func = lambda x: b() * np.exp( a() * x)
            res = fit.fit(func, [a,b], yy, xx, output = 'param')
        else:
            res = fit.fit_linear(y = yy, x = xx, init_b = yy[0], init_a = -1.0,
                             output = 'param')

        a = res[0][0]
        b = res[0][1]
        err_a = res[1][0]
        err_b = res[1][1]
        if function == 'decay':
            ydata = b * np.exp(a * xx)
        else:
            ydata = fit.linear(xx, a, b)
            ydata = np.exp(ydata)
        fitspec = spectrum.Spectrum(xx + pump_length, fac * ydata)

        self.delay_fits[key] = {'a': a, 'b': b, 'err_a': err_a, 'err_b': err_b, 'data': fitspec}
        return a, b, ydata, err_a, err_b


    def determine_pi_pulse(self):

        if not hasattr(self, 'transition_pumped'):
            print("You have to specify a transition that has been pumped \
                    (e.g. '31')")
            return

        s = self.td_dependence_spectrum[self.transition_pumped]
        # determine time at which the signal is greatest
        idx_max = s.y.argmax()
        tp = s.x[idx_max]

        if s.y[idx_max] < 1.0:
            print("Pi - Pulse not clearly identified (No phase change).\n \
                    Damping probably to strong!")

        self.pi_pulse_pump = tp

        return tp


    def create_fitdata_file(self, filename, pressure, transitions = None):
        """
        Create a datafile for the colfit routine
        """
        if not hasattr(self, 'transition_pumped'):
            print("You have to specify a transition that has been pumped \
                    (e.g. '31')")
            return

        ex_up = NH3_DATA[self.transition_pumped]['up']
        ex_low = NH3_DATA[self.transition_pumped]['low']

        f = open(filename + '_fit.dat', 'w')
        if transitions is not None:
            keys = transitions
        else:
            keys = self.dependence_spectrum

        for i in keys:
            up = NH3_DATA[i]['up']
            low = NH3_DATA[i]['low']

            for j in xrange(len(self.dependence_spectrum[i].x)):
                t = self.dependence_spectrum[i].x[j]
#                if up == ex_up and low == ex_low:
#                    y = self.td_dependence_spectrum[i].y[j]
#                    dy = self.td_dependence_spectrum[i].dy[j]
#                else:
#                    y = self.dependence_spectrum[i].y[j]
#                    dy = self.dependence_spectrum[i].dy[j]
                y = self.dependence_spectrum[i].y[j]
                dy = self.dependence_spectrum[i].dy[j]


                f.write('%d  %d  %d  %d  %g %g %g %g \n' % \
                        (ex_up,
                         ex_low,
                         up,
                         low,
                         pressure,
                         t * 1.0e-6,
                         y,
                         dy
                        ))

        f.close()


def copy_datafiles_for_colfit(src_dir, dst_dir):

    pressures = {}
    # go to subdirectories
    for subdir in os.listdir(src_dir):
        subdir = src_dir + subdir
        if os.path.isdir(subdir):
           # loop different amplitudes
           try:
               ms = eval(open(subdir + '/List_Measurements').read().strip())
           except:
               ms = {}
           for ampdir in glob.glob(subdir + '/*mV'):
               amp = os.path.basename(ampdir)
               colfitfiles = glob.glob(ampdir + '/avg/*colfit*')
               cfiles = {}
               for colfile in colfitfiles:
                   cfile = os.path.basename(colfile)
                   if cfile[:4] == 'Pump':
                       pump = cfile[4:6]
                   else:
                       pump = None
                   cfiles[pump] = colfile
               # get pressures
               for pumpdir in glob.glob(ampdir + '/Pump*'):
                   if not os.path.isdir(pumpdir):
                       continue
                   pump = os.path.basename(pumpdir)[4:]
                   for direc in ['increasing','decreasing']:
                       pressure_file = pumpdir \
                               + '/%s/Pump%s_%s_pressure.dat' \
                               % (direc,pump,direc)

                       # load pressure file
                       try:
                           pfile = open(pressure_file)
                           for line in pfile:
                               info = line.split()
                               number_of_scans = int(info[0]) + 1
                               date = info[1]
                               time = info[2]
                               p1 = info[3]
                               p2 = info[4]
                           pfile.close()
                           if pump in cfiles:
                               cfile = cfiles[pump]
                           else:
                               cfile = None
                           print('%s_%s_p%s' % (pump, direc[:3], amp))
                           pressures['%s_%s_%s_%s' \
                                     % (subdir, amp, pump, direc[:3])] = \
                                   {'pump': pump,
                                    'amp': amp,
                                    'p1': p1,
                                    'p2': p2,
                                    'num_avg': number_of_scans,
                                    'date': date,
                                    'time': time,
                                    'direction': direc,
                                    'dir': subdir,
                                    'fitfile': cfile,
                                    'pump_length': ms['%s_%s_p%s' % (pump,
                                                                     direc[:3],
                                                                     amp.replace('mV',''))]['pump_pulse_widths'][-1]
                                   }
                       except Exception as e:
                           print("Could not process %s" % pressure_file)
                           print(e)
                           continue
    # copy files
    for i in pressures:
        infile = pressures[i]['fitfile']
        if infile is None:
            continue
        fin = open(infile)
        # create mapping of J,K for ammonia
        levels = {}
        for level in NH3_DATA:
            levels[NH3_DATA[level]['low']] = {'j': int(level[0]), 
                                              'k': int(level[1]),
                                              'parity': '-'
                                             }
            levels[NH3_DATA[level]['up']] = {'j': int(level[0]),
                                             'k': int(level[1]),
                                             'parity': '+'
                                            }
        pump = pressures[i]['pump']
        amp = pressures[i]['amp']
        date = pressures[i]['date']
        try:
            # remove mV and convert to float
            amp_factor = float(amp[:-2]) / 1000.0

            # estimate output power (after power amplifier (x400)
            power = np.round((2.0 * amp_factor / np.sqrt(8))**2 / 50.0,4) * 400.0
        except:
            print('Amplification cannot be determined')

        p_s = int(float(pressures[i]['p2']) * 1000.0)
        fout = open(dst_dir + '%s_%s_%s_%s.colfit' % (pump, amp, p_s, date),'w')
        fout.write('# Excitation_Length = %.4g \n' % (1.0e-6 *
                                                     pressures[i]['pump_length']))
        fout.write('# Pump_Amplitude_Factor = %.4g \n' % (amp_factor))
        fout.write('# Pump_Power = %.4g \n' % power)
        # fout.write('# LO_Frequency = %lf \n' % lo_frequency)
        fout.write('# Measurement_Date = %s \n' % date)

        for line in fin:
            data = line.strip().split()
            # copy only files with dk = 0 and dj < 2
            if levels[int(data[0])]['k'] != levels[int(data[2])]['k']:
                continue
            if abs(levels[int(data[0])]['j'] - levels[int(data[2])]['j']) > 1:
                continue

            if len(data) == 8:
                fout.write(" %2d  %2d  %2d  %2d  %8.4g  %12.5g  %12.5g  %12.5g\n" \
                           % (int(data[0]),
                              int(data[1]),
                              int(data[2]),
                              int(data[3]),
                              float(pressures[i]['p2']), #float(data[4]),
                              float(data[5]),
                              float(data[6]),
                              float(data[7])))
            else:
                fout.write(" %2d  %2d  %2d  %2d  %8.4g  %12.5g  %12.5g  %12.5g\n" \
                           % (int(data[0]),
                              int(data[1]),
                              int(data[2]),
                              int(data[3]),
                              float(pressures[i]['p2']), #float(data[4]),
                              float(data[5]),
                              float(data[6])))

        fin.close()
        fout.close()
    return pressures


def collect_fit_reports(src_dir, time_start = 7.0e-7, time_stop = 6.0e-6):

    pressures = {}
    # go to subdirectories
    for subdir in os.listdir(src_dir):
        subdir = src_dir + subdir
        # try to determine lo - frequency
        try:
            for i in subdir.split('_'):
                if i[:2] == 'lo':
                    lo_freq = float(i[2:])
        except Exception as e:
            print(e)
            
            lo_freq = None

        if os.path.isdir(subdir):
           # loop different amplitudes
           for ampdir in glob.glob(subdir + '/*mV'):
               amp = os.path.basename(ampdir)
               reportfiles = glob.glob(ampdir + '/avg/Fit_Report_pump*')
               rfiles = {}
               for repfile in reportfiles:
                   rfile = os.path.basename(repfile)
                   if rfile[:15] == 'Fit_Report_pump':
                       pump = rfile[15:17]
                   else:
                       pump = None
                   rfiles[pump] = repfile
               # get pressures
               for pumpdir in glob.glob(ampdir + '/Pump*'):
                   if not os.path.isdir(pumpdir):
                       continue
                   pump = os.path.basename(pumpdir)[4:]
                   for direc in ['increasing','decreasing']:
                       pressure_file = pumpdir \
                               + '/%s/Pump%s_%s_pressure.dat' \
                               % (direc,pump,direc)

                       # load pressure file
                       try:
                           pfile = open(pressure_file)
                           for line in pfile:
                               info = line.split()
                               number_of_scans = int(info[0]) + 1
                               date = info[1]
                               time = info[2]
                               p1 = info[3]
                               p2 = info[4]
                           pfile.close()
                           if pump in rfiles:
                               rfile = rfiles[pump]
                           else:
                               rfile = None

                           report = read_fit_report(rfile)
                           try:
                               tau = int(report['tau'] * 1000.0) / 1000.0 # round(report['tau'], 3)
                           except:
                               tau = 1.0
                           try: 
                               fid_report = get_fid_decay(ampdir, 
                                                      pump, 
                                                      width = tau,
                                                      time_start = time_start, 
                                                      time_stop = time_stop,
                                                      lo_freq = lo_freq, 
                                                      bw = 10.0,
                                                      direc = direc)
                               report['fid_fits'] = fid_report
                           except Exception as e:
                               print("Could not get fid report")
                               print(lo_freq)
                               print(e)

                           pressures['%s_%s_%s_%s' \
                                     % (subdir, amp, pump, direc[:3])] = \
                                   {'pump': pump,
                                    'amp': amp,
                                    'p1': p1,
                                    'p2': p2,
                                    'num_avg': number_of_scans,
                                    'date': date,
                                    'time': time,
                                    'direction': direc,
                                    'dir': subdir,
                                    'reportfile': rfile,
                                    'report': report
                                   }
                       except Exception as e:
                           print("Could not process %s" % pressure_file)
                           print(rfile)
                           print(e)
                           continue
    return pressures
 


def read_fit_report(fname):
    """
    Reads the fit report generated by the post-processing scripts.
    
    :param fname: Filename of the report
    :type fname: str
    """
    f = open(fname)
    report = {}
    width_fit_active = False
    delay_fit_active = False
    for line in f:
        line = line.strip().replace('(','').replace(')','')
        if len(line) == 0:
            continue
        data = line.split()
        if data[0] == 'Time-Pi-Pulse:':
            report['tau'] = float(data[1])
        if 'Transition pumped:' in line:
            report['pump'] = data[2]
        if 'Width Fits' in line:
            width_fit_active = True
            delay_fit_active = False
            report['width_fits'] = {}
        if 'Delay Fits' in line:
            width_fit_active = False
            delay_fit_active = True
            report['delay_fits'] = {}
        try:
            dummy = int(data[0])
        except:
            continue

        if len(data) == 7 and width_fit_active:
            res = {}
            res['probe'] = data[0]
            res['a'] = float(data[1])
            res['delta_a'] = float(data[2])
            res['b'] = float(data[3])
            res['delta_b'] = float(data[4])
            res['c'] = float(data[5])
            res['delta_c'] = float(data[6])
            report['width_fits'][data[0]] = res
        if len(data) == 6 and delay_fit_active:
            res = {}
            res['probe'] = data[0]
            res['a'] = float(data[1])
            res['delta_a'] = float(data[2])
            res['b'] = float(data[3])
            res['delta_b'] = float(data[4])
            res['exp_b'] = float(data[5])
            report['delay_fits'][data[0]] = res

    return report

def create_press_dependence(report, pump, probe, amp = None, 
                            save_plot = False,
                            gauge = 'baratron',
                            image_width = 800,
                            image_height = 600,
                           ):
    """
    Creates plot that show the decay constants vs. pressure.
    """
    pp_combi = []
    pp_baratron = []
    pad = []
    padd = []
    paw = []
    pawd = []
    offsets = []
    offsetsd = []

    for key in report:
        plot_dir = os.path.dirname(report[key]['dir'])
        for probe_key in set(list(report[key]['report']['width_fits'].keys()) +
                             list(report[key]['report']['delay_fits'].keys()) ):
            try:
                if report[key]['pump'] == pump and probe == probe_key:
                    if amp is not None and report[key]['amp'] == amp:
                        pp1 = float(report[key]['p1'])
                        pp2 = float(report[key]['p2'])
                        pa1 = -report[key]['report']['delay_fits'][probe]['a'] * 1.0e6
                        pda1 = -report[key]['report']['delay_fits'][probe]['delta_a'] * 1.0e6
                        pdb1 = report[key]['report']['delay_fits'][probe]['delta_b']
                        pa2 = -report[key]['report']['width_fits'][probe]['a'] * 1.0e6
                        pda2 = -report[key]['report']['width_fits'][probe]['delta_a'] * 1.0e6
                        offset_delay = float(report[key]['report']['delay_fits'][probe]['exp_b'])
                        offsetd_delay = pdb1 * offset_delay
                        tau = float(report[key]['report']['tau'])
                        pp_combi.append(pp1)
                        pp_baratron.append(pp2)
                        pad.append(pa1)
                        padd.append(pda1)
                        paw.append(pa2) 
                        pawd.append(pda2)
                        offsets.append(offset_delay)
                        offsetsd.append(offsetd_delay)
            except:
                pass

    if gauge == 'baratron':
        pp = pp_baratron
    else:
        pp = pp_combi
    paw_dict = {pp[i]:paw[i] for i in range(len(pp))} 
    pad_dict = {pp[i]:pad[i] for i in range(len(pp))}
    pawd_dict = {pp[i]:pawd[i] for i in range(len(pp))} 
    padd_dict = {pp[i]:padd[i] for i in range(len(pp))}
    offsets_dict = {pp[i]:offsets[i] for i in range(len(pp))}
    offsetsd_dict = {pp[i]:offsetsd[i] for i in range(len(pp))}
    pad_dict_o = collections.OrderedDict(sorted(pad_dict.items()))
    paw_dict_o = collections.OrderedDict(sorted(paw_dict.items()))
    padd_dict_o = collections.OrderedDict(sorted(padd_dict.items()))
    pawd_dict_o = collections.OrderedDict(sorted(pawd_dict.items()))
    offsets_dict_o = collections.OrderedDict(sorted(offsets_dict.items()))
    offsetsd_dict_o = collections.OrderedDict(sorted(offsetsd_dict.items()))
    pawx=[]
    pawy=[]
    for k, v in paw_dict_o.items():
        pawx.append(k)
        pawy.append(v)
    # and errors
    pawdx=[]
    pawdy=[]
    for k, v in pawd_dict_o.items():
        pawdx.append(k)
        pawdy.append(v)
 
    padx=[]
    pady=[]
    for k, v in pad_dict_o.items():
        padx.append(k)
        pady.append(v)
    # end errors
    paddx=[]
    paddy=[]
    for k, v in padd_dict_o.items():
        paddx.append(k)
        paddy.append(v)
    offset_x = []
    offset_y = []
    for k, v in offsets_dict_o.items():
        offset_x.append(k)
        offset_y.append(v)
    offsetd_x = []
    offsetd_dy = []
    for k, v in offsetsd_dict_o.items():
        offsetd_x.append(k)
        offsetd_dy.append(v)


    s_width = spectrum.Spectrum(pawx, pawy, dy = pawdy)
    s_delay = spectrum.Spectrum(padx,pady, dy = paddy)
    s_offset = spectrum.Spectrum(offset_x, offset_y, dy= offsetd_dy)

    # Fit dependence
    try:
        out_w = fit.fit_linear(s_width.y, x=s_width.x, output='param')
        pfitwx = np.linspace(0.0, np.max(s_width.x))
        pfitwy = out_w[0][0] * pfitwx + out_w[0][1]
        f_width = spectrum.Spectrum(pfitwx, pfitwy)
        out_d = fit.fit_linear(s_delay.y, x=s_delay.x, output='param')
        pfitdx = np.linspace(0.0, np.max(s_delay.x))
        pfitdy = out_d[0][0] * pfitdx + out_d[0][1]
        f_delay = spectrum.Spectrum(pfitdx, pfitdy)
        out_o = fit.fit_linear(s_offset.y, x=s_offset.x, output='param')
        pfitox = np.linspace(0.0, np.max(s_offset.x))
        pfitoy = out_o[0][0] * pfitox + out_o[0][1]
        f_offset = spectrum.Spectrum(pfitox, pfitoy)

    except Exception as e:
        print(e)
        out_w = None
        out_d = None
        out_o = None
        f_width = None
        f_delay = None
        f_offset = None

    # plot
    if save_plot:
        # Delay Plots
        filename = '%s/Pressure_dep_delay_%s_%s_%s.png' % (plot_dir, amp, pump, probe)
#        pl = spectrum.pg.plot(pfitdx * 1.0e-3, pfitdy, 
#                              title = "Pressure Dependence Delay \
#                              %s : %s  %s" % (amp, pump, probe))
        pl = spectrum.pg.PlotWidget()
#        pl.setXRange(0,1000)

        points = spectrum.pg.ErrorBarItem(x=s_delay.x * 1.0e-3, y = s_delay.y,
                                          top = s_delay.dy, bottom = s_delay.dy, 
                                          left = 0.0000015, right = 0.0000015)
        pl.addItem(points)

        labelStyle = {'color': '#FFF', 'font-size': '14pt'}
#        pl.show()
        pl.setLabel('bottom', 'Pressure', **labelStyle)
        pl.setLabel('left', 'Decay rate', **labelStyle)
        pl.setLabel('bottom', units = 'bar')
        pl.setLabel('left', units = 'Hz')
#        text = spectrum.pg.TextItem(text = "gamma = %10.2lf +/- %-10.2lf MHz / mbar" % \
#                                    (out_d[0][0] * 1.0e-6, out_d[1][0] * 1.0e-6), 
#                                    anchor = (0.0, 0.0)
#                                   )
#        text = spectrum.pg.TextItem( border='w', fill =(0,0,255))
#        text.setHtml('<div style="text-align: center"><span style="color:#FFF;">Text</span></div>')

#        text.setPos(0.6 * max(pfitdx * 1.0e-3), 0.9 * pfitdy.min())
#        pl.addItem(text)
#        text.setPos(0.0, pfitdy.max())
        pl.resize(2000,1000)
        pl.plot(pfitdx * 1.0e-3, pfitdy)
#        pl.setXRange(0,1000)
        pl.setVisible(True)
        pl.setVisible(False)
        exporter = exporters.ImageExporter(pl.plotItem)
#        exporter.parameters()['width'] = 1000
        exporter.params.param('width').setValue(image_width,
                                                blockSignal=exporter.widthChanged)
        exporter.params.param('height').setValue(image_height,
                                                 blockSignal=exporter.heightChanged)
 
        exporter.export(filename)
        pl.setVisible(True)
        del(pl)

        # Widths Plots
        filename = '%s/Pressure_dep_width_%s_%s_%s.png' % (plot_dir, amp, pump, probe)
#        pl = spectrum.pg.plot(pfitdx * 1.0e-3, pfitdy, 
#                              title = "Pressure Dependence Delay \
#                              %s : %s  %s" % (amp, pump, probe))
        pl = spectrum.pg.PlotWidget()
#        pl.setXRange(0,1000)

        points = spectrum.pg.ErrorBarItem(x=s_width.x * 1.0e-3, y = s_width.y,
                                          top = s_width.dy, bottom = s_width.dy, 
                                          left = 0.0000015, right = 0.0000015)
        pl.addItem(points)

        labelStyle = {'color': '#FFF', 'font-size': '14pt'}
#        pl.show()
        pl.setLabel('bottom', 'Pressure', **labelStyle)
        pl.setLabel('left', 'Decay rate', **labelStyle)
        pl.setLabel('bottom', units = 'bar')
        pl.setLabel('left', units = 'Hz')
#        text = spectrum.pg.TextItem(text = "gamma = %10.2lf +/- %-10.2lf MHz / mbar" % \
#                                    (out_d[0][0] * 1.0e-6, out_d[1][0] * 1.0e-6), 
#                                    anchor = (0.0, 0.0)
#                                   )
#        text = spectrum.pg.TextItem( border='w', fill =(0,0,255))
#        text.setHtml('<div style="text-align: center"><span style="color:#FFF;">Text</span></div>')

#        text.setPos(0.6 * max(pfitdx * 1.0e-3), 0.9 * pfitdy.min())
#        pl.addItem(text)
#        text.setPos(0.0, pfitdy.max())
        pl.resize(2000,1000)
        pl.plot(pfitwx * 1.0e-3, pfitwy)
#        pl.setXRange(0,1000)
        pl.setVisible(True)
        pl.setVisible(False)
        exporter = exporters.ImageExporter(pl.plotItem)
#        exporter.parameters()['width'] = 1000
        exporter.params.param('width').setValue(image_width,
                                                blockSignal=exporter.widthChanged)
        exporter.params.param('height').setValue(image_height,
                                                 blockSignal=exporter.heightChanged)
  
        exporter.export(filename)
        pl.setVisible(True)
        del(pl)

        # Offset Plots
        filename = '%s/Pressure_dep_offset_%s_%s_%s.png' % (plot_dir, amp, pump, probe)
#        pl = spectrum.pg.plot(pfitdx * 1.0e-3, pfitdy, 
#                              title = "Pressure Dependence Delay \
#                              %s : %s  %s" % (amp, pump, probe))
        pl = spectrum.pg.PlotWidget()
#        pl.setXRange(0,1000)

        points = spectrum.pg.ErrorBarItem(x=s_offset.x * 1.0e-3, y = s_offset.y,
                                          top = s_offset.dy, bottom = s_offset.dy, 
                                          left = 0.0000015, right = 0.0000015)
        pl.addItem(points)

        labelStyle = {'color': '#FFF', 'font-size': '14pt'}
#        pl.show()
        pl.setLabel('bottom', 'Pressure', **labelStyle)
        pl.setLabel('left', 'Offset (delta I / I)', **labelStyle)
        pl.setLabel('bottom', units = 'bar')
        pl.resize(2000,1000)

        pl.plot(pfitox * 1.0e-3, pfitoy)
#        pl.setXRange(0,1000)
        pl.setVisible(True)
        pl.setVisible(False)
        exporter = exporters.ImageExporter(pl.plotItem)
#        exporter.parameters()['width'] = 1000
        exporter.params.param('width').setValue(image_width,
                                                blockSignal=exporter.widthChanged)
        exporter.params.param('height').setValue(image_height,
                                                 blockSignal=exporter.heightChanged)
 
        exporter.export(filename)
        pl.setVisible(True)
        del(pl)

    return s_width, s_delay, f_width, f_delay, f_offset, out_w, out_d, out_o

def create_press_dependence_fid_decay(report, pump,  
                                      amp = None, 
                                      save_plot = False,
                                      gauge = 'baratron',
                                      image_width = 800,
                                      image_height = 600,
                           ):
    """
    Creates plot that show the decay constants vs. pressure.
    """
    # data for (1/T1 + 1/T2) FID decay
    dfa = {} # FID Decay Data for Pressure dependence 
    dfad = {} # and its uncertainty

    for key in report:
        plot_dir = os.path.dirname(report[key]['dir'])
        print("Plots will be saved in :%s" % plot_dir)
        if report[key]['pump'] == pump and report[key]['amp'] == amp:
            if gauge == 'baratron':
                dfa[report[key]['p2']] = \
                        report[key]['report']['fid_fits']['decay_ref_filter']
                dfad[report[key]['p2']] = \
                        report[key]['report']['fid_fits']['decay_ref_filter_err']
            else:
                dfa[report[key]['p1']] = \
                        report[key]['report']['fid_fits']['decay_ref_filter']
                dfad[report[key]['p1']] = \
                        report[key]['report']['fid_fits']['decay_ref_filter_err']

    # Create a spectrum from fid decay fits
    x = []
    y = []
    dy = []
    for i in sorted(dfa.keys()):
        x.append(float(i))
        y.append(dfa[i])
        dy.append(dfad[i])
    s_fid = spectrum.Spectrum(x,y,dy = dy)

    # Fit dependence
    try:
        out_f = fit.fit_linear(s_fid.y, x=s_fid.x, output='param')
        pfitfx = np.linspace(0.0, np.max(s_fid.x))
        pfitfy = out_f[0][0] * pfitfx + out_f[0][1]
        f_fid = spectrum.Spectrum(pfitfx, pfitfy)
    except Exception as e:
        print(e)
        out_f = None
        f_fid = None

    # plot
    if save_plot:

        # save also data
        filename = '%s/Pressure_dep_fiddecay_%s_%s' % (plot_dir, amp, pump)
        s_fid.save(filename + '_exp.dat')
        f_fid.save(filename + '_fit.dat')
#
        # FID Decay Plots (1/T1 + 1/T2)
        filename = filename + '.png'
#        pl = spectrum.pg.plot(pfitdx * 1.0e-3, pfitdy, 
#                              title = "Pressure Dependence Delay \
#                              %s : %s  %s" % (amp, pump, probe))
        pl = spectrum.pg.PlotWidget()
#        pl.setXRange(0,1000)

        points = spectrum.pg.ErrorBarItem(x=s_fid.x * 1.0e-3, y = s_fid.y,
                                          top = s_fid.dy, bottom = s_fid.dy, 
                                          left = 0.0000015, right = 0.0000015)
        pl.addItem(points)

        labelStyle = {'color': '#FFF', 'font-size': '14pt'}
#        pl.show()
        pl.setLabel('bottom', 'Pressure', **labelStyle)
        pl.setLabel('left', 'Decay rate', **labelStyle)
        pl.setLabel('bottom', units = 'bar')
        pl.setLabel('left', units = 'Hz')
        pl.resize(2000,1000)
        pl.plot(pfitfx * 1.0e-3, pfitfy)
#        pl.setXRange(0,1000)
        pl.setVisible(True)
        pl.setVisible(False)
        exporter = exporters.ImageExporter(pl.plotItem)
#        exporter.parameters()['width'] = 1000
        exporter.params.param('width').setValue(image_width,
                                                blockSignal=exporter.widthChanged)
        exporter.params.param('height').setValue(image_height,
                                                 blockSignal=exporter.heightChanged)

        exporter.export(filename)
        pl.setVisible(True)
        del(pl)

    return s_fid, f_fid, out_f


def collect_press_dependence(report, save_plot = False, gauge = 'baratron'):
    """
    Calculates the table with all pressure dependences.
    """
    probes = []
    amps = []
    pumps = []
    for fkey in report:
        for pkey in set(list(report[fkey]['report']['width_fits'].keys()) \
                        + list(report[fkey]['report']['delay_fits'].keys())):
            probes.append(pkey)
        amps.append(report[fkey]['amp'])
        pumps.append(report[fkey]['pump'])
    probes = set(probes)
    amps = set(amps)
    pumps = set(pumps)

    pressure_report = {}
    for amp in amps:
        pressure_report[amp] = {}
        for pump in pumps:
            pressure_report[amp][pump] = {}

            try:
                data = create_press_dependence_fid_decay(report, 
                                                         pump,  
                                                         amp = amp, 
                                                         save_plot = save_plot,
                                                         gauge = gauge
                                                        )
                got_fid_decay = True
            except Exception as e:
                print(e)
                got_fid_decay = False


            for probe in probes:
                if pump[1] == probe[1] and np.abs(int(pump[0]) - int(probe[0])) < 2:
                    try:
                        swidth, sdelay, fwidth, fdelay, foffset, \
                                outwidth, outdelay, outoffset = \
                                create_press_dependence(report, 
                                                        pump, 
                                                        probe, 
                                                        amp = amp, 
                                                        save_plot = save_plot,
                                                        gauge = gauge
                                                       )
                        pressure_report[amp][pump][probe] = {
                            'spec_widths': swidth,
                            'spec_delays': sdelay,
                            'fit_widths': fwidth,
                            'fit_delays': fdelay,
                            'fit_offsets': foffset,
                            'out_widths': outwidth,
                            'out_delays': outdelay,
                            'out_offsets': outoffset,
                            'fwhm_widths': -outwidth[0][0] / np.pi,
                            'fwhm_delays':  -outdelay[0][0] / np.pi,
                            'fwhm_widths_error': outwidth[1][0] / np.pi,
                            'fwhm_delays_error': outdelay[1][0] / np.pi,
                            'rate_widths': -outwidth[0][0],
                            'rate_delays':  -outdelay[0][0],
                            'rate_widths_error': outwidth[1][0],
                            'rate_delays_error': outdelay[1][0]
                        }
                    except Exception as e:
                        print(amp, pump, probe)
                        print(e)
                        pass
            if got_fid_decay:
                pressure_report[amp][pump][pump]['spec_fid_decays'] = data[0]
                pressure_report[amp][pump][pump]['fit_fid_decays'] = data[1]
                pressure_report[amp][pump][pump]['out_fid_decays'] = data[2]
                pressure_report[amp][pump][pump]['rate_fid_decays'] = data[2][0][0]
                pressure_report[amp][pump][pump]['rate_fid_decays_error'] = \
                        data[2][1][0]
                pressure_report[amp][pump][pump]['fwhm_fid_decays'] = \
                        data[2][0][0] / np.pi
                pressure_report[amp][pump][pump]['fwhm_fid_decays_error'] = \
                        data[2][1][0] / np.pi

    return pressure_report


def print_summary_report(fname, report):

    f = open(fname, 'w')
    for key in report:
        str1 = '%10s %8.4lf %8.4lf ' % (report[key]['amp'],
                                        float(report[key]['p1']),
                                        float(report[key]['p2'])
                                       )
        for probe in set(list(report[key]['report']['width_fits'].keys()) +
                         list(report[key]['report']['delay_fits'].keys()) ):
            try:
                if report[key]['pump'][1] == probe[1] \
                   and np.abs( int(report[key]['pump'][0]) - int(probe[0])) < 2:
                    str2 = '%16.6lf %16.6lf %16.6lf ' % \
                            (report[key]['report']['width_fits'][probe]['a'],
                             report[key]['report']['width_fits'][probe]['b'],
                             report[key]['report']['width_fits'][probe]['c'])
                    str3 = '%16.6lf %16.6lf %16.6lf ' % \
                            (report[key]['report']['delay_fits'][probe]['a'],
                             report[key]['report']['delay_fits'][probe]['b'],
                             report[key]['report']['delay_fits'][probe]['exp_b'])
                    f.write("%3s %3s %s %s %s \n"  %  \
                            (report[key]['pump'], probe, str1, str2, str3))
            except:
                pass
    f.close()

def print_press_report(fname, report):
    """
    Prints the results of the pressure dependences to a file.
    """
    f =  open(fname, 'w')
    for amp in report.keys():
        for k in report[amp].keys():
            for j in report[amp][k].keys():
                # print only dk = 0 and dj = -1,0,1
                if k[1] == j[1] and np.abs(int(k[0]) - int(j[0])) < 2:
                    f.write("%5s %3s %3s %13.6g (%13.6g) %13.6g (%13.6g) " % \
                            (amp, k, j, report[amp][k][j]['fwhm_widths'],
                             report[amp][k][j]['fwhm_widths_error'],
                             report[amp][k][j]['fwhm_delays'],
                             report[amp][k][j]['fwhm_delays_error']))
                    f.write("%13.6g (%13.6g) %13.6g (%13.6g) " % \
                            (report[amp][k][j]['rate_widths'],
                             report[amp][k][j]['rate_widths_error'],
                             report[amp][k][j]['rate_delays'],
                             report[amp][k][j]['rate_delays_error']))
                if 'fwhm_fid_decays' in report[amp][k][j]:
                    f.write("%13.6g (%13.6g) " % \
                            (report[amp][k][j]['fwhm_fid_decays'],
                             report[amp][k][j]['fwhm_fid_decays_error']))
                    f.write("%13.6g (%13.6g) " % \
                            (report[amp][k][j]['rate_fid_decays'],
                             report[amp][k][j]['rate_fid_decays_error']))
                if k[1] == j[1] and np.abs(int(k[0]) - int(j[0])) < 2:
                    f.write('\n')
    f.close()


#In [269]: err_11_11 = ad.spectrum.pg.ErrorBarItem(x=p2_11_11.x, y = p2_11_11.y,
#                                                  top = p2_11_11.dy, bottom =
#                                                  p2_11_11.dy, left = 0.0015,
#                                                  right = 0.0015)
#
#In [270]: err_21_21 = ad.spectrum.pg.ErrorBarItem(x=p2_21_21.x, y = p2_21_21.y,
#                                                  top = p2_21_21.dy, bottom =
#                                                  p2_21_21.dy, left = 0.0015,
#                                                  right = 0.0015)
#
#In [271]: err_31_31 = ad.spectrum.pg.ErrorBarItem(x=p2_31_31.x, y = p2_31_31.y,
 #                                                 top = p2_31_31.dy, bottom =
 ##                                                 p2_31_31.dy, left = 0.0015,
 #                                                 right = 0.0015)
#
#In [272]: err_41_41 = ad.spectrum.pg.ErrorBarItem(x=p2_41_41.x, y = p2_41_41.y,
#                                                  top = p2_41_41.dy, bottom =
 #                                                 p2_41_41.dy, left = 0.0015,
 #                                                 right = 0.0015)
#
#In [273]: ptest.addItem(err_21_21, pen = (2,10))
#
#In [274]: ptest.addItem(err_31_31, pen = (3,10))
#
#In [275]: ptest.addItem(err_41_41, pen = (4,10))
#
#In [276]: ptest.plot(f2_21_21.x, f2_21_21.y, pen = (2,15))
#Out[276]: <pyqtgraph.graphicsItems.PlotDataItem.PlotDataItem at 0x7f1520e5fa68>
#
#In [277]: ptest.plot(f2_31_31.x, f2_31_31.y, pen = (3,15))
#Out[277]: <pyqtgraph.graphicsItems.PlotDataItem.PlotDataItem at 0x7f1520df8f28>
#
#In [278]: ptest.plot(f2_41_41.x, f2_41_41.y, pen = (4,15))
#Out[278]: <pyqtgraph.graphicsItems.PlotDataItem.PlotDataItem at 0x7f1520dee510>
##

def get_fid_decay(wdir, pump, width = 1.0, 
                  time_start = 4.0e-7, time_stop = 4.0e-6, 
                  lo_freq = 22000.0, bw = 10.0, direc = 'increasing'):

    data = {}
    fname_diff = 'Diff_IQSpecs_Pump%s_%s_%g.npy' % (pump, direc, width)
    fname_ref = 'IQSpecs_Pump%s_%s_0.npy' % (pump, direc)
    fname_pump = 'IQSpecs_Pump%s_%s_%g.npy' % (pump, direc, width)

    wdir_m = wdir + '/Pump%s/%s/' % (pump, direc)

    # load FID's
    iqdiff = spectrum.load_iqspectrum(wdir_m + fname_diff, ftype = 'npy')
    sdiff = spectrum.FID(iqdiff.t, iqdiff.q)
    iqref = spectrum.load_iqspectrum(wdir_m + fname_ref, ftype = 'npy')
    iqpump = spectrum.load_iqspectrum(wdir_m + fname_pump, ftype = 'npy')

    # determine decay
    info = fit_fid(sdiff, 
                   transition = pump, 
                   time_start = time_start,
                   time_stop = time_stop, 
                   init_A = 7000000.0 , 
                   init_gamma = 800000.0, 
                   init_dx = 1.0e-10,
                   lo = lo_freq,
                   chirpType = direc,
                  )
#    iqdiff.fit_envelope(time_start = time_start, time_stop = time_stop)
    data['decay_diff_spec'] = info[0][1]     #iqdiff.decayrate
    data['decay_diff_spec_err'] = info[1][1] #iqdiff.decayrate_err
    data['decay_diff_intens'] = info[0][0]
    data['decay_diff_intens_err'] = info[1][0]
    data['decay_diff_spec_spec'] = iqdiff
    data['decay_diff_fid_exp'] = sdiff
    data['decay_diff_fid_fit'] = spectrum.Spectrum(sdiff.x, 
                                                   nh3_sim_single_chirped(
                                                       sdiff.x,
                                                       info[0][0],
                                                       info[0][1],
                                                       info[0][2],
                                                       transition = pump,
                                                       lo = lo_freq,
                                                       chirpType = direc,
                                                       )
                                                  )

    iqref.fit_envelope(time_start=time_start, time_stop=time_stop)
    data['decay_ref_all'] = iqref.decayrate
    data['decay_ref_all_err'] = iqref.decayrate_err

    iqref.filter_spectrum(flow = (NH3_DATA[pump]['freq'] -lo_freq - bw) * 1.0e6, 
                          fhigh= (NH3_DATA[pump]['freq'] -lo_freq + bw) * 1.0e6)
#    iqref.fit_envelope(time_start=time_start, time_stop=time_stop)
    sref = spectrum.FID(iqref.t, iqref.q)
    info = fit_fid(sref, 
                   transition = pump, 
                   time_start = time_start,
                   time_stop = time_stop, 
                   init_A = 7000000.0 , 
                   init_gamma = 800000.0, 
                   init_dx = 1.0e-10,
                   lo = lo_freq,
                   chirpType = direc
                  )
    
    data['decay_ref_filter'] = info[0][1] #iqref.decayrate
    data['decay_ref_filter_err'] = info[1][1] #iqref.decayrate_err
    data['decay_ref_filter_intens'] = info[0][0]
    data['decay_ref_filter_intens_err'] = info[1][0]
    data['decay_ref_filter_spec'] = iqref
    data['decay_ref_filter_fid_exp'] = sref
    data['decay_ref_filter_fid_fit'] = spectrum.Spectrum(sref.x, 
                                                         nh3_sim_single_chirped(
                                                             sref.x,
                                                             info[0][0],
                                                             info[0][1],
                                                             info[0][2],
                                                             transition = pump,
                                                             lo = lo_freq,
                                                             chirpType = direc,
                                                             )
                                                        )

    iqpump.filter_spectrum(flow = (NH3_DATA[pump]['freq'] -lo_freq - bw) * 1.0e6, 
                          fhigh= (NH3_DATA[pump]['freq'] -lo_freq + bw) * 1.0e6)
#    iqref.fit_envelope(time_start=time_start, time_stop=time_stop)
    spump = spectrum.FID(iqpump.t, iqpump.q)
    info = fit_fid(spump, 
                   transition = pump, 
                   time_start = time_start,
                   time_stop = time_stop, 
                   init_A = 7000000.0 , 
                   init_gamma = 800000.0, 
                   init_dx = 1.0e-10,
                   lo = lo_freq,
                   chirpType = direc
                  )
    
    data['decay_pump_filter'] = info[0][1] #iqref.decayrate
    data['decay_pump_filter_err'] = info[1][1] #iqref.decayrate_err
    data['decay_pump_filter_intens'] = info[0][0]
    data['decay_pump_filter_intens_err'] = info[1][0]
    data['decay_pump_filter_spec'] = iqpump
    data['decay_pump_filter_fid_exp'] = spump
    data['decay_pump_filter_fid_fit'] = spectrum.Spectrum(spump.x, 
                                                          nh3_sim_single_chirped(
                                                              spump.x,
                                                              info[0][0],
                                                              info[0][1],
                                                              info[0][2],
                                                              transition = pump,
                                                              lo = lo_freq,
                                                              chirpType = direc,
                                                          )
                                                         )
                                                          




    # parse pressure file and get pressure 
    pressure_file = wdir_m + 'Pump%s_%s_pressure.dat' % (pump,direc)
    pfile = open(pressure_file)
    for line in pfile:
        info = line.split()
        number_of_scans = int(info[0]) + 1
        date = info[1]
        time = info[2]
        p1 = info[3]
        p2 = info[4]
    pfile.close()

    data['p1'] = p1
    data['p2'] = p2

    return data

def parse_pressure_file(fname):

    # fname = wdir_m + 'Pump%s_%s_pressure.dat' % (pump,direc)
    pfile = open(fname)
    p1 = []
    p2 = []
    data = {}
    for line in pfile:
        info = line.split()
        number_of_scans = int(info[0]) + 1
        date = info[1]
        time = info[2]
        p1.append(info[3])
        p2.append(info[4])
    pfile.close()

    data['p1'] = p1
    data['p2'] = p2

    return data


def process_fid_pressure_measurements(wdir, fname, transition, lo_frequency,
                                      time_start = 5.0e-7, time_stop = 4.0e-6,
                                      unc_pressure = 0.001,
                                      fit_p_from = 0.0,
                                      fit_p_to = 1.0,
                                      x_range = [0.5e-6, 10.0e-6],
                                      y_range = [-10.0, 10.0],
                                      fit_method = 'envelope',
                                      pressure_gauge = 2,
                                      save_plots = True
                                     ):
    """
    Processes a measurement of FIDs that are stored in separate directories,
    determines the decay and intensity by fitting the slope of the FID and
    sets up a dictionary containing the rate, intensity and the pressure.

    :param wdir: directory where the data is stored
    :param transition: label of the transition 'JK'
    :param lo_frequency: Frequency of the local oscillator in MHz
    :param time_start: Specifies the time window for the fit (start)
    :param time_stop: Specifies the time window for the fit (stop)
    :param unc_pressure: Uncertainty of the pressure measurements in mbar
    :param fit_p_from: Defines a limit below all datapoints are discarded \
            in the fits
    :param fit_p_to: Defines a limit above all datapoints are descarded \
            in the fits


    """
    data = {}
    idx_p2 = {} # dicitionary that maps pressure to index of data
    idx_p1 = {} 
    for subdir in sorted(glob.glob(wdir + 'pihalfpulse_%s_*' % transition)):
        if not os.path.isdir(subdir):
            continue
        else:
            i = int(subdir.split('_')[-1])

        print("Process spectra #%d" % i)
#        subdir = 'pihalfpulse_%s_%d/' % (transition, i)
        # parse pressure file and retrieve pressure
        pressure_file = subdir + '/%s_pressure.dat' % (fname)
        pfile = open(pressure_file)
        for line in pfile:
            info = line.split()
            number_of_scans = int(info[0]) + 1
            date = info[1]
            time = info[2] 
            p1 = float(info[3])
            p2 = float(info[4])
        pfile.close()
        a = qpsk_pump_sequence(subdir + '/', fname, 
                               trans_pumped = transition,
                               delays = [], 
                               lo_frequency = lo_frequency) 
        a.load_spectra()

        if fit_method == 'envelope':

            # fit envelope to determine decay rate
            a.iqspecs[0].fit_envelope(time_start=time_start, time_stop=time_stop)
            x = np.array([0] + a.iqspecs[0].t)
            spec_envelope = spectrum.Spectrum(x, a.iqspecs[0].intensity *
                                              np.exp(-a.iqspecs[0].decayrate * x))
     
            # save data and plots of each single measurement
            a.iqspecs[0].save(fname + 'fid_%d.dat' % i, wdir, ftype = 'xyzdata')
            spec_envelope.save(wdir + fname + 'env_%d.dat' % i , ftype = 'xydata')
            spec = spectrum.Spectrum(a.iqspecs[0].t, a.iqspecs[0].q, 
                                     unit_x = 's', unit_y = 'mV')
            spec.fit_x = spec_envelope.x
            spec.fit_y = spec_envelope.y
            if save_plots:
                spec.plot(filename=wdir + fname + '_%d.jpg' % i, 
                          xlabel = 'Time', 
                          ylabel = 'Signal',
                          legend= 'J,K = 3,1', 
                          with_points = False, 
                          with_errors = False, 
                          with_fits = True,
                          with_residual = True,
                          x_range = x_range,
                          y_range = y_range
                         )
                spec.p.parentWidget().close()
#                del(spec.p.parentWidget())
                del(spec.p)
            del(spec)
            del(spec_envelope)

            data[i] = {'p1': p1, 'p2': p2, 
                       'iqspec': a.iqspecs[0], 
                       'decayrate': a.iqspecs[0].decayrate, 
                       'intensity': a.iqspecs[0].intensity, 
                       'decayrate_err': a.iqspecs[0].decayrate_err,
                       'intensity_err': a.iqspecs[0].intensity_err}
            idx_p2[p2] = i
            idx_p1[p1] = i
            del(a) 


        else:
            spec_q = spectrum.FID(a.iqspecs[0].t, a.iqspecs[0].q, unit_x = 's', unit_y = 'mV')
 #           spec_q = spectrum.FID(a.probe['channel1'][0].x,
 #                                 a.probe['channel1'][0].y, 
 #                                 unit_x = 's', unit_y = 'mV')
            info = fit_fid( spec_q, transition = transition, time_start = time_start, time_stop = time_stop, init_A = 7000000.0 , init_gamma = 800000.0, init_dx = 1.0e-10)
            spec_fidsim = spectrum.Spectrum(spec_q.x, nh3_sim_single(spec_q.x,
                                                                     info[0][0],
                                                                     info[0][1], 
                                                                     info[0][2],
                                                                     transition = transition))

            spec_q.fit_x = spec_fidsim.x
            spec_q.fit_y = spec_fidsim.y
            if save_plots:
                spec_q.plot(filename=wdir + fname + '_%d.jpg' % i, 
                            xlabel = 'Time', 
                            ylabel = 'Signal',
                            legend= 'J,K = 3,1', 
                            with_points = False, 
                            with_errors = False, 
                            with_fits = True,
                            with_residual = True,
                          x_range = x_range,
                          y_range = y_range
                         )
                spec_q.p.parentWidget().close()
 #               del(spec.p.parentWidget())
                del(spec_q.p)
            del(spec_q)
            del(spec_fidsim)

            data[i] = {'p1': p1, 'p2': p2, 
                       'iqspec': a.iqspecs[0], 
                       'decayrate': np.abs(info[0][1]), 
                       'intensity': np.abs(info[0][0]), 
                       'phase': info[0][2],
                       'decayrate_err': info[1][0],
                       'intensity_err': info[1][1],
                       'phase_err': info[1][2],
                      }
            idx_p2[p2] = i
            idx_p1[p1] = i
            del(a) 






    # prepare decay / intensity as function of pressure
    p = []
    p_unc = []
    y_int = []
    y_int_unc = []
    y_dec = []
    y_dec_unc = []
    if pressure_gauge == 2:
        for i in sorted(idx_p2.keys()):
            p.append(i)
            p_unc.append(unc_pressure)
            y_int.append(data[idx_p2[i]]['intensity'])
            y_int_unc.append(data[idx_p2[i]]['intensity_err'])
            y_dec.append(data[idx_p2[i]]['decayrate'])
            y_dec_unc.append(data[idx_p2[i]]['decayrate_err'])
    else:
        for i in sorted(idx_p1.keys()):
            p.append(i)
            p_unc.append(unc_pressure)
            y_int.append(data[idx_p1[i]]['intensity'])
            y_int_unc.append(data[idx_p1[i]]['intensity_err'])
            y_dec.append(data[idx_p1[i]]['decayrate'])
            y_dec_unc.append(data[idx_p1[i]]['decayrate_err'])

 
    s_int = spectrum.Spectrum(p, y_int)
    s_int.dx = p_unc
    s_int.dy = y_int_unc

    s_dec = spectrum.Spectrum(p, y_dec)
    s_dec.dx = p_unc
    s_dec.dy = y_dec_unc

    # fit data

    # -> Intenity
    px = np.array([i for i in s_int.x if i > fit_p_from and i < fit_p_to])
    py = np.array([s_int.y[i] for i in range(len(s_int.x)) 
                   if s_int.x[i] > fit_p_from and s_int.x[i] < fit_p_to])
    init_a = (py[-1] - py[0]) / (px[-1] - px[0])
    out = fit.fit_linear(py, px,
                         init_a = init_a,
                         output = 'param')

    fit_int = {}
    fit_int['a'] = out[0][0]
    fit_int['a_unc'] = out[1][0]
    fit_int['b'] = out[0][1]
    fit_int['b_unc'] = out[1][1]

    x = np.array([0] + px)
    fit_int['expspec'] = s_int
    fit_int['fitspec'] = spectrum.Spectrum(x, fit_int['a'] * x + fit_int['b'])
    fit_int['expspec'].fit_x = fit_int['fitspec'].x
    fit_int['expspec'].fit_y = fit_int['fitspec'].y

    print("Fit intensities as a function of pressure")
    print("a = %.4g +/- %.4g , b = %.4g +- %.4g" % \
          (fit_int['a'], fit_int['a_unc'], fit_int['b'], fit_int['b_unc']))

    # -> Decay
    py = np.array([s_dec.y[i] for i in range(len(s_dec.x)) 
                   if s_dec.x[i] > fit_p_from and s_dec.x[i] < fit_p_to])
    init_a = (py[-1] - py[0]) / (px[-1] - px[0])
    out = fit.fit_linear(py, px,
                         init_a = init_a,
                         output = 'param')

    fit_dec = {}
    fit_dec['a'] = out[0][0]
    fit_dec['a_unc'] = out[1][0]
    fit_dec['b'] = out[0][1]
    fit_dec['b_unc'] = out[1][1]

    fit_dec['expspec'] = s_dec
    fit_dec['fitspec'] = spectrum.Spectrum(x, fit_dec['a'] * x + fit_dec['b'])
    fit_dec['expspec'].fit_x = fit_dec['fitspec'].x
    fit_dec['expspec'].fit_y = fit_dec['fitspec'].y

    print("Fit decays as a function of pressure")
    print("a = %.4g +/- %.4g , b = %.4g +- %.4g" % \
          (fit_dec['a'], fit_dec['a_unc'], fit_dec['b'], fit_dec['b_unc']))

    return fit_int, fit_dec, data



def nh3_sim_single(x, A, gamma, dx, transition = None):
    y = 0.0
    for i in range(len(hfs[transition])):
        y += np.abs(A) * np.power(10, hfs[transition][i][1]) * \
                np.exp(- np.abs(gamma) * (x + dx)) * \
                np.cos(2.0 * np.pi * (hfs[transition][i][0] - 22000.0) * 1.0e6 * (x + dx))
    return y

def chirp_freq(t, span = 5.0e9, pulseWidth = 0.240e-6, start_freq = -2500.0e6):
    return start_freq + span / pulseWidth * t

def nh3_sim_single_chirped(x, A, gamma, dx, transition = None, 
                           pulseWidth = 0.240e-6,
                           chirpType = 'increasing',
                           phase = 0.0,
                           span = 5000.0,
                           offset = 0.0,
                           lo = 22000.0,
                           fstart = -2500.0
                          ):

    y = 0.0
    for i in range(len(hfs[transition])):
        t_i = (hfs[transition][i][0] - lo - fstart) / span * pulseWidth
        phase_at_t_i = 2.0 * np.pi * quad(chirp_freq, 0.0, t_i, 
                                          args =  (span*1.0e6, 
                                                   pulseWidth, 
                                                   fstart * 1.0e6) 
                                         )[0]

        y += np.abs(A) * np.power(10, hfs[transition][i][1]) * \
                np.exp(- np.abs(gamma) * (x + dx)) * \
                np.cos(phase_at_t_i + 2.0 * np.pi * (hfs[transition][i][0] - lo) * 1.0e6 * (x + dx - t_i))
    return y


def fit_fid(spec, 
            transition = None, 
            time_start = 0.0, 
            time_stop = 1.0, 
            init_A = 7000000.0 , 
            init_gamma = 800000.0, 
            init_dx = 1.0e-10,
            chirpType = 'increasing',
            pulseWidth = 0.240e-6,
            span = 5000.0,
            offset = 0.0,
            lo = 22000.0,
            fstart = -2500.0,
           ):

    A = fit.Parameter(value = init_A)
    gamma = fit.Parameter(value = init_gamma)
    dx = fit.Parameter(value = init_dx) 

    A.locked = False
    gamma.locked = False
    dx.locked = False

    #trans = fit.Parameter(value = transition)

    idx_start = np.abs(spec.x - time_start).argmin()
    idx_stop = np.abs(spec.x - time_stop).argmin()

#    func = lambda x: nh3_sim_single(x, A(), gamma(), dx(), 
#                                    transition = transition )
    func = lambda x: nh3_sim_single_chirped(x, A(), gamma(), dx(), 
                                            transition = transition, 
                                            chirpType = chirpType,
                                            pulseWidth = pulseWidth,
                                            span = span,
                                            offset = offset,
                                            lo = lo,
                                            fstart = fstart
                                           )
    info = fit.fit(func, [A, gamma, dx], spec.y[idx_start:idx_stop], \
                   spec.x[idx_start:idx_stop], output = 'parameter')

    return info


