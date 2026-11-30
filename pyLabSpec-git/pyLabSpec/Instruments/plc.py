#!/usr/bin/env python
# -*- coding: utf8 -*-
#
"""
This module provides a class for communicating with the plthe plc systems in
the lab.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
# standard library
import os
import sys
import socket

# third-party
try:
    import pyads
except ModuleNotFoundError:
    print("pyads library not installed.")

# local
if not os.path.dirname(
    os.path.dirname(
        os.path.realpath(__file__))) in sys.path:
    sys.path.append(
        os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


class Plc:

    def __init__(self, hostname=None):
        # self.SENDER_AMS = ''  # pc that should be connected
        self.PLC_IP = ''
        self.PLC_AMS = ''
        self.PLC_USERNAME = 'Administrator'
        self.PLC_PASSWORD = '1'
        # self.ROUTE_NAME = ''
        # self.HOSTNAME = ''

        self.set_sender_ip()

        # if hostname is None:
        #     # try to determine hostname
        #     get_local_ip()

        # pyads.open_port()
        # addr = pyads.get_local_address()
        # self.SENDER_AMS = addr.net_id
        # self.HOSTNAME = '.'.join(self.SENDER_AMS.split('.')[:4])
        # pyads.close_port()

    def get_local_ip(self):
        """
        Tries to determine the local ip
        """
        self.HOSTNAME = socket.gethostbyname(socket.gethostname())
        print(self.HOSTNAME)

    def set_sender_ip(self, hostname=None):

        if hostname is None:
            self.get_local_ip()
        else:
            self.HOSTNAME = hostname

        self.SENDER_AMS = self.HOSTNAME + '.1.1'

    def create_route(self, sender_ip, plc_ip, username='Administrator',
                     password='1', route_name='newroute', hostname=None):
        """
        Create a new route to the plc.
        """
        # self.SENDER_AMS = sender_ip + '.1.1'

        if plc_ip is not None:
            self.PLC_IP = plc_ip

        self.PLC_USERNAME = username
        self.PLC_PASSWORD = password
        self.ROUTE_NAME = route_name

        pyads.open_port()
        # addr = pyads.get_local_address()
        # self.SENDER_AMS = addr.net_id

        # maybe hostname and sender-ip is different.
        # if hostname is None:
        #     self.HOSTNAME = '.'.join(self.SENDER_AMS.split('.')[:4])
        # else:
        #     self.HOSTNAME = hostname

        pyads.set_local_address(self.SENDER_AMS)
        pyads.add_route_to_plc(self.SENDER_AMS,
                               self.HOSTNAME,
                               self.PLC_IP,
                               self.PLC_USERNAME,
                               self.PLC_PASSWORD,
                               route_name=self.ROUTE_NAME)
        pyads.close_port()

    def del_route(self):
        """
        deletes the route
        """
        pyads.open_port()
        pyads.adsDelRoute(self.SENDER_AMS)
        pyads.close_port()

    def list_parameters(self, filter_name=''):
        """
        print a list of all available parameters
        """

        with pyads.Connection(self.PLC_AMS, 851) as plc:
            if plc.is_open is True:
                all_sym = plc.get_all_symbols()
                for sym in all_sym:
                    if filter_name in sym.name:
                        print(sym.name)

            else:
                print("Connection could not be established!")
        # if hasattr(self, 'conn') is False:
        #     self.open()
        # elif self.conn.is_open is False:
        #     self.open()

        # all_sym = self.conn.get_all_symbols()
        # for sym in all_sym:
        #     if filter_name in sym.name:
        #         print(sym.name)

    def open(self):
        self.conn = pyads.Connection(self.PLC_AMS, 851)
        self.conn.open()

    def close(self):
        if self.conn.is_open is True:
            self.conn.close()

    def read_parameter(self, name):

        with pyads.Connection(self.PLC_AMS, 851) as plc:
            if plc.is_open is True:
                try:
                    # sym = plc.get_symbol(name)
                    # value = sym.read()
                    value = plc.read_by_name(name)
                    print(value)
                except pyads.ADSError:
                    print('Parameter not found')
                    return
        # if hasattr(self, 'conn') is False:
        #     self.open()
        # elif self.conn.is_open is False:
        #     self.open()

        # try:
        #     # sym = plc.get_symbol(name)
        #     # value = sym.read()
        #     value = self.conn.read_by_name(name)
        #     print(value)
        # except pyads.ADSError:
        #     print('Parameter not found')
        #     return

        return value


class CasacPlc(Plc):

    def __init__(self):
        Plc.__init__(self)
        self.PLC_IP = '130.183.132.127'
        self.PLC_AMS = '130.183.132.127.1.1'


class JetPlc(Plc):

    def __init__(self):
        Plc.__init__(self)
        self.PLC_IP = '172.16.27.50'
        self.PLC_AMS = '172.16.27.50.1.1'
