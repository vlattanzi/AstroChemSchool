#!/usr/bin/env python
# -*- coding: utf8 -*-
#
# TODO
# standard library
#
"""
This module provides a class for communicating with a variety of valve control
units (RVC300).

Copyright (c) 2017 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more information.
"""
from exceptions import *
# third-party
import serial
import time
from serial.tools import list_ports
# local
import instrument as instr


def get_serial_usb_devices():
    return [i for i in list_ports.grep('USB')]


class ValveReadingError(Exception):

    statuscodes = {0: 'OK', }

    def __init__(self, status):
        self.status = status
        self.msg = self.statuscodes[status]
   
    def __str__(self):
        return "Exception occured while reading the valve control unit:\n%s" % self.statuscodes[self.status]

    def __unicode__(self):
        return u"Exception occured while reading the valve control unit:\n%s" % self.statuscodes[self.status]


class ValveControlError(Exception):
    statuscodes = {'0000': 'No error',
                   '1000': 'Controller error (see display)',
                   '0100': 'No hardware',
                   '0010': 'Inadmissible parameter',
                   '0001': 'Syntax error',
                   }

    def __init__(self, status):
        self.status = status
        self.msg = self.statuscodes[status]

    def __str__(self):
        return "Valve control error:\n%s" % self.msg

    def __unicode__(self):
        return u"Valve control error:\n%s" % self.msg


class ValveControl:
    """
    General class to connect and control valves.
    """
    identifier = 'Unknown'

    def __init__(self, com, **kwds):
        """
        """
        self.open(com, **kwds)

    def open(self, com, **kwds):
        try:
            self.socket = instr.InstSocket(com, **kwds)
            self.connected = True
        except Exception:
            raise RuntimeError("Could not connect to valve control unit!")
        # clear the buffer
        self.clear()
        # identify valve and set identifier
        try:
            valve_id = int(self.query('VEN?'))
            self.identifier = self.valve_id[valve_id]
        except Exception:
            pass
        # print "Connected:", self.identifier

    def close(self):
        """
        Closes and removes the socket.
        """
        # clear the buffer
        self.socket.clear()
        # close socket
        self.socket.close()


class RVC300(ValveControl):
    """
    Provides a general socket for the Pfeiffer RVC300 valve control unit
    communication protocol.
    
    """
    
    __CLRF = "\r\n"
    
    valve_id = {0: 'EVR 116 STD',
                80: 'EVR 116 INV',
                1: 'RME 005 STD',
                81: 'RME 005 INV',
                2: 'AA 2 STD',
                82: 'AA 2 INV',
                3: 'RME 005 A STD',
                83: 'RME 005 A INV'
                }

    def __init__(self, com, **kwds):
        """
        Initializes the communication to the pressure readout/controller.
        
        :param port: the serial port to use (e.g. '/dev/ttyS2')
        :param baudrate: (optional) the baudrate of the communication
        :param parity: (optional) the type of parity checking to use
        :param bytesize: (optional) the number of data bits in each signal
        :param stopbits: (optional) the number of stop bits for each signal
        :param timeout: (optional) the timeout to wait before exiting the input buffer
        :param xonxoff: (optional) whether to use software flow control
        :param rtscts: (optional) whether to use hardware (RTS/CTS) flow control
        :type port: str
        :type baudrate: int
        :type parity: int
        :type bytesize: int
        :type stopbits: int
        :type timeout: float
        :type xonxoff: bool
        :type rtscts: bool
        """
        ValveControl.__init__(self, com, **kwds)
        # self.write('AYT')
    
    def to_hex(self, s):
        """
        Helper function that converts a string to hexadecimal form.
        
        :param s: an arbitrary string
        :type s: str
        :returns: a string in hex form
        :rtype: str
        """
        return s.encode("hex")

    def from_hex(self, s):
        """
        Helper function that converts a hexadecimal string to ASCII.
        
        :param s: a string in hex form
        :type s: str
        :returns: the ASCII string
        :rtype: str
        """
        return s.decode("hex")
    
    def clear(self):
        """
        Reset the serial interface buffer.
        """
        self.socket.clear()
    
    def write(self, cmd):
        """
        Writes a command to the instrument.
        
        :param cmd: an arbitrary command to send to the instrument
        :type cmd: str
        """
        if not self.socket.isOpen():
            return
        # append line feed if not present
        if cmd[-len(self.__CLRF):] != self.__CLRF:
            cmd += self.__CLRF
        # clear buffer in order to assure that the next commands are processed as expected
        self.clear()
        # send command to return the pressure
        x = self.socket.write(cmd)

    def query(self, cmd):
        """
        Sends a query to the instrument.
        
        :param cmd: the command string
        :type cmd: str
        :param size: (optional) the expected size of the response in units [bytes]
        :type size: int
        :returns: the answer to the query
        :rtype: str
        """
        # send command to pressure readout
        self.write(cmd)
        # see what the acknowledgment is

        data = self.socket.readline().strip()

        if cmd[:3] == data[:3]:
            success = True
        else:
            print("Error occured - not the expected response:\n%s" % data)
            return
        # process the response, based on a couple possibilities
        return data[4:]
    
    def identify(self):
        """
        Returns the identification string of the connected gauge(s).
        
        :returns: the identification string(s)
        :rtype: str
        """
        v_id = int(self.query('VEN?'))
        self.identifier = self.valve_id[v_id]
        return self.identifier

    def get_hardware_version(self):
        """
        Returns the hardware version.
        
        :returns: a string of the hardware version
        :rtype: str
        """
        return self.query('VAV?')

    def get_firmware_version(self):
        """
        Returns the firmware version.
        
        :returns: a string of the firmware version
        :rtype: str
        """
        return self.query('VER?')
    
    def get_error_status(self):
        """
        Returns the error status of the readout.
        
        :returns: the error string
        :rtype: str
        """
        return self.query('ERR?')
    
    def get_unit(self):
        """
        Reads the unit, which is selected on the gauge controller.

        returns string
        """
        unit = self.query('UNT?')

        self.unit = unit
        return self.unit

    def get_mode(self):
        """
        Returns the current operational mode of the valve control.

        """
        self.mode = self.query('MOD?')
        return self.mode

    def set_mode(self, mode):
        """
        Sets the operational mode of the RVC 300.

        :param mode: operational mode ('Flow', 'Press')
        """
        mode = mode.upper()
        if mode not in ('FLOW', 'PRESS', 'F', 'P'):
            print("Mode has to be 'FLOW' or 'PRESS'")
            return
        self.write("MOD=%s" % mode[0])
        return self.get_mode()

    def get_sensor(self):
        """
        Returns the current pressure sensor that could be connected to the RVC.
        """
        self.sensor = self.query('RTP?')
        return self.sensor

    def get_flow(self):
        """
        Reads the flow that is currently set.
        """
        flow = self.query('FLO?')
        unit = self.get_unit()

        pos = flow.find(unit)
        self.flow = float(flow[:pos])
        return self.flow

    def set_flow(self, flow):
        """
        Sets the current flow.
        """
        flow_str = '%1.2E' % flow
        self.write('FLO=%s' % flow_str)
        return self.get_flow()

    def get_pressure(self):
        """
        Reads the flow that is currently set.
        """
        prs = self.query('PRS?')
        unit = self.get_unit()

        pos = prs.find(unit)
        self.pressure = float(prs[:pos])
        return self.pressure

    def set_pressure(self, pressure):
        """
        Sets the current pressure.
        """
        prs_str = '%1.2E' % pressure
        self.write('PRS=%s' % prs_str)
        return self.get_pressure()

    def close_valve(self):
        """
        Closes the valve.
        """
        unit = self.get_unit()
        if self.identifier[:7] == 'EVR 116':
            if unit == 'mbar':
                self.set_flow(4.99e-6)
            elif unit == 'Pa':
                self.set_flow(4.99e-4)
            elif unit == 'Torr':
                self.set_flow(3.74e-6)
            else:
                self.set_flow(0.0)

        elif self.identifier[:9] == 'RME 005 A':
            self.set_flow(0)
        elif self.identifier[:7] == 'RME 005':
            if unit == 'mbar':
                self.set_flow(9.99e-6)
            elif unit == 'Pa':
                self.set_flow(9.99e-4)
            elif unit == 'Torr':
                self.set_flow(7.49e-6)
            else:
                self.set_flow(0.0)
        else:
            set_flow(0.0)

        return self.get_flow()
