Pump-Probe Measurements
=========================

About 
-------------
The package provides classes and methods to perform pump probe experiments.
Pump probe sequences are uploaded into the arbitrary waveform generator and
data is acquired using the segmented memory of the scopy / digitizer.

Library Classes and Methods
---------------------------

.. automodule:: Scripts.measurement_pump_probe
   :members:

Examples
--------

The following example shows how a measurement is configured and started.::

  >>> import Scripts.measurement_pump_probe as mpp
  >>> ms = mpp.Measurement()
  >>> ms.set_widths([0.1, 0.2, 0.3, 0.4, 0.5])
  >>> ms.set_delays([0.1, 0.2, 0.3, 0.4, 0.5])
  >>> ms.set_working_dir('/Data/')
  >>> ms.add_measurement('11', 'Pump11.dat', 'Measurements/', 
                         pump_pulse_frequency = 234.5, 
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
  >>> ms.init_measurement()
  >>> ms.do_measurements(25, comment = 'Pump Probe Experiments with 
               new pressure ports, valve1 = 5.0e-6, valve2 = 1.45e+2')

