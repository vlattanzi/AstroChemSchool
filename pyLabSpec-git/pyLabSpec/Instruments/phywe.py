#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
This module provides classes and methods to control SRS DG645 Delay Generator.

Copyright (c) 2019 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more information.
"""
import sys
import os

# import time
# import types

# import numpy as np

DICT_STATI = {0: 'Program finished in local mode',
              1: 'Running',
              2: 'Software Remote',
              4: 'End switch of one axis',
              8: 'Final stage error of one axis',
              10: 'Error: Command not found or not permitted',
              20: 'Terminal activated',
              40: 'Initial scan running',
              80: 'Remote',
              100: 'Axis module not available',
              200: 'Axis not available',
              400: 'I/O module not available',
              800: 'I/O not available',
              1000: 'Internal bus error during data transfer',
              2000: 'Error in one of the cards on internal bus',
              4000: 'AIOM module not available',
              8000: 'AIOM channel not available',
              }

DICT_CONTROLLER_STATI = {1: 'Busy',
                         2: 'Invalid command',
                         4: 'Waiting for synchronization',
                         8: 'Initialized',
                         10: 'End switch +',
                         20: 'End switch -',
                         40: 'End switch middle',
                         80: 'Software end switch +',
                         100: 'Software end switch -',
                         200: 'End stage ready',
                         400: 'Within ramp',
                         800: 'Internal error',
                         1000: 'End switch error',
                         2000: 'End stage error',
                         4000: 'SFI error',
                         8000: 'ENDAT error',
                         10000: 'Running',
                         20000: 'Calming down (P13 / P16)',
                         40000: 'During stop current overflow time (P43)',
                         80000: 'In position',
                         100000: 'APS ready',
                         200000: 'Positioning mode',
                         400000: 'Free running mode',
                         800000: 'Multi F run',
                         1000000: 'Sync allowed',
                         }


if not os.path.dirname(os.path.dirname(os.path.realpath(__file__)))\
   in sys.path:
    sys.path.append(
        os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

if sys.version_info[0] == 3:
    from .instrument import InstSocket, Settings
    from .phywe_parameters import PHYWE_PARAMETER
else:
    from instrument import InstSocket, Settings
    from phywe_parameters import PHYWE_PARAMETER

if sys.version_info[0] == 3:
    long = int


def compute_chksum(data):
    chksum = 0
    for el in data:
        chksum = ord(el) ^ chksum

    return hex(chksum)[2:].upper().zfill(2)


class PhyweControl:
    """
    General class to connect and control SRS DG645 Delay Generator.
    """
    __TERM = '\x03'
    connected = False
    settings = Settings()

    def __init__(self, host, port=22222, com='TCPIP'):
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
            self.socket = InstSocket(com, host=host, port=port,
                                     TERM=self.__TERM)
            self.connected = True
        except Exception:
            raise RuntimeError("Could not connect to Delay Generator.")
        self.identifier = self.identify()
        self.socket._sock.set_termination_char(self.__TERM)

    def close(self):
        """
        Removes the socket.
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
        # if string[-len(self.__TERM)] != self.__TERM:
        #    string += self.__TERM
        msg = ArbitraryMessage()
        msg.set_message(string)

        self.socket.clear()
        self.write(msg.msg.get_raw())

        res = self.read()
        return Response(res).get_response()

    def write(self, string):
        """
        Sends a command to the device.

        :param string: the command string to send
        :type string: str
        """
        # self.socket.clear()
        self.socket.write(string)

    def read(self):
        return self.socket.readline().strip()

    def identify(self):
        """
        Returns the identification string of the device.

        :returns: the identification string
        :rtype: str
        """
        return "Not implemented yet"  # self.query('*IDN?')

    def clear(self):
        """
        Send a device clear status to the instrument.
        """
        # self.write('*CLS')

    def esr(self):
        """
        Returns the contents of the Standard Event Status Register
        """
        # self.query('*ESR?')

    def reset(self):
        """
        The Reset (RST) command resets most signal generator functions to a
        factory-defined state.
        """
        # self.write('*RST')

    def get_status_code(self):
        """
        Queries the status code of the control unit (ST).
        """
        status = int(self.query('ST'))
        return status

    def get_status(self):
        """
        Returns the current status as text message.
        """
        msg = ""
        try:
            code = self.get_status_code()
        except Exception as e:
            print("Could not retrieve status: %s \n"
                  "Please check the control unit",
                  e)
        if code == 0:
            return DICT_STATI[0]

        for status in sorted(DICT_STATI, reverse=True):
            if status > 0 and code - status >= 0:
                msg += DICT_STATI[status] + "\n"
                code -= status

        return msg

    def check_all_axes_standing(self):
        """
        Returns true if all axes are standing still.
        """
        res = self.query('SH')
        if res == 'E':
            return True
        elif res == 'N':
            return False
        else:
            print("Unexpected result: %s", res)
            return False

    def get_num_axes(self):
        """
        Returns the number of axes.
        """
        res = self.query('S')
        if res[-3:] == ' IO':
            num = int(res[:-3])
        else:
            print("Unexpected result: %s", res)
            num = 0
        return num

    def get_control_status(self, m, n):
        """
        Returns controller status

        m: module number
        n: axis number

        returns Dictionary with stati
        """
        ret = {}
        res = self.query("SE%d.%d" % (m, n))
        if len(res) == 0:
            ret[0] = "Module / Axis not available"
        else:
            code = int(res)
            for status in sorted(DICT_CONTROLLER_STATI, reverse=True):
                if code - status >= 0:
                    ret[status] = DICT_CONTROLLER_STATI[status]
                    code -= status

        return ret

    def axis_status_request(self, module, axis, command):
        """
        Does an axis status request.

        e.g. I+ (Check if motr is at limi switch in + direction)
        """
        res = self.query("%d.%d==%s" % (module, axis, command))
        if res == 'E':
            return True
        elif res == 'N':
            return False
        else:
            print("Invalid command!")

    def motor_at_hard_limit(self, module, axis):
        """
        Checks if motor is at one of its limit switches
        """
        if self.axis_status_request(module, axis, 'I+') is True:
            return True, '+'
        elif self.axis_status_request(module, axis, 'I-') is True:
            return True, '-'
        else:
            return False, ''

    def motor_at_soft_limit(self, module, axis):
        """
        Checks if motor is at one of its software limit switches
        """
        if self.axis_status_request(module, axis, 'SI+') is True:
            return True, '+'
        elif self.axis_status_request(module, axis, 'SI-') is True:
            return True, '-'
        else:
            return False, ''

    def move_to_reference_point(self, module, axis, direction='+'):
        """
        Moves to the reference point

        point: '-', '+'
        """
        if direction in ['+', '-']:
            self.query("%d.%dR%s" % (module, axis, direction))
        else:
            print("Points needs to be either '+' or '-'")

    def move(self, module, axis, steps, direction='+'):
        """
        move number of steps (direction is specified by positive
        and negative number of steps).
        """
        if direction == '-':
            # run in opposite direction
            steps = -steps
        self.query("{:n}.{:n}{:+}".format(module, axis, steps))

    def move_to(self, module, axis, position, direction='+'):
        """
        move to absolute position (in relation to the mechanical zero point).
        Positive and negative positions indicate which MOP.
        """
        if direction == '-':
            # run in opposite direction
            position = -position
        self.query("{:n}.{:n}A{:+}".format(module, axis, position))

    def stop(self, module, axis):
        """
        Stops axis.
        """
        self.query("{:n}.{:n}S".format(module, axis))

    def emergency_stop(self, module, axis):
        """
        Stops axis with the emergency stop ramp.
        """
        self.query("{:n}.{:n}SN".format(module, axis))

    def reset_module_stati(self):
        """
        Resets status of all modules.
        """
        self.query('SEC')

    def reset_status(self):
        """
        Resets status.
        """
        self.query('STC')

    def sync_start(self, command):
        """
        Synchronized Start

        command: 'Prepare', 'Run', 'Cancel'
        """
        if command.lower() == 'prepare':
            self.query('S1')
        elif command.lower() == 'run':
            self.query('S0')
        elif command.lower() == 'cancel':
            self.query('SC')
        else:
            print("Invalid command.\n"
                  "Valid commands are: 'prepare', 'run', 'cancel'")

    def get_parameter(self, module, axis, parameter):
        """
        Reads the parameter for the specified module and axis.

        """
        parameter = parameter.upper()
        module = int(module)
        axis = int(axis)

        # maybe it should be checked if module and axis are available / valid

        res = self.query('%d.%d%sR' % (module, axis, parameter))
        return res

    def set_parameter(self, module, axis, parameter):
        """
        Sets parameter value for the specified module and axis.

        """
        parameter = parameter.upper()
        module = int(module)
        axis = int(axis)

        # maybe it should be checked if module and axis are available / valid

        self.query('%d.%d%sS' % (module, axis, parameter))
        return self.get_parameter(module, axis, parameter)

    def list_parameter(self, modules=[], axes=[]):

        # header
        list_str = "parameter   Default value "
        for m in modules:
            for a in axes:
                list_str += "    (%d,%d)      " % (m, a)
        print(list_str)

        for p in PHYWE_PARAMETER:
            val = {}
            list_str = "%s: " % p
            try:
                list_str += "%15s " % PHYWE_PARAMETER[p]['default']
            except Exception:
                list_str += "%15s " % "---"
            for m in modules:
                for a in axes:
                    val[(m, a)] = self.get_parameter(m, a, p)
                    list_str += "%15s " % (val[(m, a)])
            print(list_str)

    def list_parameter_names(self):
        """
        prints out a list with parameter names
        """
        for p in PHYWE_PARAMETER:
            print("{}: {}".format(p, PHYWE_PARAMETER[p]['name']))


class Message(object):
    SEPARATOR = chr(0x3A)  # 0x3a_h = str(':')
    STX = chr(0x02)
    ETX = chr(0x03)

    def __init__(self):
        self.addr = '0'
        self.cmd = ''
        self.chksum = 'XX'

    def set_cmd(self, cmd):
        self.cmd = str(cmd)

    def get_cmd(self):
        return self.cmd

    def set_checksum(self, chksum):
        self.chksum = chksum

    def get_checksum(self):
        return self.chksum

    def compute_checksum(self):
        return compute_chksum(list("".join([self.addr,
                                            self.cmd, self.SEPARATOR])))

    def set_address(self, addr):
        if isinstance(addr, (int, long)):
            if addr in range(0, 16):
                addr = hex(addr)[2:]
            else:
                raise ValueError("address must be either 0...15 or '@'")

        if not isinstance(addr, str):
            raise ValueError("address must either be an integer or a string")

        if addr.upper() in "1234567890ABCEDF@" and len(addr) == 1:
            self.addr = addr.upper()
        else:
            raise ValueError("address must be either 0...9, A...F or '@'")

    def get_address(self):
        return self.addr

    def get_raw(self):
        return "".join([self.STX, self.addr, self.cmd,
                        self.SEPARATOR, self.chksum, self.ETX])

    def __str__(self):
        return self.get_raw()

    def __repr__(self):
        return self.__str__()


class Response(object):

    ACK = chr(0x06)
    NAK = chr(0x15)

    def __init__(self, response_array):
        if len(response_array) > 5:
            self.stx = response_array[0]
            self.status = response_array[1]
            self.etx = response_array[-1]
            self.chksum = "".join(response_array[-3:-1])

            if response_array[2] == Message.SEPARATOR:
                self.response = ''
            elif response_array[-4] == Message.SEPARATOR:
                self.response = "".join(response_array[2:-4])
            else:
                raise ValueError(
                    "Invalid response given (Separator ':' not found)")
        else:
            raise ValueError("Invalid response given (Response too short: "
                             + str(len(response_array))+")")

    def get_response(self):
        return self.response

    def get_raw(self):
        return "".join([self.stx, self.status, self.response,
                        Message.SEPARATOR, self.chksum, self.etx])

    def compute_checksum(self):
        return compute_chksum(list("".join([self.status, self.response,
                                            Message.SEPARATOR])))

    def is_successful(self):
        return self.status == self.ACK

    def get_checksum(self):
        return self.chksum

    def is_valid(self):
        if self.stx is not Message.STX or self.etx is not Message.ETX:
            return False
        if not self.compute_checksum() == self.chksum:
            return False

        return True

    def __str__(self):
        return self.get_raw()


class AbstractMessage(object):
    def __init__(self):
        self.msg = Message()
        self.init()

    def init(self):
        pass

    def get_message(self):
        self._prepare_message()
        return self.msg

    def _prepare_message(self):
        pass

    def create_response(self, response):
        raise NotImplementedError()

    def __str__(self):
        return "".join([self.__class__.__name__, ':', str(self.msg)])


class AxisMessage(AbstractMessage):
    def __init__(self, cmd=''):
        self._module = 0
        self._axis = 0
        self._axis_cmd = cmd
        super(AxisMessage, self).__init__()

    def set_module(self, module):
        if not isinstance(module, (int, long)):
            raise TypeError("module must be of instance integer")

        if not module >= 0:
            raise ValueError("module must not be negative")

        self._module = module

    def set_axis(self, axis):
        if not isinstance(axis, (int, long)):
            raise TypeError("axis must be of instance integer")

        if not axis >= 0:
            raise ValueError("axis must not be negative")

        self._axis = axis

    def get_axis(self):
        return self._axis

    def get_module(self):
        return self._module

    def _prepare_message(self):
        self.msg.set_cmd("".join(['M', str(self._module), '.',
                                  str(self._axis), self._axis_cmd]))

    def create_response(self, response):
        return Response(response)


class AbstractResponse(object):
    def __init__(self, response):
        if isinstance(response, str) or isinstance(response, list):
            response = Response(response)

        if not isinstance(response, Response):

            raise TypeError("No Response given")

        self.resp = response

    def get(self):
        return self.resp.get_response()

    def get_response(self):
        return self.resp

    def is_valid(self):
        return self.resp.is_valid()

    def is_successful(self):
        return self.resp.is_successful()

    def get_bool(self):
        return self.get() == 'E'

    def __nonzero__(self):
        return self.get_bool()

    def __str__(self):
        return "".join([self.__class__.__name__, ':', str(self.resp)])


class ArbitraryMessage(AbstractMessage):
    def set_message(self, message):
        self.msg.set_cmd(message)

    def create_response(self, raw_response):
        return ArbitraryResponse(raw_response)


class ArbitraryResponse(AbstractResponse):
    pass


class ClearMessage(AbstractMessage):
    def init(self):
        self.msg.set_cmd('CR')

    def create_response(self, raw_response):
        return ClearResponse(raw_response)


class ClearResponse(AbstractResponse):
    pass


class EndPhaseMessage(AxisMessage):
    def init(self):
        self._axis_cmd = ''

    def activate(self):
        self._axis_cmd = 'MA'

    def deactivate(self):
        self._axis_cmd = 'MD'

    def create_response(self, raw_response):
        return EndPhaseResponse(raw_response)


class EndPhaseResponse(AbstractResponse):
    pass


class IsHoldingMessage(AxisMessage):
    def init(self):
        self._axis_cmd = '==H'

    def create_response(self, raw_response):
        return IsHoldingResponse(raw_response)


class IsHoldingResponse(AbstractResponse):
    pass


PARAMETER_MICROSTEP = 45
PARAMETER_CURRENT = 41
PARAMETER_STOP_CURRENT = 40
PARAMETER_FREQUENCY = 14
PARAMETER_ENABLE_BOOST = 17
PARAMETER_BOOST_CURRENT = 42
PARAMETER_CURRENT_DELAY_TIME = 43
PARAMETER_START_STOP_FREQUENCY = 4


class ParameterMessage(AxisMessage):
    def init(self):
        self._axis_cmd = ''

    def set_parameter(self, id, value):
        self._is_valid_id(id)
        self._axis_cmd = 'P' + str(id).zfill(2) + '=' + str(value)

    def get_parameter(self, id):
        self._is_valid_id(id)
        self._axis_cmd = 'P' + str(id).zfill(2) + 'R'

    def _is_valid_id(self, id):
        if not isinstance(id, (int, long)):
            raise TypeError("number must be of instance integer")

        if id < 0 or id > 100:
            raise ValueError("number must be in range [0, 99]")

    def create_response(self, raw_response):
        return ParameterResponse(Response(raw_response))


class ParameterResponse(AbstractResponse):
    pass
