Simulations of spectra
=======================

About 
-------------
The package provides classes and methods used to simulate spectra recorded with
different setups, such as absorption spectrometer, chirped pulse spectrometer or
emission spectrometer.


Library Classes and Methods
---------------------------

.. automodule:: Simulations.spectra
   :members:

Define transition
-------------------

Example how to define a transition (f = 100MHz, gamma = 120 kHz, logint = -5.0):
::

  >>> from Simulations import spectra as s
  >>> trans = s.transitions(100.0, -5.0)
  >>> trans.set_gamma(120000.0)
  >>> trans.set_pressure(1.0)


Example: Absorption spectrometer
---------------------------------

Simulate an absorption spectrum of a transition using modulation frequency = 10
kHz, modulation depth = 100 kHz, optical NEP = 5.0e-9 / 4000.0, signal power =
0.1 mW.  :: 

  >>> import Simulations.spectra as s 
  >>> sabs = s.absorption(trans)
  >>> sabs.set_scan_range(98.0e6, 102.0e6, 20.0e3)
  >>> sabs.set_system_nep(5.0e-9)
  >>> sabs.set_responsivity(4000)
  >>> sabs.set_lo_power(1.0e-4)
  >>> sabs.set_time_constant_lockin(0.02)
  >>> sabs.simulate_spectrum()
  >>> sabs.spec_2f_noise.plot()
  >>> sabs.spec_1f_noise.plot()


Example: Chirped Pulse Spectrometer
-----------------------------------

Simulate the time domain and frequency spectrum obtained with an chirped pulse
spectrometer (Noise figure of the detector 10dB, pulse power = 1W) : ::

  >>> chirp = s.chirp(trans)
  >>> chirp.receiver.set_noise_figure(10.0)
  >>> chirp.set_power(1.0)
  >>> chirp.generate_fid_spectrum(num_averages=200)
  >>> chirp.spectrum_noise.plot()
  >>> chirp.fid_td_spec_noise.plot() 
  >>> chirp.fid_td_spec_noise.plot_amplitude_spec()

Example: Emission Spectrometer
--------------------------------

Simulate the spectrum obtained with an emission spectrometer:
::
   
  >>> em = s.emission(trans)
  >>> em.transition.set_intensity(-1.0)
  >>> em.set_record_length(s.XFFTS['recordlength'])
  >>> em.set_background_temperature(77.0)
  >>> em.set_ambient_temperature(290.0)
  >>> em.set_system_temperature(120.0)
  >>> em.set_number_of_averges(1)
  >>> em.generate_cold_spectrum()
  >>> em.generate_hot_spectrum()

  >>> s.spectrum.pg.plot(em.cold_spectrum.x, (em.hot_spectrum.y - em.cold_spectrum.y) \
        / (s.kB * em.receiver.channel_bandwidth), pen = (1,5))
