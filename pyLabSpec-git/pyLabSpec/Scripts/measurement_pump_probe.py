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

from Instruments.instrument import Settings 
from Instruments import awg as pyawg
from Instruments import scope as pyscope
from Instruments import synthesizer, delay_generator
from Instruments import pressure_gauges 
from Instruments import digitizer
from Instruments import valves

import Simulations.waveformbuilder as wb

import numpy as np

from Spectrum import spectrum

from settings import *

if sys.version_info[0] == 3:
    xrange = range

#s1 = synthesizer.PSG_signal_generator('172.16.28.30', port = 5025, com = 'TCPIP')

#s2 = synthesizer.PSG_signal_generator('172.16.28.31', port = 5025, com = 'TCPIP')

data_dir = '/home/cendres/Measurements/Rabi/'

dg_settings = Settings()
awg_settings = Settings()
scope_settings = Settings()
synt_lo_settings = Settings()
synt_pump_settings = Settings()
pg_settings = Settings()
v_settings1 = Settings()
v_settings2 = Settings()


# Settings for delay generator
#dg_settings.trigger_source = 1
#dg_settings.trigger_level = 0.8
#dg_settings.delay_C = ('T0', 0.0)
#dg_settings.delay_D = ('C', 1.3e-6)
#dg_settings.level_out_CD = 2.5
#dg_settings.level_offset_CD = 0.0
#dg_settings.level_polarity_CD = 'pos' 

dg_settings.delay_A = ('T0', 0.0)
dg_settings.delay_B = ('A', 2.53e-05)
dg_settings.delay_C = ('T0', 0.0)
dg_settings.delay_D = ('C', 2.5e-05)
dg_settings.delay_E = ('T0', 0.0)
dg_settings.delay_F = ('E', 2.53e-05)
dg_settings.delay_G = ('T0', 0.0)
dg_settings.delay_H = ('G', 0.0)
dg_settings.delay_T0 = ('T0', 0.0)
dg_settings.delay_T1 = ('T0', 2.5325e-05)
dg_settings.level_offset_AB = 0.0
dg_settings.level_offset_CD = 0.0
dg_settings.level_offset_EF = 0.0
dg_settings.level_offset_GH = 0.0
dg_settings.level_offset_T0 = 0.0
dg_settings.level_out_AB = 2.5
dg_settings.level_out_CD = 2.5
dg_settings.level_out_EF = 2.5
dg_settings.level_out_GH = 2.5
dg_settings.level_out_T0 = 2.5
dg_settings.level_polarity_AB = 'neg'
dg_settings.level_polarity_CD = 'neg'
dg_settings.level_polarity_EF = 'neg'
dg_settings.level_polarity_GH = 'pos'
dg_settings.level_polarity_T0 = 'pos'
dg_settings.trigger_level = 0.1
dg_settings.trigger_source = 2


# Settings for aribrary waveform generator
awg_settings.samplerate = 12.0e9
awg_settings.samplerate_external = 12.0e9
awg_settings.current_mode = 'STS'
awg_settings.direct_mode = 'SPEED'
awg_settings.selected_out_ch1 = 'AC'
awg_settings.selected_out_ch2 = 'AC'
awg_settings.output_voltage_ch1 = 0.7
awg_settings.output_voltage_ch2 = 0.7
awg_settings.amp_output_ch1 = 1
awg_settings.amp_output_ch2 = 1
awg_settings.trigger_mode_ch1 = 'TRIGGERED'
awg_settings.trigger_mode_ch2 = 'TRIGGERED'
awg_settings.trigger_frequency = 1.0
awg_settings.trigger_source = 'EXT' #'INT'
awg_settings.trigger_threshold = 1.0
awg_settings.arming_mode_ch1 = 'self'
awg_settings.arming_mode_ch2 = 'self'
awg_settings.oscillator_frequency = 100.0e6
awg_settings.reference_oscillator = 'AXI'
awg_settings.sync1_amplitude = 0.5
awg_settings.sync2_amplitude = 0.5
awg_settings.samp1_amplitude = 0.5
awg_settings.samp2_amplitude = 0.5
awg_settings.sync1_offset = 0.25
awg_settings.sync2_offset = 0.25
awg_settings.samp1_offset = 0.25
awg_settings.samp2_offset = 0.25
awg_settings.sample_clock_source = 'EXT'

# Settings for scope
scope_settings.samplerate = 5.0e9
scope_settings.acquisition_mode = 'SEGH' # segemented - high resolution
scope_settings.horizontal_range = 10.0e-6 
scope_settings.horizontal_position = scope_settings.horizontal_range * 0.5 \
        + 0.3e-6 
scope_settings.average_mode = True
scope_settings.num_averages = 256
scope_settings.display_ch1 = True
scope_settings.vertical_range_ch1 = 8.0e-3
scope_settings.vertical_unit_ch1 = 'VOLT'
scope_settings.display_ch3 = True
scope_settings.vertical_range_ch3 = 8.0e-3
scope_settings.vertical_unit_ch3 = 'VOLT'
scope_settings.byte_order = 'LSBF'
scope_settings.encoding = 'WORD'
scope_settings.reference_clock = 'EXT'

# Settings for synthesizer
synt_lo_settings.frequency = 22000.0 # MHz
synt_lo_settings.power = 0.0 # dBm
synt_lo_settings.host = SYNTHESIZER_HOST
synt_lo_settings.port = SYNTHESIZER_PORT

synt_pump_settings.host = SYNTHESIZER2_HOST
synt_pump_settings.port = SYNTHESIZER2_PORT

# Settings for Gauge Controller
pg_settings.host = TPG_HOST
pg_settings.port = TPG_PORT
pg_settings.com = 'TCPIP'

# Settings for Valve Controller (MOXA) - In
v_settings1.host = MOXA_HOST1
v_settings1.port = MOXA_PORT1
v_settings1.com = 'TCPIP'
# Settings for Valve Controller (MOXA) - Out
v_settings2.host = MOXA_HOST2
v_settings2.port = MOXA_PORT2
v_settings2.com = 'TCPIP'


# Methods to initialize instruments
def init_awg(settings = awg_settings, apply_settings = True):
    """
    Sets initial parameters of the awg.
    """
    awg = pyawg.AWG(host = AWG_HOST, port = AWG_PORT ) 
    time.sleep(2)
    if apply_settings:
        awg.apply_settings(settings = awg_settings)

    awg.chirped_pulse_delay = 0.0002

    awg.write(':TRIG:SOUR:ENAB EVEN')
    awg.set_arming_mode(channel = 1, mode = 'ARM')
    awg.set_arming_mode(channel = 2, mode = 'ARM')
    return awg

def init_scope(settings = scope_settings, apply_settings = True):
    scope = pyscope.initScope()
    if apply_settings:
        scope.apply_settings(settings = settings)
    #scope.read_settings()
    return scope

def init_digitizer(mode = 'segmented', num_averages = 20000):
    digi = digitizer.Digitizer()
    digi.set_trigger_source('ext')
    digi.set_acquisition_mode(mode=mode)
    digi.set_num_acquisitions(num_acquisitions=num_averages)
    digi.configure_acquisition()
    digi.calibrate()

    return digi

def init_synthesizer(settings = synt_lo_settings):
    synt = synthesizer.PSG_signal_generator(settings.host, 
                                            settings.port, 
                                            com = 'TCPIP')
    #synt.set_frequency(settings.frequency)
    #synt.switch_rf_power('On')
    #synt.set_power_level(settings.power)
    return synt

def init_delay_generator(settings = dg_settings, apply_settings = True):
    dgen = delay_generator.SRS_Delay_Generator(DG_HOST, port = 5024, com = 'TCPIP')
    if apply_settings:
        dgen.apply_settings(settings = settings)
    return dgen


def set_frequency(frequency, pulselength, delaylength, phase, segment = 1):
    awg.stop_immediate()
    dgen.apply_settings(delay_D = ('C', (pulselength + delaylength) * 1.0e-6 +
                                   0.2e-6))
    awg.upload_singletone(segment, freq = frequency, pulselength = pulselength,
                        delaylength = delaylength , phase = phase)
    time.sleep(1.0)
    awg.start_immediate()


#-----------------------------------------------------------------------
# Class to manage measurement (uses scope)
#-----------------------------------------------------------------------

class Measurement():
    """
    Class to control measurements of the pump - probe configuration
    """

    CHANNELS = ['CHAN1']
    MAX_PUMP_POWER = -20.0 

    # Initial delay of the synthezier-pulse (compared to the chirped pulse)
    # after the internal pulse trigger is fired 
    initial_pulse_delay = 0.7e-6 #1.3e-6
    # delay of the chirped pulse after the internal pulse trigger of the
    # synthesizer is fired
    chirped_pulse_delay = 200.0e-6 # 200 microsec.

    # dictionary of measurements to be done
    measurements = {}
    
    def __init__(self):
        # initialize instruments
        try:
            print("Connect AWG")
            self.awg = init_awg()
            print("Connected.")
        except Exception as e:
            print("Could not connect to AWG:")
            print(e)
        print("\n\n")
        try:
            print("Connect Scope")
            self.scope = init_scope()
            print("Connected.")
        except:
            print("Could not connect to Scope.")
        print("\n\n")
        try:
            print("Connect to LO-Synthesizer.")
            self.s1 = init_synthesizer(settings = synt_lo_settings)
            print("Connected")
        except:
            print("Could not connect to LO-Synthesizer.")
        print("\n\n")
        try:
            print("Connect to Pump-Synthesizer.")
            self.s2 = init_synthesizer(settings = synt_pump_settings)
            print("Connected")
        except:
            print("Could not connect to Pump-Synthesizer.")
        print("\n\n")
        try:
            print("Connect to Delay - Generator")
            self.dg = init_delay_generator(settings = dg_settings,
                                           apply_settings = True)
            self.dg.print_settings()
            print("Connected")
        except:
            print("Could not connect to Delay Generator.")
        print("\n\n")
        try:
            print("Connect to Gauge Controller")
            self.gauges = pressure_gauges.PfeifferDualGauge(host = pg_settings.host, 
                                               port = pg_settings.port,
                                               com = pg_settings.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")
        try:
            print("Connect to Valve Controller - In")
            self.valve_in = valves.RVC300(host = v_settings1.host, 
                                               port = v_settings1.port,
                                               com = v_settings1.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")

        try:
            print("Connect to Valve Controller - Out")
            self.valve_out = valves.RVC300(host = v_settings2.host, 
                                               port = v_settings2.port,
                                               com = v_settings2.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")


    def __del__(self):
        try:
            self.gauges.close()
        except:
            pass

    def save_settings(self, filename, wdir = data_dir, comment = None):
        """
        prints the settings of all instruments to file

        """
        f = open(wdir + filename, 'w')

        # print AWG settings
        f.write("# ------------------------------------- \n")
        f.write("# AWG \n")
        f.write("# ------------------------------------- \n")

        for ck in sorted(self.awg.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.awg.settings)[ck]))

        # print Scope settings
        f.write("# ------------------------------------- \n")
        f.write("# Scope \n")
        f.write("# ------------------------------------- \n")

        for ck in sorted(self.scope.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.scope.settings)[ck]))

        # print Synthesizer settings
        f.write("# ------------------------------------- \n")
        f.write("# Synthesizer \n")
        f.write("# ------------------------------------- \n")

        #for ck in sorted(self.s1.settings.__dict__.keys() ):
        #    f.write("%s: %s \n" % (ck, vars(self.s1.settings)[ck]))

        # print Delay Generator settings
        f.write("# ------------------------------------- \n")
        f.write("# Delay generator \n")
        f.write("# ------------------------------------- \n")

        for ck in sorted(self.dg.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.dg.settings)[ck]))

        # print General settings
        f.write("# ------------------------------------- \n")
        f.write("# General \n")
        f.write("# ------------------------------------- \n")

        f.write(" Comment: \n")
        if comment is not None:
            f.write(comment)
        # for ck in sorted(self.settings.__dict__.keys() ):
        #    f.write("%s: %s \n" % (ck, vars(self.settings)[ck]))

        f.close()


    def set_working_dir(self, wdir):
        """
        Sets the working directory where all measurements are stored.

        :param wdir: Directory path 
        :type wdir: string
        """
        self.wdir = wdir

    def set_widths(self, widths):
        """
        Define a list of widths that will be probed.
        
        :param widths: list of widths in microseconds.
        :type widths: list
        """
        self.widths = widths

    def set_delays(self, delays):
        """
        Define a list of delays between pump and probe pulse that will be
        probed.

        :param delays: list of delays in microseconds.
        :type delays: list
        """
        self.delays = delays

    def add_measurement(self, 
                        name,
                        fname,
                        wdir,
                        pump_pulse_frequency,
                        pump_pulse_length=2.0,
                        pump_pulse_amplitude=0.1,
                        pump_pulse_phase = 0.0,
                        pump_pulse_rise_time=0.0005,
                        pump_pulse_fall_time=0.0005,
                        probe_pulse_span = 5000.0,
                        probe_pulse_direction = 'increasing',
                        probe_pulse_length = 0.2,
                        probe_pulse_rise_time = 0.0005,
                        probe_pulse_fall_time = 0.0005,
                        probe_pulse_amplitude = 1.0,
                        probe_pulse_delay_length = 0.0,
                        loops_per_acquisition = 50.0,
                        widths = None,
                        delays = None
                       ):

        if delays is None:
            if hasattr(self, 'delays'):
                delays = self.delays

        if delays is None:
            print("Empty list of delays is applied!")
            delays = []
        
        if widths is None:
            if hasattr(self, 'widths'):
                widths = self.widths

        if widths is None:
            print("Empty list of widths is applied!")
            widths = []

        self.measurements[name] = {
            'fname': fname,
            'wdir': wdir,
            'pump_pulse_frequency': pump_pulse_frequency,
            'pump_pulse_amplitude': pump_pulse_amplitude,
            'pump_pulse_phase': pump_pulse_phase,
            'pump_pulse_length': pump_pulse_length,
            'pump_pulse_rise_time': pump_pulse_rise_time,
            'pump_pulse_fall_time': pump_pulse_fall_time,
            'probe_pulse_span': probe_pulse_span,
            'probe_pulse_direction': probe_pulse_direction,
            'probe_pulse_length': probe_pulse_length,
            'probe_pulse_rise_time': probe_pulse_rise_time,
            'probe_pulse_fall_time': probe_pulse_fall_time,
            'probe_pulse_amplitude': probe_pulse_amplitude,
            'probe_pulse_delay_length': probe_pulse_delay_length,
            'pump_pulse_widths': widths,
            'delays': delays,
            'probe_seg_ids': None,
            'pump_seg_ids': None,
            'loops_per_acquisition': loops_per_acquisition,
        }

    def init_measurement(self):
        """
        Initialize measurement. Upload Segments.
        """
        # Determine which probe pulses are needed
        self.probe_pulses = []
        for key in self.measurements:
            id = 0
            found = False
            for probe in self.probe_pulses:
                found = True
                for par in self.measurements[key].keys():
                    if par[:11] != 'probe_pulse':
                        continue
                    if self.measurements[key][par] \
                       != probe[par]:
                        found = False
                        break
                if found:
                    break
                id += 1

            if not found:
                probe = {}
                for par in self.measurements[key].keys():
                    if par[:11] == 'probe_pulse':
                        probe[par] = self.measurements[key][par]
                id = len(self.probe_pulses)
                self.probe_pulses.append(probe)

            self.measurements[key]['probe_pulse_id'] = id

        # Upload probe pulse segments

        for probe in self.probe_pulses:
            if probe['probe_pulse_direction'] == 'decreasing':
                start_freq = (0.5 * probe['probe_pulse_span'])
            else:
                start_freq = -(0.5 * probe['probe_pulse_span'])
            segs = self.awg.upload_qpsk_chirp(
                start_freq,
                -start_freq,
                pulse_length = probe['probe_pulse_length'],
                delay_length = probe['probe_pulse_delay_length'],
                amplitude = probe['probe_pulse_amplitude'],
                rise_time = probe['probe_pulse_rise_time'],
                fall_time = probe['probe_pulse_fall_time'],
                segments = [],
                syncmarker_segment = True
                )
            probe['seg_ids'] = segs

        # Upload pump pulse segments

        self.pump_pulses = []
        for key in self.measurements:
            id = 0
            found = False
            for pump in self.pump_pulses:
                found = True
                for par in self.measurements[key].keys():
                    if par[:10] != 'pump_pulse':
                        continue
                    if self.measurements[key][par] \
                       != pump[par]:
                        found = False
                        break
                if found:
                    break
                id += 1

            if not found:
                pump = {}
                for par in self.measurements[key].keys():
                    if par[:10] == 'pump_pulse':
                        pump[par] = self.measurements[key][par]
                id = len(self.pump_pulses)
                self.pump_pulses.append(pump)
            self.measurements[key]['pump_pulse_id'] = id


        # New segements are attached at the end of the segment table
        defined_segments = self.awg.get_defined_segments()
        seg_id = max(defined_segments.keys()) + 1

        for pump in self.pump_pulses:
            segs = self.awg.upload_pump_pulses_width(seg_id,
                                                     pump['pump_pulse_frequency'],
                                                     pump['pump_pulse_widths'],
                                                     pump['pump_pulse_amplitude'],
                                                     pulse_length =
                                                     pump['pump_pulse_length'],
                                                     rise_time =
                                                     pump['pump_pulse_rise_time'],
                                                     fall_time =
                                                     pump['pump_pulse_fall_time'],
                                                     phase =
                                                     pump['pump_pulse_phase'])

            pump['seg_ids'] = segs
            seg_id = max(segs) + 1

        self.init_sequence()

        return self.probe_pulses, self.pump_pulses

    def init_sequence(self, keys = None):
        """
        """
        if keys is None:
            keys = self.measurements

        stabi_idx = 0 # first index in the stabi -table
        for key in keys:
            probe_segs = self.probe_pulses[self.measurements[key]['probe_pulse_id']]['seg_ids']
            pump_segs = self.pump_pulses[self.measurements[key]['pump_pulse_id']]['seg_ids']
            loops_per_acquisition = self.measurements[key]['loops_per_acquisition']
            # calcuate delays in seconds
            pump_probe_delays = np.array(self.measurements[key]['delays']) * 1.0e-6

            num_pulses = len(probe_segs[1:]) * len(pump_segs)
            self.measurements[key]['probe_seg_ids'] = probe_segs
            self.measurements[key]['pump_seg_ids'] = pump_segs 
            
            # Create and upload sequences
            entry = self.awg.set_multipump_qpsk_delay_sequence(probe_segs[0],
                                                               probe_segs[1:],
                                                               pump_segs,
                                                               pump_probe_delays,
                                                               delays = None,
                                                               sequence_loop_count=\
                                                               loops_per_acquisition ,
                                                               stabi_idx = stabi_idx
                                                               )
            self.measurements[key]['sequence_id'] = stabi_idx
            stabi_idx = entry[0]


    def do_measurements(self, 
                        num_averages,
                        keys = None,
                        comment = '', 
                        signal_channel = [1,2]):
        """
        """
        num_segments = self.get_num_segments()

        if keys is None:
            keys = self.measurements

        for key in keys:
            print("Start measurement: %s" % key)

            seq_id = self.measurements[key]['sequence_id']
            wdir = self.wdir + self.measurements[key]['wdir']
            fname = self.measurements[key]['fname']
            # calculate number of pulses
            num_probe_segs = len(self.measurements[key]['probe_seg_ids']) - 1
            num_pump_segs = len(self.measurements[key]['pump_seg_ids'])
            num_pump_probe_delays = len(self.measurements[key]['delays'])

            num_pulses = num_probe_segs * \
                    (1 + num_pump_segs + num_pump_probe_delays)

            # select the new sequence
            self.awg.select_stabi_sequence(seq_id, channel=1)
            self.awg.select_stabi_sequence(seq_id, channel=2)
            
            # acquire and get data
            dat = self.deep_integration_multipulse(fname, 
                                                 num_segments,
                                                 num_pulses, 
                                                 num_averages, 
                                                 wdir = wdir, 
                                                 comment = comment,
                                                 signal_channel = signal_channel)
            del(dat)

    def save_measurement(self, fname, wdir = None):
        """
        Save measurement configuration.

        :param fname: filename
        :type fname: str
        :param wdir: directory (default dir is used if None)
        :type wdir: str
        """
        if wdir is None:
            wdir = self.wdir

        if wdir is not None:
            if not os.path.exists(wdir):
                os.makedirs(wdir)
            if wdir[-1] != '/':
                wdir += '/'

        f = open(wdir + fname, 'w')
        f.write("%s" % self.measurements)
        f.close()

    def set_lo_frequency(self, lo_freq):
        # Lo for up-and downconversion
        self.s1.set_frequency(lo_freq)

        # upload chirped pulse
        # set power levels

    def set_pump_pulse(self, width = 1.0e-6, delay = 0.0, rate = 1000.0):
        """
        Generates a pump-pulse at the synthesizer with the specified width that
        ends before the probe pulse. The delay between the end of the pump pulse
        and the beginning of the probe pulse is defined by the argument 'delay'.

        :param width: width of the pump pulse [s]
        :type width: float
        :param delay: delay between pump pulse and chirped pulse [s]
        :type delay: float
        :param rate: pulse rate[Hz]
        :type rate: float
        """

        # calculates the initial delay of the pump pulse (the beginning of the
        # probe pulse is fixed by chirped_pulse_delay (time between synthesizers
        # - sync trigger and probe pulse
        pulse_delay = self.initial_pulse_delay + self.chirped_pulse_delay - delay - width
        pulse_period = 1.0 / rate
        min_pulse_period = (pulse_delay + delay + width) / 0.9
        max_pulse_rate = 1.0 / min_pulse_period

        if pulse_delay < 0.0:
            print("Negative pulse delay time (%lf) " % (pulse_delay))
            print("\nError: Either increase 'chriped - pulse - delay or \
                    shorten delay or width. \n \
                    Pulse-delay-time = chirped-pulse-delay - delay - \
                    width in order to protect low noise amplifiers from damage")
            return

        if pulse_period < min_pulse_period:
            print("Selected rate is too high. \n Maximum rate is 90 percent of \
                    the chirped-pulse-delay + delay + width = %lf" %
                  min_pulse_period)
            print("Pulse rate will be set to max. rate = %lf" % max_pulse_rate)
            rate = max_pulse_rate

        rf_on = self.s2.get_rf_power_state()
        if rf_on == 1:
            self.s2.switch_rf_power('OFF')
        dummy = self.s2.get_opc()

        self.s2.set_pulse_period(pulse_period)
        self.s2.set_pulse_width(width)
        self.s2.set_pulse_delay(pulse_delay)

        if rf_on == 1:
            self.s2.switch_rf_power('ON')
        dummy = self.s2.get_opc()

    def set_pump_frequency(self, freq):
        # Lo for upconversion
        self.s2.set_frequency(freq)

    def set_pump_power_level(self, power):
        """
        Sets the power level of the pump-pulse.
        """
        if power > self.MAX_PUMP_POWER:
            cur_val = self.s2.get_power_level()
            print("Requested power level (%lf dBm) above Safety-Settings \
                    (%lf dBm).\n Change safety - settings if needed.")
            print("Keep current settings p = %lf dBm" % cur_val  )
            return

        self.s2.set_power_level(power)

    def copy_segment_data(self, seg_source, seg_target, channel = 1, marker = 3,
                          marker_sample_end = None):
        """
        """
        defined_segments = self.awg.get_defined_segments(channel = channel)
        if seg_source not in defined_segments.keys():
            print("Segment %d not defined" % seg_source)
            return
        len_data = int(defined_segments[seg_source])
        if marker_sample_end is None:
            marker_sample_end = len_data 
        self.awg.write(':TRAC%d:DATA? %d, 0, %d' % (channel, seg_source, len_data))
        sc = self.awg.read()

        self.awg.check_for_error()

        if seg_target in defined_segments.keys():
            self.awg.delete_segment(seg_target, channel = channel)

        self.awg.define_segment(channel, len_data, seg_target)

        a_sc = [int(i) for i in sc.split(',')]
        # delete all markers
        for i in xrange(len(a_sc)):
            if a_sc[i] % 4 != 0:
                # print i, a_s2c1[i] % 4, i % 48, i % 64
                a_sc[i] -= a_sc[i] % 4

        a_sc_new = np.array([a_sc[i] + marker if i < marker_sample_end else a_sc[i] for i in
                           xrange(len(a_sc)) ], dtype = np.int16)

        num_blocks = len_data / 4800
        if num_blocks % len_data > 0:
            num_blocks += 1
        self.awg.check_for_error()

        for i in xrange(num_blocks):
            block_data = ','.join(['%d' % d for d in a_sc_new[i * 4800:(i + 1) * 4800]])
            if len(block_data) > 0:
                cmd = ":TRAC%d:DATA %d,%d,%s" % (channel, seg_target, i * 4800, block_data)
                self.awg.write(cmd)
        
        # self.awg.check_for_error()


    def upload_chirped_pulse(self, 
                             segment_id,
                             start_freq, 
                             stop_freq, 
                             pulse_length,
                             freq_lo = None,
                             delay = 0.0, 
                             phase = 0.0, 
                             amplitude = 1.0,
                             rise_time = 0.0,
                             fall_time = 0.0, 
                             samplemarker = True,
                             syncmarker = True
                            ):
        """
        Uploads a chirpd pulse to arbitrary waveform generator.

        :param segment_id: Segment-id to which the waveform is written
        :type segment_id: int
        :param start_freq: Start-Frequency of the chirped pulse in MHz.
        :type start_freq: float
        :param stop_freq: Stop-Frequency of the chirped pulse in MHz.
        :type stop_freq: float
        :param pulse_length: Length of the chirped pulse in microseconds.
        :type pulse_length: float
        :param freq_lo: Local oscillator frequency in MHz. If set then \
                Start- and Stop-Frequency are converted.
        :type freq_lo: float
        :param delay: Initial delay in microseconds.
        :type delay: float
        :param phase: Initial phase in degree.
        :type phase: float
        :param amplitude: relative amplitude (0 - 1.0)
        :type amplitude: float
        :param rise_time: Rise-time of the pulse in microseconds.
        :type rise_time: float
        :param fall_time: Fall-time of the pulse in microseconds.
        :type fall_time: float
        :param samplemarker: set samplemarker while pulse is active.
        :type samplemarker: boolean
        :param syncmarker: set syncmarker while pulse is active.
        :type syncmarker: boolean
        """

        self.awg.upload_chirp(segment_id, start_freq = start_freq, stop_freq =
                              stop_freq, freq_lo = freq_lo, pulselength =
                              pulse_length, delaylength = delay, phase = phase,
                              amplitude = amplitude,
                              rise_time = rise_time, fall_time = fall_time,
                              samplemarker = samplemarker,
                              syncmarker = syncmarker)
        
        self.awg.check_for_error()

        return segment_id

    def set_2pulse_sequence(self, seg1, seg2, delay1 = None, delay2 = None):
        """
        Generates a sequence of two pulses with delay times in the STABI - Table of the
        AWG (delay1, seg1, delay2, seg2).

        :param delay1: Delay before the first pulse [s]
        :type delay1: float
        :param seg1: segment-id of the first pulse
        :type seg1: int
        :param delay2: Delay before the second pulse [s]
        :type delay2: float
        :param seg2: segment-id of the second pulse
        :type seg2: int
        """
        if delay1 is None:
            delay1 = self.chirped_pulse_delay
        if delay2 is None:
            delay2 = self.chirped_pulse_delay

        # Calculate delays in units of samples
        srate = self.awg.get_samplerate()
        num_samples_delay1 = srate * delay1 
        num_samples_delay2 = srate * delay2

        # create delay1 - row
        self.awg.create_stabi_table_entry(0, entry_type=pyawg.IDLE_DELAY,
                               control_parameter=2415919104, idle_delay =
                                   num_samples_delay1)
        # create pulse1 - row
        self.awg.create_stabi_table_entry(1, entry_type=pyawg.DATA,
                                   control_parameter=16777216, segment_id = seg1)

        # create delay2 - row
        self.awg.create_stabi_table_entry(2, entry_type=pyawg.IDLE_DELAY,
                               control_parameter=2147483648, idle_delay =
                                   num_samples_delay2)
        # create pulse2 - row
        self.awg.create_stabi_table_entry(3, entry_type=pyawg.DATA,
                                   control_parameter=1090519040, segment_id = seg2)

        self.awg.check_for_error()

    def upload_pump_pulses_width(self, first_segment, frequency, widths,
                                 amplitude = 1.0, 
                                 pulse_length = None,
                                 rise_time = 0.05,
                                 fall_time = 0.05,
                                 phase = 0.0
                                ):
        """
        Upload pump pulses with different pulse widths. A delay will be
        generated if the pulse_length is larger than the width specified in widths.

        :param first_segment: id of the segment to which the first pump pulse is
        uploaded.
        :type first_segment: int
        :param frequency: Frequency in MHz of the pump pulse.
        :type frequency: float
        :param widths: List of pulse widths.
        :type widths: list of float
        :param amplitude: rel. amplitude of the pulse
        :type amplitude: float
        :param pulse_length: Length of the pulses including delay in ms (wo
        rise and fall time. 
        :type pulse_length: float

        :returns: list with uploaded segments.
        :rtype: list
        """
        if pulse_length is None:
            pulse_length = max(widths)
        
        seg_id = first_segment 
        seg_list = []
        for width in widths:

            delay = pulse_length - width
            if delay < 0.0:
                delay = 0.0

            self.upload_chirped_pulse(seg_id, frequency, frequency, width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      amplitude = amplitude,
                                      phase = phase,
                                      fall_time=fall_time, 
                                      samplemarker=False,
                                      syncmarker=False)
            seg_list.append(seg_id)
            seg_id += 1
        return seg_list

    def upload_qpsk_pulses_different_amplitude(self, 
                                               first_segment, 
                                               frequency,
                                               amplitudes,
                                               delay = 0.0,
                                               width = 1.0,
                                               rise_time = 0.05,
                                               fall_time = 0.05
                                              ):
        """
        Upload qpsk pulses with different pulse amplitude.

        :param first_segment: id of the segment to which the first pump pulse is
        uploaded.
        :type first_segment: int
        :param frequency: Frequency in MHz of the pump pulse.
        :type frequency: float
        :param amplitudes: list of rel. amplitudes
        :type amplitudes: list of float
        :param delay: initial delay of the pulses in microseconds
        :type delay: float
        :param widths: pulse widths in microseconds
        :type widths: float
        """
        
        seg_id = first_segment 
        syncmarker = True
        for amp in amplitudes:
            # 0 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 0.0,
                                      amplitude = amp,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            syncmarker = False
            seg_id += 1

            # 90 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 90.0,
                                      amplitude = amp,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1

            # 180 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 180.0,
                                      amplitude = amp,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1

            # 270 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 270.0,
                                      amplitude = amp,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1

    def upload_qpsk_pulses_different_width(self, 
                                           first_segment, 
                                           frequency,
                                           widths,
                                           amplitude = 1.0,
                                           delay = 0.0,
                                           rise_time = 0.05,
                                           fall_time = 0.05
                                          ):
        """
        Upload qpsk pulses with different pulse widths.

        :param first_segment: id of the segment to which the first pump pulse is
        uploaded.
        :type first_segment: int
        :param frequency: Frequency in MHz of the pump pulse.
        :type frequency: float
        :param widths: list of pulse widths in microseconds
        :type widths: list of float
        :param amplitude: rel. amplitude (0-1)
        :type amplitude: float
        :param delay: initial delay of the pulses in microseconds
        :type delay: float
        :param widths: list of pulse widths in microseconds
        :type widths: list of float
        """
        
        seg_id = first_segment 
        syncmarker = True
        for width in widths:
            # 0 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 0.0,
                                      amplitude = amplitude,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            syncmarker = False
            seg_id += 1

            # 90 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 90.0,
                                      amplitude = amplitude,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1

            # 180 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 180.0,
                                      amplitude = amplitude,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1

            # 270 deg pulse
            self.upload_chirped_pulse(seg_id, 
                                      frequency, 
                                      frequency, 
                                      width, 
                                      delay = delay, 
                                      rise_time=rise_time, 
                                      phase = 270.0,
                                      amplitude = amplitude,
                                      fall_time=fall_time, 
                                      samplemarker=True,
                                      syncmarker=syncmarker)
            seg_id += 1


    def set_multipulse_sequence(self, segments, delays = None):
        """
        Generates a sequence of pulses with delay times in the STABI - Table of the
        AWG (delay1, seg1, delay2, seg2, ...).

        :param segments: list of segment-ids of the pulses
        :type segments: list of int
        :param delays: Delay before the next pulse [s]
        :type delays: float
        """
        num_samples_delay = [] 

        if type(segments) != list:
            print("segments is not a list!")
            return

        if delays is None:
            delays = []
            # create standard delay set before each segment.
            for i in xrange(len(segments)):
                delays.append(self.chirped_pulse_delay)

        # Calculate delays in units of samples
        srate = self.awg.get_samplerate()
        for delay in delays:
            num_samples_delay.append(srate * delay)

        # create delay1 - row
        self.awg.create_stabi_table_entry(0, entry_type=pyawg.IDLE_DELAY,
                               control_parameter=2415919104, idle_delay =
                                   num_samples_delay[0])
        # create pulse1 - row
        self.awg.create_stabi_table_entry(1, entry_type=pyawg.DATA,
                                   control_parameter=16777216, segment_id =
                                          segments[0])

        # loop over segments
        seg_idx = 1
        delay_idx = 1
        stabi_idx = 2
    
        num_loops = max(len(segments), len(delays))

        for i in xrange(1, num_loops):
            if delay_idx < len(delays):
                # create another delay - row
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay =
                                                  num_samples_delay[delay_idx])
                delay_idx += 1
                stabi_idx += 1
            if seg_idx < len(segments):
                if (i == num_loops - 1) and (seg_idx == len(segments) - 1):
                    # set marker end bit
                    control_param = 1090519040
                else:
                    control_param = 16777216

                # create another pulse - row
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=control_param, 
                                                  segment_id = segments[seg_idx])
                seg_idx += 1
                stabi_idx += 1

        self.awg.check_for_error()
          
    def set_multipump_qpsk_delay_sequence(self, 
                                          first_segment, 
                                          qpsk_segments,
                                          pump_segments,
                                          pump_probe_delays,
                                          delays = None):
        """
        Usually used to create a sequence that allows to probe the signal as a
        function of pump pulse width and delay time.

        Generates a sequence of pump pulses followed by qpsk-probe pulses in the
        STABI - Table of the AWG. The last pump pulse is repeated for each delay
        specified in pump_probe_delays and probed after the delay time.

        :param first_segment: Id of the first segment (This segment has to
        contain the sync-marker
        :type first_segment: int
        :param qpsk_segments: list of four segment-ids that contain the qpsk - pulses
        :type qpsk_segments: list of int
        :param pump_segments: list of segment-ids that contain the pump pulses
        :type pump_segments: list of int
        :param pump_probe_delays: list of delays that have to be probed 
        :type pump_probe_delays: list of float
        :param delays: Delay before the next pulse [s]
        :type delays: float
        """
        # ---------------------------------------------
        # test if arguments are valid
        # ---------------------------------------------

        if type(qpsk_segments) != list:
            print("segments is not a list!")
            return

        if len(qpsk_segments) != 4:
            print("Four segments are needed for QPSK (0,90,180,270) deg!")
            return
        
        if type(pump_segments) != list:
            print("Pump segments have to be defined as list!")
            return

        if delays is None:
            delays = []
            # create standard delay set before each segment.
            for i in xrange(4):
                delays.append(self.chirped_pulse_delay)

        # ----------------------------------------------
        # convert delay times into number of samples
        # ----------------------------------------------
        srate = self.awg.get_samplerate()       
        num_samples_delay = [int(srate * delay) for delay in delays] 
        pump_probe_delay_samples = [int(srate * delay) for delay in
                                    pump_probe_delays]

        # initialize some values for loops
        stabi_idx = 0
        num_pump_loops = len(pump_segments)
        num_delay_loops = len(pump_probe_delays)



        # -----------------------------------------------------
        # CREATE REFERENCE SEQUENCE NO PUMP
        # ----------------------------------------------------#

        # create delay1 - row
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.IDLE_DELAY,
                                          control_parameter=2415919104, 
                                          idle_delay = num_samples_delay[0])
        stabi_idx += 1
        # create first pulse - row (first probe pulse contains sync-marker!!!)
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.DATA,
                                          control_parameter=16777216, 
                                          segment_id = first_segment)
        
        stabi_idx += 1

        for i in xrange(1,4):
            # create 90, 180, and 270 degree pulse with delay
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.IDLE_DELAY,
                                              control_parameter=2147483648, 
                                              idle_delay = num_samples_delay[i])

            stabi_idx += 1
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.DATA,
                                              control_parameter=16777216, 
                                              segment_id = qpsk_segments[i])
     
            stabi_idx += 1

        # ---------------------------------------------------- 
        # Create Pump-Probe sequences for each pump pulse
        # -----------------------------------------------------
        for j in xrange(num_pump_loops):

            for i in xrange(0,4):
                # create 0, 90, 180, and 270 degree pulse with delay
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay = num_samples_delay[i])

                stabi_idx += 1

                # pump - segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=0, 
                                                  segment_id = pump_segments[j])
         
                stabi_idx += 1

                # check if the next entry is the last one. marker_end_bit has to
                # be set!
                if i == 3 and j == num_pump_loops -1 and num_delay_loops == 0:
                    control_param = 1090519040
                else:
                    control_param = 16777216

                # qpsk - segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=control_param, 
                                                  segment_id = qpsk_segments[i])
         

                stabi_idx += 1
        # ------------------------------------------------------ 
        # Create Pump-Probe sequences for each pump pulse delay
        # -------------------------------------------------------
        for j in xrange(num_delay_loops):

            for i in xrange(0,4):
                # create initial delay
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay = num_samples_delay[i])
                stabi_idx += 1

                # repeat last pump - segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=0, 
                                                  segment_id = pump_segments[-1])
                stabi_idx += 1

                # Create delay segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay = pump_probe_delay_samples[j])

                stabi_idx += 1

                # check if the next entry is the last one. marker_end_bit has to
                # be set!
                if i == 3 and j == num_delay_loops -1:
                    control_param = 1090519040
                else:
                    control_param = 16777216

                # create qpsk - probe segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=control_param, 
                                                  segment_id = qpsk_segments[i])
         

                stabi_idx += 1

        # Check if an error occured
        self.awg.check_for_error()

        # -------------------------------------------------------------
        # Calculate and print some sequence parameters for information
        # -------------------------------------------------------------

        # calculate length of sequence in ms
        seg_dict = self.awg.get_defined_segments()
        # calculate length of qpsk sequence
        len_qpsk = 0
        len_delay = 0
        len_seq = 0
        for seg in qpsk_segments:
            len_qpsk += int(seg_dict[seg])
                
        for i in xrange(4):
            len_delay += num_samples_delay[i]
            
        for seg in pump_segments:
            len_seq += 4 * int(seg_dict[seg]) + len_qpsk + len_delay

        seq_time = len_seq / self.awg.settings.samplerate

        print(seq_time, len_seq, len_delay, len_qpsk)
        print("Length sequence: %lf ms" % (float(seq_time) * 1000.0))
        print("Max trigger rate: %lf Hz" % (1.0 / seq_time))

        return stabi_idx, seq_time
         
    def set_multipump_qpsk_sequence(self, first_segment, qpsk_segments,
                                    pump_segments, delays = None):
        """
        Generates a sequence of pulses with delay times in the STABI - Table of the
        AWG (delay1, seg1, delay2, seg2, ...).

        :param first_segment: Id of the first segment (This segment has to
        contain the sync-marker
        :type first_segment: int
        :param qpsk_segments: list of four segment-ids that contain the qpsk - pulses
        :type qpsk_segments: list of int
        :param pump_segments: list of segment-ids that contain the pump pulses
        :type pump_segments: list of int
        :param delays: Delay before the next pulse [s]
        :type delays: float
        """
        num_samples_delay = [] 
        stabi_idx = 0

        if type(qpsk_segments) != list:
            print("segments is not a list!")
            return

        if len(qpsk_segments) != 4:
            print("Four segments are needed for QPSK (0,90,180,270) deg!")
            return
        
        if type(pump_segments) != list:
            print("Pump segments have to be defined as list!")
            return

        if delays is None:
            delays = []
            # create standard delay set before each segment.
            for i in xrange(4):
                delays.append(self.chirped_pulse_delay)

        # Calculate delays in units of samples
        srate = self.awg.get_samplerate()
        for delay in delays:
            num_samples_delay.append(srate * delay)

        # CREATE REFERENCE SEQUENCE NO PUMP


        # create delay1 - row
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.IDLE_DELAY,
                                          control_parameter=2415919104, 
                                          idle_delay = num_samples_delay[0])
        stabi_idx += 1
        # create first pulse - row (first probe pulse contains sync-marker!!!)
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.DATA,
                                          control_parameter=16777216, 
                                          segment_id = first_segment)
        
        stabi_idx += 1

        for i in xrange(1,4):
            # create 90, 180, and 270 degree pulse with delay
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.IDLE_DELAY,
                                              control_parameter=2147483648, 
                                              idle_delay = num_samples_delay[i])

            stabi_idx += 1
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.DATA,
                                              control_parameter=16777216, 
                                              segment_id = qpsk_segments[i])
     
            stabi_idx += 1

        # loop over pump pulses
        num_pump_loops = len(pump_segments)

        for j in xrange(num_pump_loops):

            for i in xrange(0,4):
                # create 0, 90, 180, and 270 degree pulse with delay
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay = num_samples_delay[i])

                stabi_idx += 1

                # pump - segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=0, 
                                                  segment_id = pump_segments[j])
         
                stabi_idx += 1

                # check if the next entry is the last one. marker_end_bit has to
                # be set!
                if i == 3 and j == num_pump_loops -1:
                    control_param = 1090519040
                else:
                    control_param = 16777216

                # qpsk - segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=control_param, 
                                                  segment_id = qpsk_segments[i])
         

                stabi_idx += 1

        self.awg.check_for_error()

        # calculate length of sequence in ms
        seg_dict = self.awg.get_defined_segments()
        # calculate length of qpsk sequence
        len_qpsk = 0
        len_delay = 0
        len_seq = 0
        for seg in qpsk_segments:
            len_qpsk += int(seg_dict[seg])
                
        for i in xrange(4):
            len_delay += num_samples_delay[i]
            
        for seg in pump_segments:
            len_seq += 4 * int(seg_dict[seg]) + len_qpsk + len_delay

        seq_time = len_seq / self.awg.settings.samplerate

        print(seq_time, len_seq, len_delay, len_qpsk)

        print("Length sequence: %lf ms" % (float(seq_time) * 1000.0))
        print("Max trigger rate: %lf Hz" % (1.0 / seq_time))

        return stabi_idx, seq_time
         
    def set_multiamp_qpsk_sequence(self, qpsk_segments,
                                   delays = None):
        """
        Generates a sequence of qpsk pulses separated by delays in the 
        STABI - Table of the AWG (delay1, seg1, delay2, seg2, ...).

        :param qpsk_segments: list of four segment-ids that contain the qpsk - pulses
        :type qpsk_segments: list of int
        :param delays: Delay before the next pulse [s]
        :type delays: float
        """
        num_samples_delay = [] 
        stabi_idx = 0

        if type(qpsk_segments) != list:
            print("segments is not a list!")
            return

        if np.mod(len(qpsk_segments),4) != 0:
            print("Four segments are needed for QPSK (0,90,180,270) deg!")
            return
        
        if delays is None:
            delays = []
            # create standard delay set before each segment.
            for i in xrange(len(qpsk_segments)):
                delays.append(self.chirped_pulse_delay)

        # Calculate delays in units of samples
        srate = self.awg.get_samplerate()
        for delay in delays:
            num_samples_delay.append(srate * delay)

        # create delay1 - row
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.IDLE_DELAY,
                                          control_parameter=2415919104, 
                                          idle_delay = num_samples_delay[0])
        stabi_idx += 1
        # create first pulse - row (first probe pulse contains sync-marker!!!)
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.DATA,
                                          control_parameter=16777216, 
                                          segment_id = qpsk_segments[0])
        
        stabi_idx += 1

        for i in xrange(1, len(qpsk_segments)):
            # create 0, 90, 180, and 270 degree pulse with delay
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.IDLE_DELAY,
                                              control_parameter=2147483648, 
                                              idle_delay = num_samples_delay[i])

            stabi_idx += 1


            # check if the next entry is the last one. marker_end_bit has to
            # be set!
            if i ==  len(qpsk_segments) -1:
                control_param = 1090519040
            else:
                control_param = 16777216

            # qpsk - segment
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.DATA,
                                              control_parameter=control_param, 
                                              segment_id = qpsk_segments[i])
     

            stabi_idx += 1

        self.awg.check_for_error()

        # calculate length of sequence in ms
        seg_dict = self.awg.get_defined_segments()
        # calculate length of qpsk sequence
        len_qpsk = 0
        len_delay = 0
        for seg in qpsk_segments:
            len_qpsk += int(seg_dict[seg])
                
        for i in xrange(4):
            len_delay += num_samples_delay[i]
        
        len_delay = (len(qpsk_segments) / 4.0) * len_delay
        len_seq = (len_qpsk + len_delay)

        seq_time = len_seq / self.awg.settings.samplerate

        print(seq_time, len_seq, len_delay, len_qpsk)

        print("Length sequence: %lf ms" % (float(seq_time) * 1000.0))
        print("Max trigger rate: %lf Hz" % (1.0 / seq_time))

        return stabi_idx, seq_time
 

    def set_delay_dep_qpsk_sequence(self, 
                                    first_segment,
                                    pump_segment,
                                    qpsk_segments, 
                                    delays):
        """
        Generates a sequence of pump probe qpsk pulses separated by delays of
        differenet length in the STABI - Table of the AWG (delay1, seg1, delay2, seg2, ...).

        :param first_segment: id of the first qpsk-segment including sync-marker
        :type first_segment: int
        :param pump_segment: segment - id of the pump pulse
        :type pump_segment: int
        :param qpsk_segments: list of four segment-ids that contain the qpsk - pulses
        :type qpsk_segments: list of int
        :param delays: List of delay between pump and probe pulses [s]
        :type delays: float
        """
        num_samples_delay = [] 
        stabi_idx = 0

        seg_dict = {}
        for i in self.awg.get_defined_segments():
            seg_dict[int(i)] = int(self.awg.get_defined_segments()[i])
        len_seq = 0

        if type(qpsk_segments) != list:
            print("segments is not a list!")
            return

        if np.mod(len(qpsk_segments),4) != 0:
            print("Four segments are needed for QPSK (0,90,180,270) deg!")
            return
        
        num_delays = len(delays)

        # Calculate delays in units of samples
        srate = self.awg.get_samplerate()
        delay_probe_pump = self.chirped_pulse_delay * srate

        for delay in delays:
            if int(round(srate * delay)) < 640 and delay > 0.0:
                print("Delay has to be larger than 640 samples")
                print("Delay %d increased to %lf" % (delay, 640.0 / srate))
                delay = 640.0 / srate
            num_samples_delay.append(int(round(srate * delay)))
 

        # create delay1 - row
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.IDLE_DELAY,
                                          control_parameter=2415919104, 
                                          idle_delay = delay_probe_pump)
        stabi_idx += 1
        len_seq += delay_probe_pump
        
        # create first pulse - row (first probe pulse contains sync-marker!!!)
        self.awg.create_stabi_table_entry(stabi_idx, 
                                          entry_type=pyawg.DATA,
                                          control_parameter=16777216, 
                                          segment_id = first_segment)
        
        stabi_idx += 1
        len_seq += seg_dict[first_segment]
 
        for i in xrange(1, len(qpsk_segments)):
            # create 0, 90, 180, and 270 degree pulse with delay
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.IDLE_DELAY,
                                              control_parameter=2147483648, 
                                              idle_delay = delay_probe_pump)

            stabi_idx += 1
            len_seq += delay_probe_pump
  
            # qpsk - segment
            self.awg.create_stabi_table_entry(stabi_idx, 
                                              entry_type=pyawg.DATA,
                                              control_parameter=16777216, 
                                              segment_id = qpsk_segments[i])
     

            stabi_idx += 1
            len_seq += seg_dict[qpsk_segments[i]]
 
        counter = 0
        for delay in num_samples_delay:

            for i in qpsk_segments:

                # initial delay 
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.IDLE_DELAY,
                                                  control_parameter=2147483648, 
                                                  idle_delay = delay_probe_pump)

                stabi_idx += 1
                len_seq += delay_probe_pump
 
                # pump segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=0, 
                                                  segment_id = pump_segment)
         

                stabi_idx += 1
                len_seq += seg_dict[pump_segment]
 

                # variable delay between pump and probe
                if delay > 0.0:
                    self.awg.create_stabi_table_entry(stabi_idx, 
                                                      entry_type=pyawg.IDLE_DELAY,
                                                      control_parameter=2147483648, 
                                                      idle_delay = delay)

                    stabi_idx += 1
                    len_seq += delay
     
                # check if the next entry is the last one. marker_end_bit has to
                # be set!
                if (counter == num_delays -1 ) and ( i == qpsk_segments[-1]):
                    control_param = 1090519040
                else:
                    control_param = 16777216

                # qpsk probe segment
                self.awg.create_stabi_table_entry(stabi_idx, 
                                                  entry_type=pyawg.DATA,
                                                  control_parameter=control_param, 
                                                  segment_id = i)
         

                stabi_idx += 1
                len_seq += seg_dict[i]
 
                counter += 1


        self.awg.check_for_error()

        # calculate length of sequence in ms
        seq_time = len_seq / srate

        print("Number of samples per sequence: %d" % int(len_seq))
        print("Length sequence: %lf ms" % (float(seq_time) * 1000.0))
        print("Max trigger rate: %lf Hz" % (1.0 / seq_time))

        return stabi_idx, seq_time

    def get_num_segments(self):
        """
        Returns the number of segments used in the digitizer.
        """
        return self.scope.get_num_segments_requested()

    def set_recordlength(self, time = 10e-6):
        """
        Sets the recordlength in the timedomain

        :param time: Length of the recorded and displayed waveform [s]
        :type time: float
        """
        self.scope.set_timebase_range(time)

    def set_trigger_position(self, position, unit = 'div'):
        """
        Sets the trigger position in the display 

        :param position: position with respect to the first datapoint
        :type position: float
        :param unit: Unit in which the position is expressed ('div', 's')
        :type unit: string
        """
        trange = self.scope.get_timebase_range()
        if unit == 'div':
            div = trange / 8.0
            position = position * div

        self.scope.set_timebase_position(trange / 2.0 - position)

    def set_num_averages_per_scan(self, num_averages = 256):
        """
        Sets the number of averages in the average mode.
        """
        self.scope = ms.scope.set_num_averages(num_averages)

    def get_time_index(self, time):
        """
        Calculates the closest sample position for the given time.

        :param time: time in s for which the sample position is calculated
        :type time: float

        returns int
        """
        xorigin, xfac = self.scope.get_time_conversion_factors()
        idx = round( (time - xorigin)/xfac )
        return idx
    
    def acquire_data(self):
        """
        Start the data acquisition.
        """
        # Start and Stop AWG before acquisition in order to be sure that
        # segments can be assigned correctly
        self.awg.start_immediate()
        self.awg.query('*OPC?')

        # Start single acquisition 
        self.scope.write(':SINGLE')
        # wait until scope-trigger is armed
        if int(self.scope.query(':AER?')) == 0:
            time.sleep(0.1)
        # fire awg trigger
        #self.awg.write(':TRIG:BEG')
        self.awg.write(':TRIG:ENAB')

        # wait until acquisition is done
        while int(self.scope.query(':ADER?')) == 0:
            time.sleep(0.1)
        # switch of awg
        self.awg.stop_immediate()

    def acquire_spectrum(self, source = CHANNELS):
        self.scope.acquire_data()
        self.scope.query(':STOP;*OPC?')
        fids = {}
        for s in source:
            self.scope.set_data_source(s)
            yorigin, yfac = self.scope.get_voltage_conversion_factors()
            xorigin, xfac = self.scope.get_time_conversion_factors()
            data = yorigin + yfac * np.array(self.scope.get_curve())
            x = [xorigin + i * xfac for i in xrange(len(data))]
            fids[s] = spectrum.FID(x, data)

        return fids 

    def acquire_spectrum_loop(self, filename = None, num_acquisitions = 1,
                              source = CHANNELS):
        yorigin = {}
        yfac = {}
        xorigin = {}
        xfac = {}
        data = {}
        fid = {}
        single_data = {}

        # Get the conversion factors only once and initialize data
        for s in source:
            self.scope.set_data_source(s)
            yorigin[s], yfac[s] = self.scope.get_voltage_conversion_factors()
            xorigin[s], xfac[s] = self.scope.get_time_conversion_factors()
            recordlength = self.scope.get_recordlength()
            data[s] = np.zeros(recordlength)

        # Acquire the requested number of spectra
        for i in xrange(num_acquisitions):
            print("\r %d loop" % i)
            self.scope.acquire_data()
            self.scope.query(':STOP;*OPC?')
            for s in source:
                self.scope.set_data_source(s)
                single_data[s] = np.array(self.scope.get_curve())
                data[s] += single_data[s]
                # create list with x-values (time-axis)
                if i == 0:
                    x = [xorigin[s] + i * xfac[s] for i in xrange(len(data[s]))]
                # save every scan 
                if filename is not None:
                    fid_single = spectrum.FID(x, yorigin[s] + yfac[s] * single_data[s])
                    fid_single.save(data_dir + filename + s + '_single_%d' % i,
                                   ftype = 'npy')

        # Create a spectrum for these data curves
        for s in source:
            # x = [xorigin[s] + i * xfac[s] for i in xrange(len(data[s]))]
            fid[s] = spectrum.FID(x, yorigin[s] + yfac[s] * data[s] / 
                                              float(num_acquisitions))
            if filename is not None:
                fid[s].save(data_dir + filename + s, ftype = 'npy')
        return fid

    def acquire_segments_mode(self, num_segments, filename = None, start = None,
                              size = None, signal_channel = 1):
        """
        Transfers all the segments from scope to computer

        :param filename: Save data to file (if specified)
        :type filename: string
        :param num_segments: Number of segements to transfer
        :type num_segments: int
        :param start: First datapoint transfered from scope in [s]
        :type start: float
        :param size: Length of the spectrum to be transfered from scope in [s]
        :type size: float
        """
        self.scope.set_num_segments(num_segments)
        self.scope.acquire_data()
        # Make sure all segments will be transfered
        self.scope.write('WAV:SEGM:ALL 1')

        # Transfer all segments for signal-channel
        self.scope.set_data_source('CHAN%d' % signal_channel)

        xorigin, xfac = self.scope.get_time_conversion_factors()
        yorigin, yfac = self.scope.get_voltage_conversion_factors()

        record_length = self.scope.get_recordlength()

        if start is None:
            start = 0
        if size is None:
            size = record_length

        start_idx = int((start - xorigin) / xfac )
        size_idx = int(size / xfac)

        if size:
          if not start:
            start = 0
          data = self.scope.get_curve(start = start_idx, size = size_idx)
        elif start:
          data = self.scope.get_curve(start = start_idx)
        else:
          data = self.scope.get_curve()

        data = np.split(np.array(data), num_segments)

        record_length = len(data[0])
        x = [xorigin + (start + i) * xfac for i in xrange(record_length)]
        
        signal = np.zeros(record_length)
       
        for i in xrange(num_segments):
            signal += data[i]

        spec = spectrum.FID(x, yorigin + yfac * signal / float(num_segments))
        # save the spectra if a filename is given
        if filename is not None:
            spec.save('%s' % filename, ftype = 'npy')

        return spec


    def deep_integration(self, filename, num_seqments, num_averages, start = None, size =
                         None, signal_channel = 1, probe_channel = None,
                         probe_point = 1500):
        """
        Acquires and averages spectra in segmented mode followed after two
        iterating pulses.
        """
        # set segmented mode
        # set number of segments

        # initiate dictionaries, which will contain the spectra for each channel
        p1_fid = {}
        p2_fid = {}
        diff_fid = {}
        a_fid = {}

        if type(signal_channel) is int:
            signal_channel = [signal_channel]
        for i in xrange(num_averages):
            print("#%d / %d\r" % (i, num_averages))

            # Acquire Data
            time.sleep(0.2)
            self.scope.acquire_data()
            dummy = self.scope.query('*OPC?')

            # Read data from the scope for all signal channels
            for channel in signal_channel:
                # Read data
                a, diff, p1, p2 = self.acquire_segments_2pulses( 
                    filename + '_ch%d_%d' % (channel, i), 
                    4096, start = start, size = size,
                    signal_channel = channel,
                    probe_channel = probe_channel, probe_point = probe_point)
                # Add data
                if i == 0:
                    p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                    p2_fid[channel] = spectrum.FID(p2.x, p2.y)
                else:
                    p1_fid[channel].y += p1.y
                    p2_fid[channel].y += p2.y

        # Obtain average from sum and generate Average and Difference
        for i in signal_channel:
            p1_fid[i].y = p1_fid[i].y / num_averages
            p2_fid[i].y = p2_fid[i].y / num_averages
            diff_fid[i] = spectrum.FID(p2_fid[i].x, 
                                       p2_fid[i].y - p1_fid[i].y)
            a_fid[i] = spectrum.FID(p2_fid[i].x, 
                                    (p1_fid[i].y + p2_fid[i].y) / 2.0)
        return a_fid, diff_fid, p1_fid, p2_fid


    def deep_integration_multipulse(self, 
                                    filename, 
                                    num_segments, 
                                    num_pulses,
                                    num_averages, 
                                    start = None, 
                                    size =  None, 
                                    signal_channel = 1, 
                                    probe_channel = None,
                                    probe_point = 1500,
                                    wdir = None,
                                    comment = None,
                                    delete_tmp_files = True
                                   ):
        """
        Acquires and averages spectra in from a sequence of multiple pulses in
        segmented mode.

        :param filename: Base-Filename to which the spectra are stored
        :type filename: string
        :param num_segments: Number of segments per acquisition
        :type num_segments: int
        :param num_pulses: Number of pulses in the sequence
        :type num_pulses: int
        :param num_averages: Number of averages (acquisitions)
        :type num_averages: int
        :param start: First point to download from acquired acquisitions
        :type start: int
        :param size: Number of points acquired from the acquired acquisitions.
        :type size: int
        :param signal_channel: signal channels to acquire.
        :type signal_channel: list of integers
        :param probe_channel: Channel where the sync-marker is recorded marking
        the first pulse from the sequence.
        :type probe_channel: int
        :param probe_point: Sample - point that contains the marker point.
        :type probe_point: int
        :param comment: Comment to save to settings - file
        :type comment: string
        """
        # Check if working directory exists and create it if necessary
        if wdir is not None:
            if not os.path.exists(wdir):
                os.makedirs(wdir)
            if wdir[-1] != '/':
                wdir += '/'

            fname_settings = filename + '.set'
            filename = wdir + filename 

        # open file for pressure-log
        pressure_file = filename + '_pressure.dat'
        fp = open(pressure_file, 'w')

        # save settings
        self.save_settings(fname_settings, wdir = wdir, comment =
                           'Pump-Probe-experiment: \n' + comment )
            #and os.path.isdir(wdir):

        # set segmented mode
        # set number of segments

        # initiate dictionaries, which will contain the spectra for each channel
        probes = {}

        if type(signal_channel) is int:
            signal_channel = [signal_channel]
        for i in xrange(num_averages):
            print("#%d / %d\r" % (i, num_averages))

            # Acquire Data
            self.acquire_data()
            # Read Pressure
            try:
                time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                pressure = self.gauges.get_pressure()
                fp.write('%d   %s  %g  %g  %s  %s\n' % (i,
                                                        time_str,
                                                        pressure[1],
                                                        pressure[3],
                                                        pressure[0],
                                                        pressure[2]) )

            except:
                print("Error writing pressure")


            # Read data from the scope for all signal channels
            for channel in signal_channel:
                # Read data
                p = self.acquire_segments_multipulse( 
                    None, #           filename + '_ch%d_%d' % (channel, i),
                    num_segments,
                    num_pulses,
                    start = start, 
                    size = size,
                    signal_channel = channel,
                    probe_channel = probe_channel, 
                    probe_point = probe_point)
                # Add data
                if i == 0:
                    probes[channel] = {}
                    for j in xrange(num_pulses):
                        probes[channel][j] = spectrum.FID(p[j].x, p[j].y)
                else:
                    for j in xrange(num_pulses):
                        probes[channel][j].y += p[j].y

        fp.close()

        # Obtain average from sum and generate Average and Difference
        for channel in signal_channel:
            for j in xrange(num_pulses):
                probes[channel][j].y = probes[channel][j].y / num_averages
                # save averaged spectrum
                probes[channel][j].save('%s_ch%d_probe%d_avg%d' % \
                                        (filename, channel, j, num_averages), 
                                        ftype = 'npy')

        if delete_tmp_files:
            try:
                for channel in signal_channel:
                    for i in xrange(num_averages):
                        for j in xrange(num_pulses):
                            fname = '%s_ch%d_%d_probe%d.npy' %\
                                    (filename, channel, i, j)
                            try:
                                os.remove(fname)
                            except OSError:
                                pass
            except:
                # Print warning, but do not abort measurement 
                print("Could not remove tmp-files")

        return probes

    def acquire_segments_2pulses(self, filename, num_segments, start = None,
                                    size = None, signal_channel = 1,
                                    probe_channel = None, probe_point = 1500):
        """
        Transfers all the segments from scope to computer
        """
        # Make sure all segments will be transfered
        self.scope.write('WAV:SEGM:ALL 1')

        # Transfer all segments for signal-channel
        self.scope.set_data_source('CHAN%d' % signal_channel)

        xorigin, xfac = self.scope.get_time_conversion_factors()
        yorigin, yfac = self.scope.get_voltage_conversion_factors()

        if start is None:
            start = 0

        if size:
          if not start:
            start = 0
          data = self.scope.get_curve(start = start, size = size)
        elif start:
          data = self.scope.get_curve(start = start)
        else:
          data = self.scope.get_curve()

        data = np.split(np.array(data), num_segments)

        # Get marker point from probe channel  
        self.scope.set_data_source('CHAN%d' % probe_channel)
        data_probe = self.scope.get_curve(start = probe_point, size = 1)

        record_length = len(data[0])
        x = [xorigin + (start + i) * xfac for i in xrange(record_length)]
        
        # Create separate spectra for iterating pulses
        probe1 = np.zeros(record_length)
        probe2 = np.zeros(record_length)
       
        for i in xrange(num_segments / 2):
            probe1 += data[2*i]
        for i in xrange(num_segments / 2):
            probe2 += data[2*i+1]

        if data_probe[0] > data_probe[1]:
            probe1_spec = spectrum.FID(x, probe1)
            probe2_spec = spectrum.FID(x, probe2)
        else:
            probe1_spec = spectrum.FID(x, probe2)
            probe2_spec = spectrum.FID(x, probe1)
     
        diff_spec = spectrum.TimeDomainSpectrum(probe2_spec.x, probe2_spec.y -
                                                probe1_spec.y)
        avg_spec = spectrum.TimeDomainSpectrum(probe1_spec.x, probe1_spec.y +
                                               probe2_spec.y)
        # save the spectra if a filename is given
        if filename is not None:
            diff_spec.save('%s_diff' % filename, ftype = 'npy')
            avg_spec.save('%s_avg' % filename, ftype = 'npy')
            probe2_spec.save('%s_probe2' % filename, ftype = 'npy')
            probe1_spec.save('%s_probe1' % filename, ftype = 'npy')

        return avg_spec, diff_spec, probe1_spec, probe2_spec

    def acquire_segments_multipulse(self, 
                                    filename, 
                                    num_segments,
                                    num_pulses,
                                    start = None, 
                                    size = None, 
                                    signal_channel = 1,
                                    probe_channel = None, 
                                    probe_point = 1500):
        """
        Transfers all the segments from scope to computer
        """
        try:
            return self.scope.acquire_segments_multipulse(
                filename,
                num_segments,
                num_pulses,
                start = start, 
                size = size,
                signal_channel = signal_channel,
                probe_channel = probe_channel, 
                probe_point = probe_point)
        except Exception as e:
            print("(Acquire Segments Multipulse) Exception occured: %s" % e)
            # read out scopes buffer until exception occurs.
            # Should be replaced by some cls method !?
            time.sleep(100)
            print("Empty Buffer")
            self.scope.empty_buffer()
            print("Try again ...")
            # try again
            return self.scope.acquire_segments_multipulse(
                filename,
                num_segments,
                num_pulses,
                start = start, 
                size = size,
                signal_channel = signal_channel,
                probe_channel = probe_channel, 
                probe_point = probe_point)

    def measure_delay_dependence(self, filename, num_seqments, delays, probe_frequency, 
                                 num_averages = 1,
                                 start = None, size = None, 
                                 signal_channel = 1,
                                 probe_channel = None, 
                                 pump_pulse_width = 100.0e-6, 
                                 pump_trigger_rate = 1000.0):
        """
        Starts acqusition of Spectra in dependence of the delay of a pump pulse.

        :param filename: name of the output files
        :type filename: string
        :param num_segments: number of segments that will be read
        :type num_segments: int
        :param delays: list of delays [s] that will be probed
        :type delays: list(float)
        :param probe_frequency: Frequency of the probe point
        :type probe_frequency: float
        :param num_averages: number of averages (has to be multiplied by
        num_segments to obtain total number of averages)
        :type num_averages: int
        :param start: first point of the list of datapoints that is read from
        the scope.
        :type start: int
        :param size: number of datapoints read from scope (per segment)
        :type size: int
        :param signal_channel: scope's channel(s) that contain the signal
        :type signal_channel: list(int) or int
        :param probe_channel: scope's channel that contains the marker of the
        first pulse 
        :type probe_channel: int
        """

        # Verify that delays are within secure limits

        # Initialize peak probe intensity lists
        sig_a = []
        sig_diff = []
        sig_p1 = []
        sig_p2 = []

        if type(signal_channel) is int:
            signal_channel = [signal_channel]

        for d in delays:
            dd = 1.0e6 * d
            print("Measure delay %lf" % dd)
            # set synthesizer
            self.set_pump_pulse(width = pump_pulse_width, delay = d, rate =
                                pump_trigger_rate)
            if num_averages > 1:
                a_fid, diff_fid, p1_fid, p2_fid = self.deep_integration(filename + '_%lf' % dd, 4096,
                                                                        num_averages, 
                                                                        start = start, 
                                                                        size = size, 
                                                                        signal_channel = signal_channel,
                                                                        probe_channel = probe_channel)
            else:
                time.sleep(0.2)
                self.scope.acquire_data()
                dummy = self.scope.query('*OPC?')
                a_fid = {}
                diff_fid = {}
                p1_fid = {}
                p2_fid = {}
                for channel in signal_channel:
                    a,diff,p1,p2 = self.acquire_segments_2pulses(filename +
                                                                 '_%lf_ch%d' % (dd, channel), 
                                                                 4096,
                                                                 signal_channel = channel, 
                                                                 probe_channel  = probe_channel)
                    a_fid[channel] = spectrum.FID(a.x, a.y)
                    diff_fid[channel] = spectrum.FID(diff.x, diff.y)
                    p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                    p2_fid[channel] = spectrum.FID(p2.x, p2.y)

            channel = signal_channel[0]

            sig_a.append(a_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                      probe_frequency + 10.0e6))
            sig_diff.append(diff_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                            probe_frequency + 10.0e6))
            sig_p1.append(p1_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                        probe_frequency + 10.0e6))
            sig_p2.append(p2_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                        probe_frequency + 10.0e6))

            print("Signals a = %lf, diff = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1],
                                                                       sig_diff[-1],
                                                                       sig_p1[-1],
                                                                       sig_p2[-1]))
        return sig_a, sig_diff, sig_p1, sig_p2

    def measure_width_dependence(self, filename, num_seqments, widths, probe_frequency, 
                                 num_averages = 1,
                                 start = None, size = None, 
                                 signal_channel = 1,
                                 probe_channel = None, 
                                 pump_trigger_rate = 1000.0,
                                 probe_delay = 0.0):
        """
        performs measurements for different delays.
        """
        sig_a = []
        sig_p1 = []
        sig_p2 = []

        if type(signal_channel) is int:
            signal_channel = [signal_channel]

        for d in widths:
            dd = 1.0e6 * d 
            print("Measure width %lf microsec." % dd)
            self.set_pump_pulse(width = d, delay = probe_delay, rate = pump_trigger_rate)
            if num_averages > 1:
                a_fid, diff, p1_fid, p2_fid = self.deep_integration(filename + '_%lf' % dd, 4096,
                                                                    num_averages, start = start, 
                                                                    size = size, 
                                                                    signal_channel = signal_channel,
                                                                    probe_channel = probe_channel)
            else:
                time.sleep(0.2)
                self.scope.acquire_data()
                dummy = self.scope.query('*OPC?')
                a_fid = {}
                p1_fid = {}
                p2_fid = {}

                for channel in signal_channel:
                    a, diff, p1,p2 = self.acquire_segments_2pulses(filename +
                                                                   '_%lf_ch%d' % (dd, channel), 
                                                                   4096,
                                                                   signal_channel = channel, 
                                                                   probe_channel = probe_channel)
                    a_fid[channel] = spectrum.FID(a.x, a.y)
                    p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                    p2_fid[channel] = spectrum.FID(p2.x, p2.y)

            sig_a.append(a_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                             probe_frequency + 10.0e6))
            sig_p1.append(p1_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                               probe_frequency + 10.0e6))
            sig_p2.append(p2_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                               probe_frequency + 10.0e6))

            print("Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                           sig_p2[-1]))
        return sig_a, sig_p1, sig_p2


    def measure_power_dependence(self, filename, num_seqments, power_levels, probe_frequency, 
                                 num_averages = 1, 
                                 start = None, size = None,
                                 signal_channel = 1,
                                 probe_channel = None,
                                 pump_trigger_rate = 1000.0,
                                 probe_delay = 0.0,
                                 pump_pulse_width = 1.0e-6
                                ):
        """
        performs measurements for different synthesiser power levels.
        """
        sig_a = []
        sig_p1 = []
        sig_p2 = []
 
        if type(signal_channel) is int:
            signal_channel = [signal_channel]
       
        #set synthesiser 2 power level
        self.set_pump_power_level(power_levels[0])
        
        for power in power_levels:
            
            print("Measure pump-power-level %lf dBm" % power)
            self.set_pump_power_level(power)
            # set synthesizer
            self.set_pump_pulse(width = pump_pulse_width, 
                                delay = probe_delay,
                                rate = pump_trigger_rate)

            if num_averages > 1:
                a, diff, p1, p2 = self.deep_integration(filename + '_%lf' % power, 4096, 
                                                        num_averages, start = start, 
                                                        size = size,
                                                        signal_channel = signal_channel,
                                                        probe_channel = probe-channel
                                                       )
            else:
                time.sleep(0.2)
                self.scope.acquire_data()
                dummy = self.scope.query('*OPC?')
                a_fid = {}
                p1_fid = {}
                p2_fid = {}
                a, diff, p1,p2 = self.acquire_segments_2pulses(filename + '_%lf' % power, 4096,
                                                               signal_channel = signal_channel,
                                                               probe_channel = probe_channel
                                                              )

                a_fid[channel] = spectrum.FID(a.x, a.y)
                p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                p2_fid[channel] = spectrum.FID(p2.x, p2.y)

            channel = signal_channel[0]
            sig_a.append(a_fid[channel].get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
            sig_p1.append(p1_fid[channel].get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
            sig_p2.append(p2_fid[channel].get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))

            print("Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                           sig_p2[-1]))
        return sig_a, sig_p1, sig_p2

    def do_doublepump_measurement(self, wdir, fname, frequency, amplitude, keys, num_steps = 20, step_size =
                                  5.0, pulselength = 0.080, waveform_length = 2.0, comment = ''):
        """
        :param wdir: working dir
        :type wdir: str
        :param fname: Filename
        :type fname: str
        :param frequency: Frequency of the pump pulse in MHz
        :type frequency: float
        :param amplitude: Amplitude of the pump pulse
        :type amplitude: float
        :param num_steps: Number of delay times to measure
        :type num-steps: int
        :param step_size: Increment of the delay time in ns
        :type step_size: float
        :param pulselength: Length of a single pump pulse in microseconds
        """
        delay_data = np.zeros(0)
        syncmarker = False

        for i in range(num_steps):
            dtime = float(step_size*i)
            ws_dir = wdir + fname + '_%gns' % dtime
            self.set_working_dir(ws_dir)
            initial_delay = waveform_length - (dtime / 1000.0) \
                    - 2.0 * pulselength
            ps0 = wb.DoublePulse(frequency, 
                                 pulselength = pulselength,
                                 phase = 0,
                                 amplitude = amplitude,
                                 samplerate = self.awg.get_samplerate(),
                                 rise_time = 0.000,
                                 fall_time = 0.000,
                                 delay = dtime / 1000.0, 
                                 initial_delay = initial_delay, invert_second = False,
                                 make_granular = True)
            ps180 = wb.DoublePulse(frequency, 
                                   pulselength = pulselength,                                              
                                   phase = 0,
                                   amplitude = amplitude,
                                   samplerate = self.awg.get_samplerate(),
                                   rise_time = 0.000,
                                   fall_time = 0.000,
                                   delay = dtime / 1000.0,
                                   initial_delay = initial_delay,
                                   invert_second = True,
                                   make_granular = True)

            samplemarker = [len(ps0.i_signal.data)]
            self.awg.delete_segment(6, channel=1)
            self.awg.delete_segment(6, channel=2)
            self.awg.delete_segment(7, channel=1)
            self.awg.delete_segment(7, channel=2)
            self.awg.upload_waveform(1, 6, ps0.i_signal.data, delaydata = delay_data,
                                     offset = 0, samplemarker = samplemarker,
                                     syncmarker = syncmarker)
            self.awg.upload_waveform(2, 6, ps0.q_signal.data, delaydata = delay_data,
                                     offset = 0, samplemarker = samplemarker,
                                     syncmarker = syncmarker)                                            
            self.awg.upload_waveform(1, 7, ps180.i_signal.data, delaydata = delay_data,
                                     offset = 0, samplemarker = samplemarker,
                                     syncmarker = syncmarker)
            self.awg.upload_waveform(2, 7, ps180.q_signal.data, delaydata = delay_data,
                                     offset = 0, samplemarker = samplemarker,
                                     syncmarker = syncmarker)

            self.awg.check_for_error()
            self.save_measurement('List_Measurements')

            np.save(ws_dir + '/pulse_info.npy', (self.pump_pulses, self.probe_pulses))

            self.do_measurements(25, keys = keys, comment = comment, signal_channel=[1, 2])
            print("Time: %d" % dtime)


#---------------------------------------------------
# Digitizer - Version
#---------------------------------------------------

class MeasurementDigitizer(Measurement):

    DIGI_TIMEOUT = 100000 # 100s
    def __init__(self):
        # initialize instruments

        # trigger is only fired within the code
        awg_settings.sync1_amplitude = 0.8
        awg_settings.samp1_amplitude = 0.8
        awg_settings.sync1_offset = 0.4
        awg_settings.samp1_offset = 0.4
        awg_settings.trigger_source = 'EXT'

        try:
            print("Connect AWG")
            self.awg = init_awg(settings = awg_settings)
            print("Connected.")
        except Exception as e:
            print("Could not connect to AWG:")
            print(e)
        print("\n\n")
        try:
            print("Connect Scope")
            self.digi = init_digitizer()
            print("Connected.")
        except:
            print("Could not connect to Scope.")
        print("\n\n")
        try:
            print("Connect to LO-Synthesizer.")
            self.s1 = init_synthesizer(settings = synt_lo_settings)
            print("Connected")
        except:
            print("Could not connect to LO-Synthesizer.")
        print("\n\n")
        try:
            print("Connect to Pump-Synthesizer.")
            self.s2 = init_synthesizer(settings = synt_pump_settings)
            print("Connected")
        except:
            print("Could not connect to Pump-Synthesizer.")
        print("\n\n")
        try:
            print("Connect to Delay - Generator")
            self.dg = init_delay_generator(settings = dg_settings,
                                           apply_settings = True)
            self.dg.print_settings()
            print("Connected")
        except:
            print("Could not connect to Delay Generator.")
        print("\n\n")
        try:
            print("Connect to Gauge Controller")
            self.gauges = pressure_gauges.PfeifferDualGauge(host = pg_settings.host, 
                                               port = pg_settings.port,
                                               com = pg_settings.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")
        try:
            print("Connect to Valve Controller - In")
            self.valve_in = valves.RVC300(host = v_settings1.host, 
                                               port = v_settings1.port,
                                               com = v_settings1.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")

        try:
            print("Connect to Valve Controller - Out")
            self.valve_out = valves.RVC300(host = v_settings2.host, 
                                               port = v_settings2.port,
                                               com = v_settings2.com)
        except:
            print("Could not connect to Gauge Controller")
        print("\n\n")


    def __del__(self):
        try:
            self.gauges.close()
        except:
            pass
        try:
            self.digi.close()
        except:
            pass

    def save_settings(self, filename, wdir = data_dir, comment = None):
        """
        prints the settings of all instruments to file

        """
        f = open(wdir + filename, 'w')

        # print AWG settings
        f.write("# ------------------------------------- \n")
        f.write("# AWG \n")
        f.write("# ------------------------------------- \n")

        for ck in sorted(self.awg.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.awg.settings)[ck]))

        # print Digitizer settings
        f.write("# ------------------------------------- \n")
        f.write("# Digitizer \n")
        f.write("# ------------------------------------- \n")
        for ck in sorted(self.digi.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.digi.settings)[ck]))

        # print Synthesizer settings
        f.write("# ------------------------------------- \n")
        f.write("# Synthesizer \n")
        f.write("# ------------------------------------- \n")

        #for ck in sorted(self.s1.settings.__dict__.keys() ):
        #    f.write("%s: %s \n" % (ck, vars(self.s1.settings)[ck]))

        # print Delay Generator settings
        f.write("# ------------------------------------- \n")
        f.write("# Delay generator \n")
        f.write("# ------------------------------------- \n")

        for ck in sorted(self.dg.settings.__dict__.keys() ):
            f.write("%s: %s \n" % (ck, vars(self.dg.settings)[ck]))

        # print General settings
        f.write("# ------------------------------------- \n")
        f.write("# General \n")
        f.write("# ------------------------------------- \n")

        f.write(" Comment: \n")
        if comment is not None:
            f.write(comment)
        # for ck in sorted(self.settings.__dict__.keys() ):
        #    f.write("%s: %s \n" % (ck, vars(self.settings)[ck]))

        f.close()

    def get_num_segments(self):
        """
        Returns the number of segments used in the digitizer.
        """
        return self.digi.get_num_acquisitions()

    def acquire_data(self):
        """
        Start the data acquisition.
        """
        # Start and Stop AWG before acquisition in order to be sure that
        # segments can be assigned correctly
 #       dummy = self.awg.stop_immediate()
        dummy = self.awg.start_immediate()
        dummy = self.awg.query('*OPC?')

        status = self.digi.initiateAcquisition()
        #self.awg.start_immediate()
#        self.awg.write(':TRIG:BEG')
        time.sleep(1)
        self.awg.write(':TRIG:ENAB')
        self.digi.waitForAcquisitionComplete(timeout = self.DIGI_TIMEOUT)
        dummy = self.awg.stop_immediate()

    def acquire_segments_multipulse(self, 
                                    filename, 
                                    num_segments,
                                    num_pulses,
                                    start = None, 
                                    size = None, 
                                    signal_channel = 1,
                                    probe_channel = None, 
                                    probe_point = 1500):
        """
        Transfers all the segments from scope to computer
        """
        if np.mod(num_segments, num_pulses) != 0:
            print("Number of segments as to be multiple of num_pulses!")
            return

        probe_spec = {}
        # Make sure all segments will be transfered
#        self.scope.write('WAV:SEGM:ALL 1')

        # Transfer all segments for signal-channel
#        self.scope.set_data_source('CHAN%d' % signal_channel)

#        xorigin, xfac = self.scope.get_time_conversion_factors()
#        yorigin, yfac = self.scope.get_voltage_conversion_factors()

        xorigin = 0
        xfac = 1.0 / self.digi.settings.get('samplerate')

        if start is None:
            start = 0

        if size:
          if not start:
            start = 0
#          data = self.scope.get_curve(start = start, size = size)
          data = self.digi.get_curve(channel = 'Channel%d' % signal_channel)
        elif start:
#          data = self.scope.get_curve(start = start)
          data = self.digi.get_curve(channel = 'Channel%d' % signal_channel)
        else:
          # data = self.scope.get_curve()
          data = self.digi.get_curve(channel = 'Channel%d' % signal_channel)

        record_length = len(data[0])
        x = [xorigin + (start + i) * xfac for i in xrange(record_length)]
        
        # Create separate spectra for iterating pulses
        for i in xrange(num_pulses):
            probe_spec[i] = spectrum.FID(x, np.zeros(record_length))
            for j in xrange(num_segments / num_pulses):
                probe_spec[i].y += data[num_pulses * j + i]

        # save the spectra if a filename is given
        if filename is not None:
            for i in probe_spec.keys():
                probe_spec[i].save('%s_probe%d' % (filename, i), ftype =
                                   'npy')
        return probe_spec

    def acquire_avg(self, filename, signal_channel = 1):

        xorigin = 0
        xfac = 1.0 / self.digi.settings.get('samplerate')

        data = self.digi.get_curve(channel = 'Channel%d' % signal_channel)

        record_length = len(data)
        x = [xorigin + (i) * xfac for i in xrange(record_length)]

        spec = spectrum.FID(x, data)

        if filename is not None:
            spec.save('%s.npy' % filename, ftype = 'npy')

        return spec





