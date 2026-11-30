#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import numpy as np
from pylab import *
from scipy import optimize
import matplotlib.pyplot as plt
from scipy import fftpack, signal
import fit
import os

if sys.version_info[0] == 3:
    xrange = range

#Constants
c=2.99792458e8
K_to_wvn = 0.69503476

nh3 = {
 '1_1': {'freq': 23694.4995, 'gup': 6,  'egy_low':  15.3796, 'J':1, 'A':0.0000001677},
 '2_2': {'freq': 23722.6333, 'gup': 10, 'egy_low':  44.0026, 'J':2, 'A':0.00000022436},
 '3_3': {'freq': 23870.1292, 'gup': 28, 'egy_low':  85.0682, 'J':3, 'A':0.00000025693},
 '4_4': {'freq': 24139.4163, 'gup': 18, 'egy_low': 138.5646, 'J':4, 'A':0.000000283014},
 '9_8': {'freq': 23657.4710, 'gup': 38, 'egy_low': 654.8534, 'J':9, 'A':0.00000024},
 '10_9': {'freq': 24205.2870, 'gup': 84, 'egy_low': 789.8878, 'J':10, 'A':0.00000026},
 '5_5': {'freq': 24532.9887, 'gup': 22, 'egy_low': 204.4758, 'J':5, 'A':0.00000031},
 '7_3': {'freq': 18017.3370, 'gup': 60, 'egy_low': 520.828585, 'J':7, 'A': 0.000000023936},
 '12_9': {'freq': 18127.106, 'gup': 100, 'egy_low': 1242.9744, 'J':12, 'A': 0.0000000779116},
 '11_8': {'freq': 18162.353, 'gup': 46, 'egy_low': 1068.9786, 'J':11, 'A': 7.336628e-8},
# '13_10': {'freq': 18177.808, 'gup': 54, 'egy_low': 1429.1181, 'J':13, 'A': 8.28738e-08},
 '10_7': {'freq': 18285.434, 'gup': 42, 'egy_low': 907.172, 'J':10, 'A': 6.89187e-08},
 '6_1': {'freq': 18391.562, 'gup': 26, 'egy_low': 411.831, 'J':6, 'A': 3.77268e-09},
# '9_6': {'freq': 18499.39, 'gup': 76, 'egy_low': 757.5921, 'J': 9, 'A': 6.417888e-08},
 '8_5': {'freq': 18808.507, 'gup': 34, 'egy_low': 620.2723, 'J': 8, 'A': 5.860427e-8},
 '6_2': {'freq': 18884.695, 'gup': 26, 'egy_low': 400.8545, 'J': 6, 'A': 1.631537e-8},
 '7_4': {'freq': 19218.465, 'gup': 30, 'egy_low': 495.2418, 'J': 7, 'A': 5.1470227e-08},
 '6_3': {'freq': 19757.538, 'gup': 52, 'egy_low': 382.5251, 'J': 6, 'A': 4.194152e-08},
 '5_2': {'freq': 20371.45, 'gup': 22, 'egy_low': 282.1438, 'J': 5, 'A': 2.8586723e-08},
 '5_4': {'freq': 22653.022, 'gup': 22, 'egy_low': 237.8593, 'J': 5, 'A': 1.563196e-07},
 '4_3': {'freq': 22688.312, 'gup': 36, 'egy_low': 164.5377, 'J': 4, 'A': 1.326475e-07},
 '6_5': {'freq': 22732.429, 'gup': 26, 'egy_low': 323.5756, 'J': 6, 'A': 1.76081e-07},
 '3_2': {'freq': 22834.1851, 'gup': 14, 'egy_low': 103.6287, 'J': 3, 'A': 1.0018499e-07},
 '7_6': {'freq': 22924.94, 'gup': 60, 'egy_low': 421.6649, 'J': 7, 'A': 1.946708e-07},
 '8_7': {'freq': 23232.238, 'gup': 34, 'egy_low': 532.101, 'J': 8, 'A': 2.1403227e-07},

}

energy_origin = 0.0
energy_origin_para = 15.379581 # 1/cm
#energy_origin = energy_origin_para

class Spectrum(object):
   """
   This class defines an object that contains spectral information (spectrum).
   """
   def __init__(self, x, y):
       """
       Initializes the spectrum.
      
       :param x: x-axis data points
       :param y: y-axis data points
       """
       self.x = x
       self.y = y

       # Save a copy of the original data. This data is never modified and
       # allows to restore the original data at any time.
       self.raw_x = x
       self.raw_y = y

   def restore(self):
       """
       Restore the orignal data.
       """
       self.x = self.raw_x
       self.y = self.raw_y

   def plot(self):
       """
       Plots the spectrum.
       """

       plt.cla()
       plt.plot(self.x,self.y)
       plt.grid(True)
       plt.show()

   def get_maximum(self, xmin = None, xmax = None):
       """
       Returns the maximum value of y within the specified range (xmin, xmax)
       :param xmin: lower limit of the search range
       :type xmin: float
       :param xmax: upper limit of the search range
       :type xmax: float
       :rtype: float
       """
       if not xmin:
          xmin = min(self.x)
       if not xmax:
          xmax = max(self.x)

       return max([self.y[i] for i in xrange(len(self.x)) if self.x[i] >= xmin and self.x[i] <= xmax])

class FID(Spectrum):
    """
    This class defines an object that contains the FID spectrum.

    It includes various methods and functions which are useful in order to analyze the FID.
    """
    decayrate = None

    def __init__(self, x, y):
        """
        Initializes an instance of FID.

        :param x: x-axis data points (time) in s
        :type x: list of float
        :param y: y-axis data points (signal) in V
        :type y: list of float
        """
        super(FID, self).__init__(x, y)

        # calculates and sets the sample rate
        self.calc_sample_rate()
        # calculates and sets the envelope
        self.get_envelope()

    def calc_sample_rate(self):
        """
        Calculates the sample rate based on the asumption of equally spaced sample points
        """
        if len(self.x)>1:
            self.samplerate = 1.0 / (self.x[1] - self.x[0])

    def filter(self, flow, fhigh):
        """
        Applies a bandpass filter to the data.

        :param flow: Low pass frequency cut-off
        :type flow: float
        :param fhigh: High pass frequency cut-off
        :type fhigh: float
        """
        if not self.samplerate:
            self.calc_sample_rate()

        self.x, self.y = filter_spectrum(self.x, self.y, self.samplerate, flow = flow, fhigh = fhigh)
        # update the envelope
        self.get_envelope()

    def get_envelope(self, slice_length = 0.1):
        """
        Calculates and sets the envelope of the FID (just positive slope). 

        The FID is devided into slices and the maximum of each slice is determined.
        
        :param slice_length: Length of each slice.
        :type slice_length: float
        """
        x, y = get_envelope(self.x, self.y, self.samplerate, slice_length = 0.1)
        self.env_x = x
        self.env_y = y

    def plot_envelope(self, type = None):
        """
        Plots only the envelope of the FID.

        :param type: normal or log - plot (default: normal)
        :type type: string
        """

        plt.cla()
        if type == 'log':
            plt.plot(self.env_x, np.log(self.env_y))
        else:
            plt.plot(self.env_x,self.env_y)

        if self.decayrate:
            if type == 'log':
                plt.plot(self.env_x, [np.log(self.intensity) - self.decayrate * x for x in self.env_x])
            else:
                plt.plot(self.env_x, [self.intensity * exp(- self.decayrate * x) for x in self.env_x])

        plt.grid(True)
        plt.show()

    def fit_envelope(self, slice_length = 0.1, time_start = None, time_stop = None):
        """
        Fits the envelope (positive slope) of the FID and set the decay rate and the intensity.
        
        :param slice_length: Length of each slice.
        :type slice_length: float
        :param time_start: Rejects all datapoints recorded earlier than time_start from the fit.
        :type time_start: float
        :param time_stop: Rejects all datapoints recorded later than time_stop from the fit.
        """
        # Just fit the range between max and min in order to skip initial switch on phase
        # and background limited long range
        if not time_start:
            xmin = np.argmax(self.env_y)
        else:
            xmin = np.argmin([np.abs(t - time_start) for t in self.env_x]) + 1
        if not time_stop:
            xmax = np.argmin(self.env_y)
        else:
            xmax = np.argmin([np.abs(t - time_stop) for t in self.env_x]) - 1

        self.logenv = [np.log(y) for y in self.env_y]
        out = fit_linear(self.env_x[xmin:xmax], self.logenv[xmin:xmax])
        self.decayrate = -out[0][1]
        self.intensity = np.exp(out[0][0])

        return out

    def calc_power_spec(self, window_function = 'Hamming'):
        """
        Calculates and sets the power spectrum of the FID (FFT).
   
        :param window_function: Window-function which is used in the FFT.
        :type window_function: string
        """
        self.spec_x, self.spec_y, self.spec_win_x, self.spec_win_y = calc_power_spec(self.x, self.y, self.samplerate, window_function = 'Hamming')


    def plot_power_spec(self, window_function = 'Hamming'):
        """
        Plots the power spectrum of the FID (FFT).
 
        :param window_function: Window-function which is used in the FFT.
        :type window_function: string
        """
        self.calc_power_spec(window_function = window_function)
        plt.cla()
        plt.plot(self.spec_win_x,self.spec_win_y)
        plt.grid(True)
        plt.show()




def load_file(filename, type='csv'):
   """
   Loads a measurement-file from the given location and returns list of data
   """
   header = []
   f = open(filename)

#   # process header data
#   if type == 'csv':
#     for i in xrange(6):
#         header.append(f.readline())
   
   # process data
   x = [] # X-Axis
   y = [] # Y-Axis

   for line in f:
      data = line.split(',')
      if data[0:3] != ['','','']:
          header.append(data[0:3])
      try:
          x.append(float(data[3]))
          y.append(float(data[4].strip()))
      except Exception, e:
          print e
   return header, x, y

     
def plot_data(x,y):
    plt.figure(1)
    plt.plot(x,y,'b')

    plt.show()



def calc_rotdiagram( data, calibration):
    """
    Plots rotation temperature diagram based on the data.

    :param data: data (intensity, energy, frequency) to be plotted.
    :type data: dictionary
    :param calibration: data that is used for the calibration.
    :type calibration: dictionary.
    """

# T Diode = 114 K, Trot = 299 K, DATA_FROM 114_CH1
#    nh3['1_1']['intensity'] = 0.0002980 * 2.0 #0.000944 *70.0/34.0 #+ 0.0009  # 34 / 70
#    nh3['2_2']['intensity'] = 0.001024 * 1.25 #0.00295 * 130.0/60.0 #+ 0.001    # 60 / 130
#    nh3['3_3']['intensity'] = 0.000420 * 1.12
#    nh3['4_4']['intensity'] = 0.0015788 * 1.07
 
# Trot = 76 K , T Diode = 165  
    nh3['1_1']['intensity'] = ( 0.000115 - 0.00004 ) * 2.0
    nh3['2_2']['intensity'] = (0.000195 - 0.0000225 ) * 1.25
    nh3['3_3']['intensity'] = (0.000126 - 0.00003) * 1.12
    nh3['4_4']['intensity'] = (0.0001 - 0.00003) * 1.07

# Trot = 97 K, T Diode = 150 K
#    nh3['1_1']['intensity'] = (0.000175 - 0.000041) * 2.0
#    nh3['2_2']['intensity'] = (0.00034 - 0.0000225) * 1.25
#    nh3['3_3']['intensity'] = (0.000183 - 0.00003) * 1.12
#    nh3['4_4']['intensity'] = (0.000234 - 0.00003) * 1.07



# Trot = 83 K, T Diode = 150 K, DATA FROM 150_CH1
#    nh3['1_1']['intensity'] = 0.000058 * 2.0 #(0.000175 - 0.000041) * 2.0
#    nh3['2_2']['intensity'] = 0.00012 * 1.25 #(0.00034 - 0.0000225) * 1.25
#    nh3['3_3']['intensity'] = 0.00006 #0.000183 - 0.00003
#    nh3['4_4']['intensity'] = 0.000069#0.000234 - 0.00003

# room temperature
    rnh3 = {}
    rnh3['1_1'] = ( np.sqrt(0.000064**2 - 0.000014**2 ) ) * 2.0
    rnh3['2_2'] = ( np.sqrt(0.000505**2 - 0.000015**2 ) ) * 1.25
    rnh3['3_3'] = ( np.sqrt(0.000555**2 - 0.000016**2 ) ) * 1.12
    rnh3['4_4'] = ( np.sqrt(0.000135**2 - 0.000013**2 ) ) * 1.07

# signal distribution
    snh3 = {}
    snh3['1_1'] = 6.5 # 5.3 # 600.0 
    snh3['2_2'] = 9.0 # 4.55 # 848.0
    snh3['3_3'] = 12.0 #7.3 # 1910.0
    snh3['4_4'] = 8.5 # 8.95 # 1072.0


# calculated
    cnh3 = {}
    cnh3['1_1'] = (0.0000383 ) 
    cnh3['2_2'] = (0.0000743 ) 
    cnh3['3_3'] = (0.000194) 
    cnh3['4_4'] = (0.000105) 

# measurement 300K waveguide
    rnh3['1_1'] = 0.000100171575 #5.52444964e-05 # 1.65e-06 #* 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
    rnh3['2_2'] = 0.0005179433 #3.27921596e-04 #1.598e-05 # * 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
    rnh3['3_3'] = 0.00068120 #4.33218850e-04 #1.555e-05 #* 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
    rnh3['4_4'] = 0.0002363846 #1.90673877e-04 #9.214e-06 #* 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 300K waveguide - 34ybar
#    rnh3['1_1'] = 4.08020276e-05 # 1.65e-06 #* 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    rnh3['2_2'] = 2.46907325e-04 #1.598e-05 # * 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    rnh3['3_3'] = 3.11905451e-04 #1.555e-05 #* 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    rnh3['4_4'] = 1.35626240e-04 #9.214e-06 #* 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 300K waveguide - 60ybar
    rnh3['1_1'] = 9.1876e-05 #5.52444964e-05 # 1.65e-06 #* 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
    rnh3['2_2'] = 0.000511065418  #3.27921596e-04 #1.598e-05 # * 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
    rnh3['3_3'] = 0.00067486977  #4.33218850e-04 #1.555e-05 #* 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
    rnh3['4_4'] = 0.0002354248  #1.90673877e-04 #9.214e-06 #* 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 93K waveguide
    nh3['1_1']['intensity'] = 1.4e-06  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
    nh3['2_2']['intensity'] = 6.5e-06  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
    nh3['3_3']['intensity'] = 3.35e-06 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
    nh3['4_4']['intensity'] = 2.14e-06 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 110K waveguide
    nh3['1_1']['intensity'] = 0.0009621557 #7.03799075e-04 #0.000179  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
    nh3['2_2']['intensity'] = 0.002570315  #2.07269428e-03 #0.000731  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
    nh3['3_3']['intensity'] = 0.001345414244 #1.15627236e-03 #0.000403 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
    nh3['4_4']['intensity'] = 0.00199675037 #1.85813568e-03 #0.000735 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 100K waveguide
#    nh3['1_1']['intensity'] = 4.01439390e-05 #0.000179  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    nh3['2_2']['intensity'] = 1.24706120e-04 #0.000731  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    nh3['3_3']['intensity'] = 6.20652474e-05 #0.000403 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    nh3['4_4']['intensity'] = 5.85957656e-05 #0.000735 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 160K waveguide
#    nh3['1_1']['intensity'] = 2.94243186e-03 #0.000179  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    nh3['2_2']['intensity'] = 6.57446473e-03 #0.000731  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    nh3['3_3']['intensity'] = 6.68841854e-03 #0.000403 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    nh3['4_4']['intensity'] = 2.52368307e-03 #0.000735 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561


# measurement 300K p=60ybar
#    nh3['1_1']['intensity'] = 8.7e-06  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    nh3['2_2']['intensity'] = 7.4e-05  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    nh3['3_3']['intensity'] = 7.7e-05 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    nh3['4_4']['intensity'] = 4.08e-05 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

# measurement 300K p=2ybar
#    nh3['1_1']['intensity'] = 3.1e-07  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    nh3['2_2']['intensity'] = 1.44e-06  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    nh3['3_3']['intensity'] = 1.27e-06 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    nh3['4_4']['intensity'] = 8.3e-07 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561


 # measurement 95K waveguide
#    nh3['1_1']['intensity'] = 2.25e-06  # * 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
#    nh3['2_2']['intensity'] = 1.15e-05  #* 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
#    nh3['3_3']['intensity'] = 5.35e-06 # * 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
#    nh3['4_4']['intensity'] = 4.6e-06 # * 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

#   nh3['9_8']['intensity'] = 3.42e-06
 #   nh3['10_9']['intensity'] = 4.937e-06 
#    nh3['5_5']['intensity'] = 1.95e-06
# measurement direct with scope glas chamber

#    nh3['1_1']['intensity'] = 2.4378e-06 * 2.0  / 0.371  #0.275
#    nh3['2_2']['intensity'] = 1.0155e-05 * 1.25 / 0.3838 #0.288
#    nh3['3_3']['intensity'] = 2.5261e-05 * 1.12 / 0.4605 #0.365
#    nh3['4_4']['intensity'] = 2.2024e-05 * 1.07 / 0.6412 #0.561
#    nh3['9_8']['intensity'] = 3.2065e-06 / 0.354
#    nh3['10_9']['intensity'] = 2.7836e-06 / 0.6955
#    nh3['7_3']['intensity'] = 1.42975e-05/ 0.552
#    nh3['12_9']['intensity'] = 2.28087e-06 / 0.632
#    nh3['11_8']['intensity'] = 1.78538e-06 / 0.6597
#    nh3['13_10']['intensity'] = 1.04568e-06 / 0.6720
#    nh3['10_7']['intensity'] = 3.8972e-06 / 0.7675
#    nh3['6_1']['intensity'] = 9.47e-07 / 0.8745
#    nh3['9_6']['intensity'] = 2.72866e-06 / 1.0
#    nh3['8_5']['intensity'] =  np.sqrt(1.762946e-06**2.0 / 8.623826e-07**2.0 -1.0) / 0.4267
#    nh3['6_2']['intensity'] =  np.sqrt(1.42296e-06**2.0 / 9.452572e-07**2.0 -1.0 ) / 0.4685
#    nh3['7_4']['intensity'] =  np.sqrt(4.3812355e-06**2.0 / 8.812518e-07**2.0 -1.0 ) / 0.7068
#    nh3['6_3']['intensity'] =  np.sqrt(2.12378e-06**2.0 / 8.267039e-07**2.0 - 1.0) / 0.4007
#    nh3['5_2']['intensity'] =  np.sqrt(1.51308e-06**2.0 / 7.62869e-07**2.0 - 1.0 ) / 0.853193
#
#    nh3['5_4']['intensity'] = np.sqrt(2.1508e-06**2.0/ 5.860707e-07**2.0 -1.0) / 0.3526 #3.669864 / 0.3526 # np.sqrt(2.1508e-06**2.0 - 5.860707e-07**2.0) / 0.3526
#    nh3['4_3']['intensity'] = np.sqrt(3.3368e-06**2.0 / 6.044356e-07**2.0 -1.0) / 0.3681 #5.520548 / 0.3681 # np.sqrt(3.3368e-06**2.0 - 6.044356e-07**2.0) / 0.3681
#    nh3['6_5']['intensity'] = np.sqrt(1.837847e-06**2.0  / 5.4821385e-07**2.0 - 1.0) / 0.38859 #3.352427 / 0.38859 # np.sqrt(1.837847e-06**2.0 - 5.4821385e-07**2.0) / 0.38859
#    nh3['3_2']['intensity'] = np.sqrt(1.5312338e-06**2.0 / 5.91017e-07**2.0 - 1.0) / 0.44057 #2.610963 / 0.44057 # np.sqrt(1.5312338e-06**2.0 - 5.91017e-07**2.0) / 0.44057
#    nh3['7_6']['intensity'] = np.sqrt(2.1100296e-06**2.0 / 6.0897575e-07**2.0 -1.0) / 0.49278 #3.4648828 / 0.49278 # np.sqrt(2.1100296e-06**2.0 - 6.0897575e-07**2.0) / 0.49278
#    nh3['8_7']['intensity'] = np.sqrt(9.629417e-07**2.0 / 6.0221282e-07**2.0 -1.0) / 0.719034 #1.599006 / 0.719034 # np.sqrt(9.629417e-07**2.0 - 6.0221282e-07**2.0) / 0.719034


#    nh3['1_1']['intensity'] = 9.36992e-06 
#    nh3['2_2']['intensity'] = 6.57556e-05
#    nh3['3_3']['intensity'] = 6.2896e-05
#    nh3['4_4']['intensity'] = 4.05352e-05
#    nh3['9_8']['intensity'] = 1.60828e-05
#    nh3['10_9']['intensity'] = 2.23264e-05
#    nh3['7_3']['intensity'] = 3.52815e-06
#    nh3['12_9']['intensity'] = 2.50927e-06
#    nh3['11_8']['intensity'] = 2.78871e-06
##    nh3['13_10']['intensity'] = 
#    nh3['10_7']['intensity'] = 7.72428e-06
#    nh3['6_1']['intensity'] = 1.33333e-06
##    nh3['9_6']['intensity'] = 
#    nh3['8_5']['intensity'] =  2.60072e-05
#    nh3['6_2']['intensity'] =  4.50465e-06
#    nh3['7_4']['intensity'] =  6.22458e-06
#    nh3['6_3']['intensity'] =  1.56294e-05
#    nh3['5_2']['intensity'] =  4.55013e-06
#
#    nh3['5_4']['intensity'] = 5.60942e-06
#    nh3['4_3']['intensity'] = 3.79557e-06
#    nh3['6_5']['intensity'] = 9.84121e-07
#    nh3['3_2']['intensity'] = 2.33522e-06
#    nh3['7_6']['intensity'] = 9.23652e-06
#    nh3['8_7']['intensity'] = 3.27813e-06

    # measurement 300K waveguide - ice experiment (8.6.2015)
    rnh3['1_1'] = 2.4e-04   #5.52444964e-05 # 1.65e-06 #* 2.0 /  0.001418 * 0.5845 #/ 0.371  #0.275
    rnh3['2_2'] = 7.0e-04   #3.27921596e-04 #1.598e-05 # * 1.25 / 0.001520 * 0.5956 #/ 0.3838 #0.288
    rnh3['3_3'] = 45.2e-04  #4.33218850e-04 #1.555e-05 #* 1.12 / 0.003948 * 0.657 #/ 0.4605 #0.365
    rnh3['4_4'] = 22.8e-04  #1.90673877e-04 #9.214e-06 #* 1.07 / 0.001875 * 0.7863 #/ 0.6412 #0.561

    nh3['1_1']['intensity'] = 1.8e-04 * 2.0
    nh3['2_2']['intensity'] = 9.8e-04 * 1.25
    nh3['3_3']['intensity'] = 32.0e-04 * 1.12
    nh3['4_4']['intensity'] = 13.1e-04 * 1.07

    # calculate calibration factors
    cal_factor = {}
    for qn in calibration:
         cal_factor[qn] = calibration[qn]['calc'] / calibration['exp']
    
    # calibrate data
    for qn in data:
         if not data[qn].has_key('intensity'):
            continue
         data[qn]['intensity'] = data[qn]['intensity'] * cal_factor[qn]
##      nh3[qn]['intensity'] = rnh3[qn] * 12.0 / snh3[qn] 


    x = []
    y = []

    yerr = []
    for qn in data:
       if not data[qn].has_key('intensity'):
            continue
       #if (data[qn]['freq']>29000 or data[qn]['freq']<11000):
       #    continue
       # this should be the correct energy
       # x.append( ( (nh3[trans]['egy_low'] - energy_origin) + nh3[trans]['freq'] * 10000.0 / c) / K_to_wvn)
       x.append( data[qn]['egy_low'] / K_to_wvn)
    #   y.append(np.log(nh3[trans]['intensity'] / nh3[trans]['gup'] / ( 2 * nh3[trans]['J'] + 1)))
    #   y.append(np.log(nh3[trans]['intensity'] / nh3[trans]['gup'] / nh3[trans]['A'] / ( 2 * nh3[trans]['J'] + 1)))
#       y.append(np.log(nh3[trans]['intensity'] / np.power(nh3[trans]['gup'],2) / nh3[trans]['A']))
       y.append(np.log(data[qn]['intensity'] * data[qn]['freq'] / np.power(data[qn]['gup'],1.0) / data[qn]['A']**1.0)) 
       # this should be the correct calculation 
       #y.append(np.log(nh3[trans]['intensity'] * nh3[trans]['freq']/ nh3[trans]['gup'] / nh3[trans]['A']))

       print "%s: %d %g %lf %lf %lf " % ( qn, data[qn]['gup'], data[qn]['A'], data[qn]['intensity'],
                              np.log(data[qn]['intensity'] * data[qn]['freq'] / np.power(data[qn]['gup'],1.0) / data[qn]['A']**1.0),
                              ((data[qn]['egy_low'] - energy_origin) + data[qn]['freq'] * 10000.0 / c) / K_to_wvn)
       # works well, but what does it mean
       # y.append(np.log(np.power(nh3[trans]['intensity'],0.5) * nh3[trans]['freq']/ nh3[trans]['gup'] / nh3[trans]['A']))

       # calculation as in Oldham, J.Chem.Phys. 141, 154202 (2014)
       #y.append(np.log(nh3[trans]['intensity'] * nh3[trans]['freq'] / np.power(nh3[trans]['gup'], 2) / nh3[trans]['A']))
       yerr.append( 0.1 )

      # print trans       

    return x,y,yerr

def plot_rotdiagram(data, calibration):

    fitfunc = lambda p, x: p[0] + p[1] * x

    x,y, yerr = calc_rotdiagram(data, calibration)
    #out = fit_linear(x[:2]+x[3:4], y[:2]+y[3:4], yerr[:2]+yerr[3:4])
    out = fit_linear(x, y, yerr[1:])


    rottemp = -1.0 / out[0][1]

    print "Rotational temperature %lf" % rottemp
    plt.figure(1)
    plt.plot(array(x), fitfunc(out[0], array(x) ))
    plt.errorbar(x,y, yerr = yerr, fmt = 'o') #plot(x,y,'b')
    plt.title('Rotation temperature diagram', fontsize = 24)

    plt.xlabel('Energy (K)', fontsize = 20)
    plt.ylabel('Log(I * nu/ (A x gup )', fontsize = 20)

    plt.text(120, 15.5, 'T = %d K' % rottemp, fontsize = 20)

    plt.text(10, 14, '(1,1)',fontsize = 15)
    plt.text(55, 14, '(2,2)',fontsize = 15)
    plt.text(115, 11.1, '(3,3)',fontsize = 15)
    plt.text(192, 11.9, '(4,4)',fontsize = 15)


    plt.show()
    
#
#   23694.4955  0.0001 -4.4172 3   15.3796  6 -170021303 1 1 1       1 1 0       
#   23722.6333  0.0001 -4.1292 3   44.0026 10 -170021303 2 2 1       2 2 0       
#   23870.1292  0.0001 -3.7114 3   85.0682 28 -170021303 3 3 1       3-3 0       
#   24139.4163  0.0001 -3.9776 3  138.5646 18 -170021303 4 4 1       4 4 0       
#   24532.9887  0.0001 -3.9967 3  204.4758 22 -170021303 5 5 1       5 5 0       
  
def fit_linear(x,y,yerr = None):

    if type(x) == list:
       x = array(x)
       y = array(y)

    fitfunc = lambda p, x: p[0] + p[1] * x
    errfunc = lambda p, x, y: fitfunc(p, x) - y

    p0 = [1.0, -1.0]

    out = optimize.leastsq(errfunc, p0, args = (x,y), full_output = 1)

    return out


def calc_power_spec(x, y, sampling_rate, window_function = 'Hamming'):

    # Number of sampling points
    N = len(x)
    # Time step
    time_step = 1.0 / sampling_rate 
     
    # Calculate frequency and intensity (x,y) points
    x_fft = fftpack.rfftfreq(N, d = time_step)
    y_fft = fftpack.rfft(y)

    # window function
    if window_function == 'Hamming':
        w = signal.hamming(N)
    else:
        w = 1.0
    y_w_fft = fftpack.fft(y*w)
    x_w_fft = np.linspace(0.0, 1.0/(2.0*time_step), N/2)   

    return x_fft[0:N/2], 2.0 / N * np.abs(y_fft[0:N/2]), x_w_fft, 2.0 / N * np.abs(y_w_fft[0:N/2])
 
def plot_power_spec(x,y, sampling_rate, window_function = 'Hamming'):

    # Number of sampling points
    N = len(x)
    
    x_fft, yfft, x_w_fft, y_w_fft = calc_power_spec(x, y, sampling_rate, window_function = window_function)
    # Plot spectrum
    plt.figure(1)
    # plt.plot(x_fft[0:N/2], 2.0 / N * np.abs(y_fft[0:N/2]))
    plt.plot(x_w_fft, y_w_fft)


 #   plt.plot(x_fft,abs(y_fft))
    plt.show()


def filter_spectrum(x,y, sampling_rate, flow = 0.0, fhigh = 30.0e9 ):

    # Number of sampling points
    N = len(x)
    # Time step
    time_step = 1.0 / sampling_rate 
     
    # Calculate frequency and intensity (x,y) points
    x_fft = fftpack.rfftfreq(N, d = time_step)
    y_fft = fftpack.rfft(y)

    cut_f_signal = y_fft.copy()
    cut_f_signal[(x_fft < flow)] = 0.0
    cut_f_signal[(x_fft > fhigh)] = 0.0
    
    return x, fftpack.irfft(cut_f_signal)


def bandpass_filter(y, sampling_rate, flow, fhigh, ftype = 'butter'):
    nyquistfreq = sampling_rate / 2.0
    b, a = signal.butter(1, (flow/nyquistfreq, fhigh/nyquistfreq), 'bandpass')

    return signal.filtfilt(b,a,y)


def slice_spectrum(x, y, sampling_rate, slice_length = 0.1):
    """
    Returns an array of slices of the time-domain spectrum 

    slice_length is in microseconds
    """
    slice_length_samples = int(slice_length * sampling_rate * 1.0e-6)

    num_slices = int( len(x) / slice_length_samples)

    slices = []
    for i in xrange(num_slices):
       slices.append([x[i*slice_length_samples:(i+1)*slice_length_samples], y[i*slice_length_samples:(i+1)*slice_length_samples]])

    return slices
   

def get_envelope(x, y, sampling_rate, slice_length = 0.1):

    sl = slice_spectrum(x, y, sampling_rate)

    xx = []
    yy = []
    for slice in sl:
       yy.append(max(slice[1]))
       xx.append( min(slice[0]) + (max(slice[0]) - min(slice[0])) / 2.0) 
    return xx, yy


def fit_envelope(x, y, sampling_rate, slice_length = 0.1, amplitude = None, decay_rate = None):

    xx, yy = get_envelope(x, y, sampling_rate, slice_length = slice_length)

    if amplitude is None:
       amp = fit.Parameter(max(yy))
    else:
       amp = fit.Parameter(amplitude)

    if decay_rate is None:
       decay = fit.Parameter(1.0)
    else:
       decay = fit.Parameter(decay_rate)

    func = lambda x: amp() * np.exp(-decay() * x)

    return fit.fit(func, [amp, decay], np.array(yy), np.array(xx))


def fit_FID(x, y, frequencies, sampling_rate, slice_length = 0.1, width = 2.0e5, delays = None):
    """
    applies a bandpass filter to the FID and fits the envelope to derive the decay rate
    """

    result = []
    if not type(frequencies) == list:
        frequencies = [frequencies]
    
    i = 0
    for f in frequencies:
       xf, yf = filter_spectrum(x, y, sampling_rate, flow = f - width, fhigh = f + width)
       param, success = fit_envelope(xf, yf, sampling_rate, slice_length = slice_length)
       print param
       if delays is not None:
          d = delays[i]
       else:
          d = 0.0
       amp_corr = param[0] * np.exp( -param[1] * d * 1.0e-6)
       result.append([f, param[0], param[1], amp_corr])
       i += 1

    return result
