The Waveformbuilder
=====================

About 
-------------

This module provides classes and functions to calculate and generate the
waveform of a signal. Methods are provided for plotting and simulation.

Usage
------



Examples
--------

Defines a chirp pulse signal swept from 23500 MHz to 24500 MHz and calculates
the I and Q signal.
:: 

  >>> from Simulations import waveformbuilder as wb
  >>> chirp = wb.Chirp(23500, 24500)
  >>> i, q = chirp.calc_iq_waveform()
  >>> i.plot()
  >>> q.plot()


The theoretical power spectrum can also be obtained and plotted:

  >>> spectrum = chirp.calc_power_spectrum()
  >>> spectrum.plot()

Library Classes and Methods
---------------------------

.. automodule:: waveformbuilder
   :members:


