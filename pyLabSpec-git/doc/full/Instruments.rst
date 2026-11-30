Instruments package
===================

About 
-------------
The package provides classes and methods used to control instrument devices such as synthesizers, pressure gauges, scopes, etc..

Instruments.instrument module
-----------------------------

.. automodule:: Instruments.instrument
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.awg module
----------------------

.. automodule:: Instruments.awg
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.delay_generator module
----------------------------------

.. automodule:: Instruments.delay_generator
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.digitizer module
----------------------------

.. automodule:: Instruments.digitizer
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.lockin module
-------------------------

.. automodule:: Instruments.lockin
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.massflowcontroller module
-------------------------------------

.. automodule:: Instruments.massflowcontroller
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.measurement module
------------------------------

.. automodule:: Instruments.measurement
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.multimeter module
-----------------------------

.. automodule:: Instruments.multimeter
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.pc_exceptions module
--------------------------------

.. automodule:: Instruments.pc_exceptions
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.pressure_gauges module
----------------------------------

.. automodule:: Instruments.pressure_gauges
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.scope module
------------------------

.. automodule:: Instruments.scope
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.socket_client_thread module
---------------------------------------

.. automodule:: Instruments.socket_client_thread
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.synthesizer module
------------------------------

.. automodule:: Instruments.synthesizer
    :members:
    :undoc-members:
    :show-inheritance:

Instruments.temperature_reading module
--------------------------------------

.. automodule:: Instruments.temperature_reading
    :members:
    :undoc-members:
    :show-inheritance:


Module contents
---------------

.. automodule:: Instruments
    :members:
    :undoc-members:
    :show-inheritance:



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
