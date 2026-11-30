#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys, os
if not os.path.dirname(os.path.dirname(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
import time
from Instruments import pressure_gauges
from Spectrum import spectrum

def measure_pressure(fhandle = None, starttime = 0.0):
    tpg = pressure_gauges.PfeifferDualGauge(com = 'TCPIP', host = '172.16.28.131', port = 8000,
                          timeout = 1.0)

    try:
        while True:
            data = tpg.get_pressure()
            ctime = time.time()
            c_time_str = str(time.strftime("%Y:%m:%d  %H:%M:%S"))
            p1 = float(data[1])
            p2 = float(data[3])
            time_elapsed = ctime - starttime
            print time_elapsed
            result = '%lf %lf %lf %s' % (data[1], data[3], time_elapsed,
                                      c_time_str)
            print result
            fhandle.write(result + '\n')
            time.sleep(1.0)
    except:
        print "Measurement stopped!"

    tpg.close()


def start_recording(filename):
    """
    Read pressure and store it to file

    :param filename: File where data is stored
    :type filename: str
    """
    f = open(filename, 'w')    

    starttime = time.time()   
    measure_pressure(fhandle = f, starttime = starttime)

    f.close()


def plot_data(filename):
    f = open(filename, 'r')
    p1 = []
    p2 = []
    t = []
    for line in f:
        data = line.split()
        if len(data) != 5:
            continue
        p1.append(float(data[0]))
        p2.append(float(data[1]))
        t.append(float(data[2]))
    f.close()
    p1spec = spectrum.Spectrum(t, p1)
    p2spec = spectrum.Spectrum(t, p2)

    return p1spec, p2spec

def determine_leak_rate(spec, volume, t0 = None, tstop = None):
    """
    Determines leak rate from spectrum (x-y data).

    :param spec: (XY - data)
    :type spec: Spectrum.spectrum
    :param volume: Volume of the cell in [cm^3]
    :type volume: float
    :param t0: Time to start from [s]
    :type t0: float
    :param tstop: Time to stop [s]
    :type tstop: float

    Returns leak rate in mbar l / s
    """
    if not t0:
        idx_start = 0
    else:
        idx_start = abs(spec.x - t0).argmin()

    if not tstop:
        idx_stop = -1
    else:
        idx_stop = abs(spec.x -tstop).argmin()
    # initial pressure
    p0 = spec.y[idx_start]
    t0 = spec.x[idx_start]

    # latest pressure
    pt = spec.y[idx_stop]
    tt = spec.x[idx_stop]

    # leak rate in mbar l / s 
    q = (( pt - p0) / (tt -t0)) * volume / 1000.0

    return q

