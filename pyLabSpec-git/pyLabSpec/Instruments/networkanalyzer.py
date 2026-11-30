#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
This module provides classes and methods to control synthesizers.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys
import os
# import time

import numpy as np

if not os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
from pyLabSpec.settings import *
from pyLabSpec.Instruments.pc_exceptions import MethodNotAvailableError, NotANumberError

if sys.version_info[0] == 3:
    from .instrument import *
else:
    from instrument import *

if sys.version_info[0] == 3:
    long = int


class NetworkAnalyzer:
    """
    General class to connect and control networkanalyzers.
    """

    connected = False

    def __init__(self, host, port=None, com='TCPIP'):
        """
        Initializes the object, essentially forwarding its arguments to
        the open() method.

        :param host: the name of the device
        :param port: (optional) the port number
        :param com: (optional) the means of communication (TCPIP or GPIB)
        :type host: str
        :type port: int
        :type com: str
        """
        self.open(host, port=port, com=com)

    def open(self, host, port=None, com=None):
        """
        Opens the socket.

        :param host: the name of the device
        :param port: (optional) the port number
        :param com: (optional) the means of communication (TCPIP or GPIB)
        :type host: str
        :type port: int
        :type com: str
        """
        try:
            self.socket = InstSocket(com, host=host, port=port)
            self.connected = True
        except Exception:
            raise RuntimeError("Could not connect to network analyzer.")
        self.identifier = self.identify()

    def close(self):
        """
        Closes the socket.
        """
        self.socket.close()

    def query(self, string):
        """
        Sends a query to the device.

        :param string: the query string to send
        :type string: str
        :returns: the response
        :rtype: str
        """
        return self.socket.query(string)

    def write(self, string):
        """
        Sends a command to the device.

        :param string: the command string to send
        :type string: str
        """
        self.socket.write(string)

    def read(self):
        """
        Returns a reading from the socket.

        :returns: a socket reading
        :rtype: str
        """
        return self.socket.read()

    def identify(self):
        """
        Returns the identification string of the device.

        :returns: the identification string
        :rtype: str
        """
        return self.query('*IDN?')

    def clear(self):
        """
        Send a device clear message to the instrument.
        """
        self.write('*DCL')

    def esr(self):
        """
        Returns the contents of the Standard Event Status Register
        """
        self.query('*ESR?')

    def reset(self):
        """
        The Reset (RST) command resets most signal generator functions to a
        factory-defined state.
        """
        self.write('*RST')

    def get_opc(self):
        """
        Operation Complete (O PC) query
        """
        self.query('*OPC?')

#      / 2. Read complete trace
#// Select a trace format and read formatted trace data.
#CALCulate1:FORMat MLINear
#CALCulate1:DATA? FDATa
#/ Calculate the linear magnitude of z
#/ Read the formatted trace data  

    def get_trace(self, channel=0, trace=-1):
        """
        Returns the trace data.

        :param trace: the trace
        :type trace: int
        :returns: the trace data
        """

        # self.write('CALCulate{0}:FORMat MLINear'.format(channel))
        if trace == -1:
            self.write('CALCulate{0}:DATA? FDATa'.format(channel))
        elif trace in (1, 2, 3, 4):
            self.write("CALCulate{0}:DATA:TRAC? 'Trc{1}',FDATa".format(channel, trace))
        else:
            return

        retstr = self.socket.readall()
        return np.array([float(dd) for dd in retstr.split(',')])

    def get_traces(self, channel=0, traces=[1, 2, 3, 4]):
        """
        Returns the trace data for more than one trace.
        """
        retdata = []

        for trace in traces:
            retdata.append(self.get_trace(channel=channel, trace=trace))
        return retdata

    def get_freq_start(self):
        """
        returns the start frequency of the sweep.in MHz.
        """

        self.write("FREQ:STARt?")
        fstr = self.socket.readall()
        return float(fstr) * 1.0e-6

    def get_freq_stop(self):
        """
        returns the stop frequency of the sweep.in MHz.
        """

        self.write("FREQ:STOP?")
        fstr = self.socket.readall()
        return float(fstr) * 1.0e-6

    def set_freq_start(self, freq):
        """
        returns the start frequency of the sweep.in MHz.
        """
        try:
            freq = float(freq) * 1.0e6
        except Exception:
            return -1

        self.write("FREQ:STARt %lf" % freq)
        return self.get_freq_start()

    def set_freq_stop(self, freq):
        """
        returns the stop frequency of the sweep.in MHz.
        """
        try:
            freq = float(freq) * 1.0e6
        except Exception:
            return -1

        self.write("FREQ:STOP %lf" % freq)
        return self.get_freq_stop()

    def get_num_points(self):
        """
        returns the number of points in the sweep.
        """
        self.write("SWE:POIN?")
        nn_str = self.socket.readall()

        return int(nn_str)

    def set_num_points(self, num_points):
        """
        sets the number of sweep points.
        """
        try:
            num_points = int(num_points)
        except Exception:
            return -1

        self.write("SWE:POIN %d" % num_points)
        return self.get_num_points()

    def get_freq_data(self):

        fstart = self.get_freq_start()
        fstop = self.get_freq_stop()
        npoints = self.get_num_points()

        return np.linspace(fstart, fstop, npoints)

