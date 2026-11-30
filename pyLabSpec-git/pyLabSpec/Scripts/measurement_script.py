#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys, os
if not os.path.dirname(os.path.dirname(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from Instruments.instrument import Settings 
from Instruments import awg as pyawg
from Instruments import scope as pyscope
from Instruments import synthesizer, delay_generator

import numpy as np

from Spectrum import spectrum

from settings import *

import time

if sys.version_info[0] == 3:
    xrange = range

s1 = synthesizer.PSG_signal_generator('172.16.28.30', port = 5025, com = 'TCPIP')

s2 = synthesizer.PSG_signal_generator('172.16.28.31', port = 5025, com = 'TCPIP')

awg_settings = { 'output': 'AC', 'voltage' : 0.2, 'mode' :
                'TRIGGERED', 'trigger_source': 'INT', 'arming_mode': 'self',
                'trigger_frequency' : 1000.0, 'samplerate' : 1.2e9}

data_dir = '/home/cendres/Measurements/Rabi/'

dg_settings = Settings()
awg_settings = Settings()
scope_settings = Settings()
synt_settings = Settings()

# Settings for delay generator
dg_settings.trigger_source = 1
dg_settings.trigger_level = 0.8
dg_settings.delay_C = ('T0', 0.0)
dg_settings.delay_D = ('C', 1.3e-6)
dg_settings.level_out_CD = 2.5
dg_settings.level_offset_CD = 0.0
dg_settings.level_polarity_CD = 'pos' 

# Settings for aribrary waveform generator
awg_settings.samplerate = 12.0e9
awg_settings.current_mode = 'ARB'
awg_settings.direct_mode = 'SPEED'
awg_settings.selected_out_ch1 = 'AC'
awg_settings.selected_out_ch2 = 'AC'
awg_settings.output_voltage_ch1 = 0.2
awg_settings.output_voltage_ch2 = 0.2
awg_settings.amp_output_ch1 = 1
awg_settings.amp_output_ch2 = 1
awg_settings.trigger_mode_ch1 = 'TRIGGERED'
awg_settings.trigger_mode_ch2 = 'TRIGGERED'
awg_settings.trigger_frequency = 1000.0
awg_settings.trigger_source = 'INT'
awg_settings.arming_mode_ch1 = 'self'
awg_settings.arming_mode_ch2 = 'self'

# Settings for scope
scope_settings.samplerate = 5.0e9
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

# Settings for synthesizer
synt_settings.frequency = 23000.0 # MHz
synt_settings.power = 0.0 # dBm

# Methods to initialize instruments
def init_awg(settings = awg_settings):
    """
    Sets initial parameters of the awg.
    """

    awg = pyawg.AWG() 
    awg.apply_settings(**settings.__dict__)
    return awg

def init_scope(settings = scope_settings):
    scope.set_byte_order('LSBF')
    scope.set_encoding('WORD')
    scope = pyscope.initScope()
    #scope.apply_settings(**settings.__dict__)
    return scope

def init_synthesizer(settings = synt_settings):
    synt = synthesizer.PSG_signal_generator(SYNTHESIZER_HOST, 
                                            port = SYNTHESIZER_PORT, 
                                            com = 'TCPIP')
    synt.set_frequency(settings.frequency)
    #synt.switch_rf_power('On')
    synt.set_power_level(settings.power)
    return synt

def init_delay_generator(settings = dg_settings):
    dgen = delay_generator.SRS_Delay_Generator(DG_HOST, port = 5024, com = 'TCPIP')
    dgen.apply_settings(**settings.__dict__)
    return dgen


def set_frequency(frequency, pulselength, delaylength, phase, segment = 1):
    awg.stop_immediate()
    dgen.apply_settings(delay_D = ('C', (pulselength + delaylength) * 1.0e-6 +
                                   0.2e-6))
    awg.upload_singletone(segment, freq = frequency, pulselength = pulselength,
                        delaylength = delaylength , phase = phase)
    time.sleep(1.0)
    awg.start_immediate()


def acquire_spectrum():
    scope.acquire_data()
    scope.set_data_source('CHANNEL1')
    data_ch1 = scope.get_curve()
    scope.set_data_source('CHANNEL3')
    data_ch3 = scope.get_curve()
    return data_ch1, data_ch3

def acquire_spectrum_loop(filename = None, num_acquisitions = 1):
    data_ch1, data_ch3 = acquire_spectrum()
    for i in xrange(num_acquisitions - 1):
        d1, d3 = acquire_spectrum()
        data_ch1 += d1
        data_ch3 += d3

    fid_i = spectrum.create_spectrum(data_ch1, samplerate =
                                     scope.settings.samplerate)
    fid_q = spectrum.create_spectrum(data_ch3, samplerate =
                                     scope.settings.samplerate)

    fid_i.save(data_dir + filename + "_i.dat")
    fid_q.save(data_dir + filename + "_q.dat")

def record_sig_versus_pulselength(filename, frequency, pulselength_arr, delaylength, phase):
    for pl in pulselength_arr:
        set_frequency(frequency, pl, delaylength, phase)
        acquire_spectrum_loop(filename = filename + "_%lf" % pl,
                              num_acquisitions = 10)

def acquire_segments_pump_probe(filename, num_segments, start = None, size =
                                None, signal_channel = 3, probe_channel = 4,
                                probe_point = 27000):
    """
    Transfers all the segments from scope to computer
    """
    scope.write('WAV:SEGM:ALL 1')
    scope.set_data_source('CHAN%d' % signal_channel)
    if size:
      if not start:
	start = 0
      data = scope.get_curve(start = start, size = size)
    elif start:
      data = scope.get_curve(start = start)
    else:
      data = scope.get_curve()
    data = np.split(np.array(data), num_segments)
    scope.set_data_source('CHAN%d' % probe_channel)
    data_probe = scope.get_curve(start = probe_point, size = 1)
    # probes = np.split(np.array(data_probe), num_segments)

    record_length = len(data[0])

    avg = np.zeros(record_length)
    probe1 = np.zeros(record_length)
    probe2 = np.zeros(record_length)

    
    for i in xrange(num_segments / 2):
        probe1 += data[2*i]
    for i in xrange(num_segments / 2):
        probe2 += data[2*i+1]
    for i in xrange(num_segments):
        avg += data[i]

    avg_spec = spectrum.create_spectrum(avg, samplerate = scope.samplerate)
    if data_probe[0] > data_probe[1]:
        # print data_probe[0], data_probe[1]
        probe1_spec = spectrum.create_spectrum(probe1, samplerate = scope.samplerate)
        probe2_spec = spectrum.create_spectrum(probe2, samplerate = scope.samplerate)
    else:
        # print data_probe[1], data_probe[0]
        probe1_spec = spectrum.create_spectrum(probe2, samplerate = scope.samplerate)
        probe2_spec = spectrum.create_spectrum(probe1, samplerate = scope.samplerate)
 
    diff_spec = spectrum.TimeDomainSpectrum(probe2_spec.x, probe2_spec.y - probe1_spec.y)
    # avg_spec.samplerate = scope.samplerate
    diff_spec.save('%s_diff.dat' % filename)
    avg_spec.save('%s_avg.dat' % filename)
    probe2_spec.save('%s_probe2.dat' % filename)
    probe1_spec.save('%s_probe1.dat' % filename)

    return avg_spec, diff_spec, probe1_spec, probe2_spec


def init_pump_probe():
    """
    """
    scope.set_byte_order('LSBF')
    scope.set_encoding('WORD')
    scope.write('WAV:SEGM:ALL 1')

def init_pump_probe_stabi(delay1, delay2, seg1, seg2):
    """
    """
    srate = a.get_samplerate()
    num_samples_delay1 = srate * delay1
    num_samples_delay2 = srate * delay2
    a.create_stabi_table_entry(0, entry_type=pyawg.IDLE_DELAY,
                           control_parameter=2415919104, idle_delay =
                               num_samples_delay1)
    a.create_stabi_table_entry(1, entry_type=pyawg.DATA,
                               control_parameter=16777216, segment_id = seg1)
    a.create_stabi_table_entry(2, entry_type=pyawg.IDLE_DELAY,
                           control_parameter=2147483648, idle_delay =
                               num_samples_delay2)
    a.create_stabi_table_entry(3, entry_type=pyawg.DATA,
                               control_parameter=1090519040, segment_id = seg2)



def measure_delay_dependence(filename, num_seqments, delays, probe_frequency, num_averages = 1,
                             start = None, size = None, signal_channel = 1,
                             probe_channel = 4):
    """
    performs measurements for different delays.
    """
    sig_a = []
    sig_diff = []
    sig_p1 = []
    sig_p2 = []

    if type(signal_channel) is list:
        channel = signal_channel[0]
    else:
        channel = signal_channel

    s2.set_pulse_delay(1.3e-6)
    for d in delays:
        dd = 1.0e6 * d
        print "Measure delay %lf" % dd
        pulse_width = 200.0e-6 - d
        # set synthesizer
        s2.set_pulse_width(pulse_width)        
        time.sleep(0.2)
        scope.acquire_data()
        dummy = scope.query('*OPC?')
        if num_averages > 1:
            a_fid, diff_fid, p1_fid, p2_fid = deep_integration(filename + '_%lf' % dd, 4096,
                                         num_averages, start = start, size =
                                         size, signal_channel = signal_channel,
                                        probe_channel = probe_channel)
        else:
            a,diff,p1,p2 = acquire_segments_pump_probe(filename + '_%lf' % dd, 4096,
                                                 signal_channel =
                                                  signal_channel, probe_channel
                                                 = probe_channel)
            a_fid = spectrum.FID(a.x, a.y)
            diff_fid = spectrum.FID(diff.x, diff.y)
            p1_fid = spectrum.FID(p1.x, p1.y)
            p2_fid = spectrum.FID(p2.x, p2.y)

        sig_a.append(a_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                         probe_frequency + 10.0e6))
        sig_diff.append(diff_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                               probe_frequency + 10.0e6))
        sig_p1.append(p1_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                           probe_frequency + 10.0e6))
        sig_p2.append(p2_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                           probe_frequency + 10.0e6))

        print "Signals a = %lf, diff = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1],
                                                                   sig_diff[-1],
                                                                   sig_p1[-1],
                                                                   sig_p2[-1])
    return sig_a, sig_diff, sig_p1, sig_p2

def measure_width_dependence(filename, num_seqments, widths, probe_frequency, num_averages = 1,
                             start = None, size = None, signal_channel = 1, probe_channel = 4):
    """
    performs measurements for different delays.
    """
    sig_a = []
    sig_p1 = []
    sig_p2 = []

    for d in widths:
        dd = 1.0e6 * d 
        print "Measure width %lf" % dd
        pulse_delay = 201.3e-6 - d
        # set synthesizer
        s2.set_pulse_delay(pulse_delay)
        s2.set_pulse_width(d)        
        time.sleep(0.2)
        scope.acquire_data()
        dummy = scope.query('*OPC?')
        if num_averages > 1:
            a, diff, p1, p2 = deep_integration(filename + '_%lf' % dd, 4096,
                                         num_averages, start = start, size =
                                         size, signal_channel = signal_channel,
                                        probe_channel = probe_channel)
        else:
            a, diff, p1,p2 = acquire_segments_pump_probe(filename + '_%lf' % dd, 4096,
                                                 signal_channel =
                                                  signal_channel, probe_channel
                                                 = probe_channel)
        a_fid = spectrum.FID(a.x, a.y)
        p1_fid = spectrum.FID(p1.x, p1.y)
        p2_fid = spectrum.FID(p2.x, p2.y)

        sig_a.append(a_fid.get_max_power(probe_frequency - 10.0e6,
                                         probe_frequency + 10.0e6))
        sig_p1.append(p1_fid.get_max_power(probe_frequency - 10.0e6,
                                           probe_frequency + 10.0e6))
        sig_p2.append(p2_fid.get_max_power(probe_frequency - 10.0e6,
                                           probe_frequency + 10.0e6))

        print "Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                       sig_p2[-1])
    return sig_a, sig_p1, sig_p2


def measure_power_dependence(filename, num_seqments, power_level, probe_frequency, num_averages = 1, start = None, size = None):
    """
    performs measurements for different synthesiser power levels.
    """
    sig_a = []
    sig_p1 = []
    sig_p2 = []
    
    #set synthesiser 2 power level
    s2.set_power_level(power_level)
    
    for d in power_level:
        
        print "Measure power_level %lf" % d
        pulse_width = 200.8e-6
        # set synthesizer
        s2.set_pulse_width(pulse_width)        
        time.sleep(0.2)
        scope.acquire_data()
        dummy = scope.query('*OPC?')
        if num_averages > 1:
	   a, diff, p1, p2 = deep_integration(filename + '_%lf' % d, 4096, num_averages, start = start, size = size)
	else:
	   a, diff, p1,p2 = acquire_segments_pump_probe(filename + '_%lf' % d, 4096)
        a_fid = spectrum.FID(a.x, a.y)
        p1_fid = spectrum.FID(p1.x, p1.y)
        p2_fid = spectrum.FID(p2.x, p2.y)

        sig_a.append(a_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
        sig_p1.append(p1_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
        sig_p2.append(p2_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))

        print "Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                       sig_p2[-1])
    return sig_a, sig_p1, sig_p2


def measure_frequency_dependence(filename, num_seqments, pump_frequencies, probe_frequency, num_averages = 1, start = None, size = None):
    """
    performs measurements for different delays.
    """
    sig_a = []
    sig_p1 = []
    sig_p2 = []
    for f in pump_frequencies:
        
        print "Measure pump-frequency %lf" % f
        
        # set synthesizer
        s2.set_frequency(f)        
        time.sleep(0.2)
        scope.acquire_data()
        dummy = scope.query('*OPC?')
        if num_averages > 1:
	   a, diff, p1, p2 = deep_integration(filename + '_%lf' % f, 4096, num_averages, start = start, size = size)
	else:
	   a, diff, p1,p2 = acquire_segments_pump_probe(filename + '_%lf' % f, 4096, start = start, size = size)
        a_fid = spectrum.FID(a.x, a.y)
        p1_fid = spectrum.FID(p1.x, p1.y)
        p2_fid = spectrum.FID(p2.x, p2.y)

        sig_a.append(a_fid.get_max_power(probe_frequency-10.0e6, probe_frequency+10.0e6))
        sig_p1.append(p1_fid.get_max_power(probe_frequency-10.0e6, probe_frequency+10.0e6))
        sig_p2.append(p2_fid.get_max_power(probe_frequency-10.0e6, probe_frequency+10.0e6))

        print "Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                       sig_p2[-1])
    return sig_a, sig_p1, sig_p2

def deep_integration(filename, num_seqments, num_averages, start = None, size =
                     None, signal_channel = 1, probe_channel = 4):
    """
    performs measurements for different delays.
    """

    p1_fid = {}
    p2_fid = {}
    diff_fid = {}
    a_fid = {}

    if type(signal_channel) is int:
        signal_channel = [signal_channel]
    for i in xrange(num_averages):
        print "#%d / %d\r" % (i, num_averages)    
        time.sleep(0.2)
        scope.acquire_data()
        dummy = scope.query('*OPC?')
#        scope.set_data_source('CHAN%d' % signal_channel)

        for channel in signal_channel:
            a, diff, p1, p2 = acquire_segments_pump_probe( filename + '_ch%d_%d' % (channel, i), 4096, start
                                              = start, size = size,
                                              signal_channel = channel,
                                              probe_channel = probe_channel)
            #        scope.set_data_source('CHAN%d' % probe_channel)
            #        pa, pp1, pp2 = acquire_segments_pump_probe('tmp_probe', 4096, start =
            #                                                   17000, size = 1)

            #        check1 = pp1[0]
            #        check2 = pp2[0]

            if i == 0:
                #a_fid = spectrum.FID(a.x, a.y)
                p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                p2_fid[channel] = spectrum.FID(p2.x, p2.y)
#               if check1 > check2:
#                   p1_fid = spectrum.FID(p1.x, p1.y)
#                   p2_fid = spectrum.FID(p2.x, p2.y)
#               else:
#                   p1_fid = spectrum.FID(p2.x, p2.y)
#                   p2_fid = spectrum.FID(p1.x, p1.y)
            else:
                #a_fid.y += a.y
                p1_fid[channel].y += p1.y
                p2_fid[channel].y += p2.y
            # check if p1 (p2) has to be added to p1_fid or p2_fid (phase!)
            # The check might fail if signal is dominated by noise and only works
            # if p1 and p2 are shifted by 180 deg !!!!
            #check1 = (p1.y * p1_fid.y).mean()
            #check2 = (p2.y * p1_fid.y).mean()
#            if check1 > check2:
#                p1_fid.y += p1.y
#                p2_fid.y += p2.y
#            else:
#                p1_fid.y += p2.y
#                p2_fid.y += p1.y

    for i in signal_channel:
        diff_fid[i] = spectrum.FID(p2_fid[i].x, p2_fid[i].y -
                                         p1_fid[i].y)
        a_fid[i] = spectrum.FID(p2_fid[i].x, p1_fid[i].y +
                                      p2_fid[i].y)
    return a_fid, diff_fid, p1_fid, p2_fid


def copy_segment_data(seg_source, seg_target, channel = 1, marker = 3,
                      marker_sample_end = None):
    """
    """
    defined_segments = awg.get_defined_segments(channel = channel)
    if seg_source not in defined_segments.keys():
        print "Segment %d not defined" % seg_source
        return
    len_data = int(defined_segments[seg_source])
    if marker_sample_end is None:
        marker_sample_end = len_data 
    sc = awg.query(':TRAC%d:DATA? %d, 0, %d' % (channel, seg_source, len_data))

    if seg_target in defined_segments.keys():
        awg.delete_segment(seg_target, channel = channel)

    awg.define_segment(channel, len_data, seg_target)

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

    for i in xrange(num_blocks):
        block_data = ','.join(['%d' % d for d in a_sc_new[i * 4800:(i + 1) * 4800]])
        cmd = ":TRAC%d:DATA %d,%d,%s" % (channel, seg_target, i * 4800, block_data)
        awg.write(cmd)
    
    awg.check_for_error()

class Measurent():
    """
    Class to control measurements of the pump - probe configuration
    """

    CHANNELS = ['CHAN1']
    # Initial delay of the synthezier-pulse (compared to the chirped pulse)
    # after the internal pulse trigger is fired 
    initial_pulse_delay = 1.3e-6
    # delay of the chirped pulse after the internal pulse trigger of the
    # synthesizer is fired
    chirped_pulse_delay = 200.0e-6 # 200 microsec.


    def __init__(self):
        # initialize instruments
        self.awg = init_awg()
        self.scope = init_scope()
        self.s1 = s1
        self.s2 = s2

    def set_lo_frequency(self, lo_freq):
        # Lo for up-and downconversion
        self.s1.set_frequency(lo_freq)

        # upload chirped pulse
        # set power levels

    def set_pump_pulse(self, delay, width, rate):
        """
        Sets the pulse at the synthesizer

        :param delay: delay between pump pulse and chirped pulse [s]
        :type delay: float
        :param width: width of the pump pulse [s]
        :type width: float
        :param rate: pulse rate [Hz]
        :para rate: float
        """
        # switch rf off

        pulse_delay = initial_pulse_delay + chirped_pulse_delay - delay
        pulse_period = 1.0 / rate
        min_pulse_period = (pulse_delay + delay + width) / 0.9
        max_pulse_rate = 1.0 / min_pulse_period

        if pulse_delay < width:
            print "Pulse delay (%lf) < width (%lf)" % (pulse_delay, width)
            print "\nError: Pulse delay has to be smaller than width to protect
            low noise amplifiers from damage"
            return

        if pulse_period > min_pulse_period:
            print "Selected rate is too high. \n Maximum rate is 90% of the
            chirped-pulse-delay + delay + width = %lf" % min_pulse_period
            print "Pulse rate will be set to max. rate = %lf" % max_pulse_rate
            rate = max_pulse_rate

        self.s2.switch_rf_power('OFF')
        dummy = self.s2.get_opc()

        self.s2.set_pulse_rate(rate)
        self.s2.set_pulse_width(width)
        self.s2.set_pulse_delay(pulse_delay)

        self.s2.switch_rf_power('ON')
        dummy = self.s2.get_opc()

    def set_pump_frequency(self, freq):
        # Lo for upconversion
        self.s2.set_frequency(freq)

    def upload_chirped_pulse(self, 
                             segment_id,
                             start_freq, 
                             stop_freq, 
                             pulse_length,
                             freq_lo = None,
                             delay = 0.0, 
                             phase = 0.0, 
                             rise_time = 0.0,
                             fall_time = 0.0, 
                             samplemarker = True,
                             syncmarker = True):

        self.awg.upload_chirp(segment_id, start_freq = start_freq, stop_freq =
                              stop_freq, freq_lo = freq_lo, pulse_length =
                              pulse_length, delay = delay, phase = phase,
                              rise_time = rise_time, fall_time = fall_time,
                              samplemarker = samplemarker,
                              syncmarker = syncmarker)
        
        self.awg.check_for_error()

        return segment_id

    def set_2pulse_sequence(self, delay1, delay2, seg1, seg2):
        """
        Generates a sequence of two pulses with delay times in the STABI - Table of the
        AWG (delay1, seg1, delay2, seg2).

        :param delay1: Delay before the first pulse [microseconds]
        :type delay1: float
        :param seg1: segment-id of the first pulse
        :type seg1: int
        :param delay2: Delay before the second pulse [microseconds]
        :type delay2: float
        :param seg2: segment-id of the second pulse
        :type seg2: int
        """
        # Calculate delays in units of samples
        srate = a.get_samplerate()
        num_samples_delay1 = srate * delay1 * 1.0e-6
        num_samples_delay2 = srate * delay2 * 1.0e-6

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
            print "\r %d loop" % i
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
                    fid_single.save(data_dir + filename + s + '_single_%d.dat' % i)

        # Create a spectrum for these data curves
        for s in source:
            # x = [xorigin[s] + i * xfac[s] for i in xrange(len(data[s]))]
            fid[s] = spectrum.FID(x, yorigin[s] + yfac[s] * data[s] / 
                                              float(num_acquisitions))
            if filename is not None:
                fid[s].save(data_dir + filename + s + '.dat')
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
            spec.save('%s.dat' % filename)

        return spec


    def deep_integration(filename, num_seqments, num_averages, start = None, size =
                         None, signal_channel = 1, probe_channel = 4):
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
            print "#%d / %d\r" % (i, num_averages)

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
                    probe_channel = probe_channel)
                # Add data
                if i == 0:
                    p1_fid[channel] = spectrum.FID(p1.x, p1.y)
                    p2_fid[channel] = spectrum.FID(p2.x, p2.y)
                else:
                    p1_fid[channel].y += p1.y
                    p2_fid[channel].y += p2.y

        # Obtain average from sum and generate Average and Difference
        for i in signal_channel:
            p1_fid[i].y = p1_fid[i] / num_averages
            p2_fid[i].y = p2_fid[i] / num_averages
            diff_fid[i] = spectrum.FID(p2_fid[i].x, 
                                       p2_fid[i].y - p1_fid[i].y)
            a_fid[i] = spectrum.FID(p2_fid[i].x, 
                                    (p1_fid[i].y + p2_fid[i].y) / 2.0)
        return a_fid, diff_fid, p1_fid, p2_fid


    def acquire_segments_2pulses(self, filename, num_segments, start = None,
                                    size = None, signal_channel = 1,
                                    probe_channel = 4, probe_point = 27000):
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
            diff_spec.save('%s_diff.dat' % filename)
            avg_spec.save('%s_avg.dat' % filename)
            probe2_spec.save('%s_probe2.dat' % filename)
            probe1_spec.save('%s_probe1.dat' % filename)

        return avg_spec, diff_spec, probe1_spec, probe2_spec


    def measure_delay_dependence(filename, num_seqments, delays, probe_frequency, num_averages = 1,
                                 start = None, size = None, signal_channel = 1,
                                 probe_channel = 4):
        """
        Starts acqusition of Spectra in dependence of the delay of a pump pulse.

        :param filename: name of the output files
        :type filename: string
        :param num_segments: number of segments that will be read
        :type num_segments: int
        :param delays: list of delays that will be probed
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

        initial_pulse_delay = 1.3e-6

        # Verify that delays are within secure limits

        # Initialize peak probe intensity lists
        sig_a = []
        sig_diff = []
        sig_p1 = []
        sig_p2 = []

        if type(signal_channel) is list:
            channel = signal_channel[0]
        else:
            channel = signal_channel

        self.s2.set_pulse_delay(initial_pulse_delay)

        for d in delays:
            dd = 1.0e6 * d
            print "Measure delay %lf" % dd
            pulse_width = 200.0e-6 - d
            # set synthesizer
            self.s2.set_pulse_width(pulse_width)        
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
                a,diff,p1,p2 = self.acquire_segments_2pulses(filename + '_%lf' % dd, 4096,
                                                           signal_channel = signal_channel, 
                                                           probe_channel  = probe_channel)
                a_fid = spectrum.FID(a.x, a.y)
                diff_fid = spectrum.FID(diff.x, diff.y)
                p1_fid = spectrum.FID(p1.x, p1.y)
                p2_fid = spectrum.FID(p2.x, p2.y)

            sig_a.append(a_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                      probe_frequency + 10.0e6))
            sig_diff.append(diff_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                            probe_frequency + 10.0e6))
            sig_p1.append(p1_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                        probe_frequency + 10.0e6))
            sig_p2.append(p2_fid[channel].get_max_power(probe_frequency - 10.0e6,
                                                        probe_frequency + 10.0e6))

            print "Signals a = %lf, diff = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1],
                                                                       sig_diff[-1],
                                                                       sig_p1[-1],
                                                                       sig_p2[-1])
        return sig_a, sig_diff, sig_p1, sig_p2

    def measure_width_dependence(filename, num_seqments, widths, probe_frequency, num_averages = 1,
                                 start = None, size = None, signal_channel = 1, probe_channel = 4):
        """
        performs measurements for different delays.
        """
        sig_a = []
        sig_p1 = []
        sig_p2 = []

        for d in widths:
            dd = 1.0e6 * d 
            print "Measure width %lf" % dd
            pulse_delay = 201.3e-6 - d
            # set synthesizer
            self.s2.set_pulse_delay(pulse_delay)
            self.s2.set_pulse_width(d)        
            if num_averages > 1:
                a, diff, p1, p2 = self.deep_integration(filename + '_%lf' % dd, 4096,
                                                        num_averages, start = start, 
                                                        size = size, 
                                                        signal_channel = signal_channel,
                                                        probe_channel = probe_channel)
            else:
                time.sleep(0.2)
                self.scope.acquire_data()
                dummy = self.scope.query('*OPC?')
                a, diff, p1,p2 = self.acquire_segments_2pulses(filename + '_%lf' % dd, 4096,
                                                                  signal_channel = signal_channel, 
                                                                  probe_channel = probe_channel)
            a_fid = spectrum.FID(a.x, a.y)
            p1_fid = spectrum.FID(p1.x, p1.y)
            p2_fid = spectrum.FID(p2.x, p2.y)

            sig_a.append(a_fid.get_max_power(probe_frequency - 10.0e6,
                                             probe_frequency + 10.0e6))
            sig_p1.append(p1_fid.get_max_power(probe_frequency - 10.0e6,
                                               probe_frequency + 10.0e6))
            sig_p2.append(p2_fid.get_max_power(probe_frequency - 10.0e6,
                                               probe_frequency + 10.0e6))

            print "Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                           sig_p2[-1])
        return sig_a, sig_p1, sig_p2


    def measure_power_dependence(filename, num_seqments, power_level, probe_frequency, num_averages = 1, start = None, size = None):
        """
        performs measurements for different synthesiser power levels.
        """
        sig_a = []
        sig_p1 = []
        sig_p2 = []
        
        #set synthesiser 2 power level
        self.s2.set_power_level(power_level)
        
        for d in power_level:
            
            print "Measure power_level %lf" % d
            pulse_width = 200.8e-6
            # set synthesizer
            self.s2.set_pulse_width(pulse_width)        
            if num_averages > 1:
                a, diff, p1, p2 = self.deep_integration(filename + '_%lf' % d, 4096, num_averages, start = start, size = size)
            else:
                time.sleep(0.2)
                self.scope.acquire_data()
                dummy = self.scope.query('*OPC?')
                a, diff, p1,p2 = self.acquire_segments_2pulses(filename + '_%lf' % d, 4096)

            a_fid = spectrum.FID(a.x, a.y)
            p1_fid = spectrum.FID(p1.x, p1.y)
            p2_fid = spectrum.FID(p2.x, p2.y)

            sig_a.append(a_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
            sig_p1.append(p1_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))
            sig_p2.append(p2_fid.get_max_power(probe_frequency - 10.0e6, probe_frequency + 10.0e6))

            print "Signals a = %lf, p1 = %lf, p2 = %lf" % (sig_a[-1], sig_p1[-1],
                                                           sig_p2[-1])
        return sig_a, sig_p1, sig_p2



