#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
This module provides classes and methods to control devices related to
the Chirped Pulse Spectrometer (Scope, AWG, ...).

Copyright (c) 2019 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys
import os
import socket

import numpy as np

if not os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from pyLabSpec.settings import *

if sys.version_info[0] == 3:
    from .instrument import *
else:
    from instrument import *

if sys.version_info[0] == 3:
    xrange = range

KNIEL_HOST = "172.16.28.91"
KNIEL_PORT = 10001

BUFFERSIZE = 8192

errors = ['', 'Syntax-Error', 'Instruction-Error', 'Mode-Error', 'Parameter-Error',
          'Range-Error', 'Enable-Error', 'Off-Error', 'Buffer Overflow']

operational_modes = ['CONFIGURATION', 'STANDARD', 'LAB']
control_modes = ['LOCAL', 'REMOTE']


def parse_error_code(error_code):
    if error_code[:3] != 'CER':
        print('Error code not recognized')
        return
    code = int(error_code[3:])
    print(errors[code])
    return errors[code]


class Kniel3000(object):
    """
    Class to control the Kniel 3000 power supply.
    """

    def __init__(self, host=KNIEL_HOST, port=KNIEL_PORT, com='TCPIP'):
        try:
            self.socket = InstSocket(com, host=host, port=port)
        except:
            print("Could not connect to Kniel 3000")
            return

        self.settings = Settings()
        self.identity = self.identify()
        self.settings.set('identity', self.identity)
        self.read_settings()
        self.print_settings()

    # -----------------------------------------------------------
    # IO - Commands (Communication)
    # -----------------------------------------------------------
    def query(self, string):
        return self.socket.query(string)

    def write(self, string):
        self.socket.write(string)

        # device always responds. In case of a successful command it respons
        # with 'OK'
        res = self.read()
        if res[:3] == 'CER':
            error = parse_error_code(res)
            print(error)
            print("Command: ", string, " not executed!")

    def read(self):
        return self.socket.readall()

    def identify(self):
        typ = self.query('ID:TYP?')  # device type
        an = self.query('ID:AN?')  # article number
        sn = self.query('ID:SN?')  # serial number
        fw = self.query('ID:FW?')  # firmware
        proc = self.query('ID:PROC?')  # type of processor
        dat = self.query('ID:DAT?')  # date of calibration
        mac = self.query('ID:MAC?')  # mac address
        return typ

    def clear_error_queue(self):
        """
        Clear the event register and clear the error queue.
        """
        self.write('*CLS')

    def check_for_error(self):
        """
        Checks and reads errors from the instruments error queue.

        Returns all errors (up to 30 are stored) from the queue as a list.
        """
        errors = []
        while 1:
            error = self.query(':SYST:ERR?').split(',')
            if int(error[0]):
                errors.append(error)
            else:
                break

        return errors

    def wait_until_command_completes(self):
        """
        Sends an "Operation Complete" command. Other commands cannot be executed until this command
        completes.
        """
        return self.query('*OPC?')

    def command_completed(self):
        """
        Check wether the previous commands have been completed. 
        """
        if self.query('*OPC?') == '1':
            return True
        else:
            return False

    # -----------------------------------------------------------------
    # Commands to manage settings (load, save, apply, ...)
    # -----------------------------------------------------------------
    def apply_settings(self, **kwds):
        """
        Applies the settings specified by the keywords:

        """
        for ck in kwds.keys():
            if ck == 'settings':
                self.settings.apply_settings(kwds[ck])
            else:
                self.settings.set(ck, kwds[ck])

    def read_settings(self):
        """
        Queries the current settings from the instruments.
        """
        self.read_device_status(print_out=True)

    def print_settings(self):
        """
        Prints the current settings to the standard output.
        """
        self.read_device_status(print_out=True)
        print("output_stage = ", self.settings.get('output_stage'))
        print("common_error = ", self.settings.get('common_error'))
        print("enable_front = ", self.settings.get('enable_front'))
        print("enable_rear = ", self.settings.get('enable_rear'))
        print("voltage_control = ", self.settings.get('voltage_control'))
        print("current_control = ", self.settings.get('current_control'))
        print("power_limiting = ", self.settings.get('power_limiting'))
        print("lock = ", self.settings.get('lock'))
        print("input_stage = ", self.settings.get('input_stage'))
        print("voltage_fail_signal = ", self.settings.get('voltage_fail_signal'))
        print("power_fail_signal = ", self.settings.get('power_fail_signal'))
        print("setpoint_ramp = ", self.settings.get('setpoint_ramp'))
        print("sequence = ", self.settings.get('sequence'))

    def read_current_settings(self):
        """
        Query the instrument and return a block of data containing the current settings.
        """
        self.read_device_status(print_out=True)

    def read_device_status(self, print_out=False):
        """
        Queries the device status.
        """
        try:
            status = int(self.query('STA?'))
        except Exception as e:
            print("Error: ", e)
            return
        status_dict = Settings()
        if np.mod(status, 2) == 1:
            status_dict.output_stage = 'ON'
        else:
            status_dict.output_stage = 'STANDBY'
        if np.mod(status / 2, 2) == 1:
            status_dict.common_error = 'ERROR'
        else:
            status_dict.common_error = 'NO ERROR'
        if np.mod(status / 4, 2) == 1:
            status_dict.enable_front = 'ON'
        else:
            status_dict.enable_front = 'STANDBY'
        if np.mod(status / 8, 2) == 1:
            status_dict.enable_rear = 'ON'
        else:
            status_dict.enable_rear = 'STANDBY'
        if np.mod(status / 16, 2) == 1:
            status_dict.voltage_control = 'ACTIVE'
        else:
            status_dict.voltage_control = 'INACTIVE'
        if np.mod(status / 32, 2) == 1:
            status_dict.current_control = 'ACTIVE'
        else:
            status_dict.current_control = 'INACTIVE'
        if np.mod(status / 64, 2) == 1:
            status_dict.power_limiting = 'ACTIVE'
        else:
            status_dict.power_limiting = 'INACTIVE'
        if np.mod(status / 128, 2) == 1:
            status_dict.lock = 'ACTIVE'
        else:
            status_dict.lock = 'INACTIVE'
        if np.mod(status / 256, 2) == 1:
            status_dict.input_stage = 'ON'
        else:
            status_dict.input_stage = 'STANDBY'
        if np.mod(status / 512, 2) == 1:
            status_dict.voltage_fail_signal = 'ACTIVE'
        else:
            status_dict.voltage_fail_signal = 'INACTIVE'
        if np.mod(status / 1024, 2) == 1:
            status_dict.power_fail_signal = 'ACTIVE'
        else:
            status_dict.power_fail_signal = 'INACTIVE'
        if np.mod(status / 2048, 2) == 1:
            status_dict.setpoint_ramp = 'ACTIVE'
        else:
            status_dict.setpoint_ramp = 'INACTIVE'
        if np.mod(status / 4096, 2) == 1:
            status_dict.sequence = 'ACTIVE'
        else:
            status_dict.sequence = 'INACTIVE'

        self.apply_settings(settings=status_dict)

    def set_output_voltage(self, voltage):
        self.write('SV %lf' % voltage)
        av = self.get_output_voltage()

    def get_output_voltage(self):
        av = self.query('AV')
        self.apply_settings(output_voltage=float(av))
        return float(av)

    def set_output_current(self, current):
        self.write('SC %lf' % current)
        av = self.get_output_voltage()

    def get_output_current(self):
        ac = self.query('AC')
        self.apply_settings(output_current=float(ac))
        return float(ac)

    def set_output_power(self, power):
        self.write('SP %lf' % power)
        av = self.get_output_power()

    def get_output_power(self):
        ap = self.query('AP')
        self.apply_settings(output_power=float(ap))
        return float(ap)

    def get_output_voltage_setpoint(self):
        sv = self.query('SV?')
        self.apply_settings(output_voltage_setpoint=float(sv))
        return float(sv)

    def get_output_current_setpoint(self):
        sc = self.query('SC?')
        self.apply_settings(output_current_setpoint=float(sc))
        return float(sc)

    def get_output_power_setpoint(self):
        sp = self.query('SP?')
        self.apply_settings(output_power_setpoint=float(sp))
        return float(sp)

    def set_max_voltage(self, max_volt):
        self.write('OS1:V:MAX %lf' % max_volt)
        max_volt = self.get_max_voltage()

    def set_max_current(self, max_current):
        self.write('OS1:C:MAX %lf' % max_current)
        max_current = self.get_max_current()

    def set_max_power(self, max_power):
        self.write('OS1:P:MAX %lf' % max_power)
        max_power = self.get_max_power()

    def set_min_voltage(self, min_volt):
        self.write('OS1:V:MIN %lf' % min_volt)
        min_volt = self.get_min_voltage()

    def set_min_current(self, min_current):
        self.write('OS1:C:MIN %lf' % min_current)
        min_current = self.get_min_current()

    def set_min_power(self, min_power):
        self.write('OS1:P:MIN %lf' % min_power)
        min_power = self.get_min_power()

    def get_max_voltage(self):
        max_volt = self.query('OS1:V:MAX?')
        self.apply_settings(max_voltage=float(max_volt))
        return float(max_volt)

    def get_max_current(self):
        max_current = self.query('OS1:C:MAX?')
        self.apply_settings(max_current=float(max_current))
        return float(max_current)

    def get_max_power(self):
        max_power = self.query('OS1:P:MAX?')
        self.apply_settings(max_power=float(max_power))
        return float(max_power)

    def get_min_voltage(self):
        min_volt = self.query('OS1:V:MIN?')
        self.apply_settings(min_voltage=float(min_volt))
        return float(min_volt)

    def get_min_current(self):
        min_current = self.query('OS1:C:MIN?')
        self.apply_settings(min_current=float(min_current))
        return float(min_current)

    def get_min_power(self):
        min_power = self.query('OS1:P:MIN?')
        self.apply_settings(min_power=float(min_power))
        return float(min_power)

    def get_mode(self):
        res = self.query('DEV:MOD?')
        modes = res.split('_')
        if len(modes) == 2:
            om = int(modes[0])
            cm = int(modes[1])
        else:
            print('Response is not correct!')
            print('Response: %s' % res)
            return

        print("Operational Mode = %s" % (operational_modes[om]))
        print("Control Mode = %s" % (control_modes[cm]))

        self.apply_settings(operational_mode=operational_modes[om])
        self.apply_settings(control_mode=control_modes[cm])
        return operational_modes[om], control_modes[cm]

    def set_mode(self, operational_mode='LAB', control_mode='REMOTE'):
        om = operational_modes.index(operational_mode.upper())
        cm = control_modes.index(control_mode.upper())

        mode = '%d_%d' % (om, cm)
        self.write('DEV:MOD %s' % mode)
        _dummy = self.get_mode()

    def switch_output_on(self):
        self.write('OUT 1')
        out = self.get_output()

    def switch_output_off(self):
        self.write('OUT 0')
        out = self.get_output()

    def get_output(self):
        out = self.query('OUT?')
        out = int(out)
        if out == 1:
            return 'ON'
        else:
            return 'OFF'
