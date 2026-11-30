Measurement and Control 
=======================

About 
-------------
The package provides classes and methods used to control the devices and to conduct measurements.

Library Classes and Methods
---------------------------

.. automodule:: instrument
   :members:

.. automodule:: measurement
   :members:

Examples
--------

Perform automated measurements of spectra in an ice experiment. If the temperature changes by 1° a spectrum, pressures and temperature will be recorded and saved.
:: 

  >>> import measurement as m
  >>> da = m.DataAcquisition(3.1e9, 15e-6)

Initialize the Data Acquisition with 3.1 GSa/s and 15e-6 time span (will be set to 3.125 GSa/s and 20e-6 by the scope).

  >>> da.tm.getTemperature()
  >>> da.gauge.read_pressure(gauge = 1)

Read the temperature and the pressure (from gauge 1 connected to the Center2) via Serial to USB converter (LakeShore connected to ttyUSB0 and Center2 to ttyUSB1).

  >>> da.scope.get_selected_frame()

Read the selected frame of the FastFrame mode (this should be the last frame and thus should equal to the number of frames recorded within the FastFrame mode).

  >>> da.scope.get_data_source()

Check which data source is selected for data transfer.

  >>> da.scope.set_data_source('MATH1')

Select 'MATH1' to be transfered 

  >>> da.wait_for_averages()

Wait until the number of averages have been recorded (number of averages set for math1).

  >>> da.record()

Retrieve the current waveform from the scope.

  >>> da.save_data(name = 'measurement')

Save the last waveform to file named 'measurement'; The Temperature and timestamp will be attached to filename.


  >>> for i in xrange(1000):
         da.wait_for_temperature()
         da.record()
         print('Temperature: %lf' % da.temperature)
         da.save_data(name = 'loop_measurement')


Records 1000 spectra and saves them. New spectra will be recorded only if temperature changes by one degree.


