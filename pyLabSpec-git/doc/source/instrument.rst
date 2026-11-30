The Instrument package
=======================

About 
-------------
The package provides classes and methods used to control instrument devices such as synthesizers, pressure gauges, scopes, etc..

Library Classes and Methods
---------------------------

Instrument
__________

General class to manage the communication of devices (TCP/IP, Serial, GPIB)

.. automodule:: Instruments.instrument
   :members:

Synthesizer
___________
Class to communicate with synthesizers.

.. automodule:: Instruments.synthesizer
   :members:

Aribtrary Waveform Generator
____________________________
Class to communicate with arbitrary waveform generators.

.. automodule:: Instruments.awg
   :members:

Scopes
______
Class to communicate with scopes.

.. automodule:: Instruments.scope
   :members:

Pressure Gauges
_______________
Class to communicate and control pressure gauges.

.. automodule:: Instruments.pressure_gauges
   :members:



Examples
--------

  >>> Communication with a Pfeiffer DualGauge Controller TPG 362 via ethernet:
  >>> from Instruments import pressure_gauges
  >>> pressure_gauges.instr.get_ethernet_devices('172.16.28.255')
  >>> tpg = pressure_gauges.PfeifferDualGauge(com = 'TCPIP', host = '172.16.28.131', port = 8000, timeout = 1.0)                   

  {'host': '172.16.28.131', 'port': 8000, 'timeout': 1.0}                                                                                                                    host 172.16.28.131                                                                                                                                                         port 8000                                                                                                                                                                  timeout 1.0
  Connected: PKR,CMR/APR

  >>> tpg.get_pressure()
  Out[13]: ['OK', 0.00593, 'OK', 0.025902]

  >>> tpg.query('SEN,2,2')


