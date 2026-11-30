Spectrum package
================

About 
-------------
The package provides classes and methods to handle spectral data. It can be
used to analyze and process measured data.

Spectrum.Filters module
-----------------------

.. automodule:: Spectrum.Filters
    :members:
    :undoc-members:
    :show-inheritance:

Spectrum.analyze_results module
-------------------------------

.. automodule:: Spectrum.analyze_results
    :members:
    :undoc-members:
    :show-inheritance:

Spectrum.constants module
-------------------------

.. automodule:: Spectrum.constants
    :members:
    :undoc-members:
    :show-inheritance:

Spectrum.spectrum module
------------------------

.. automodule:: Spectrum.spectrum
    :members:
    :undoc-members:
    :show-inheritance:

Spectrum.spectrum_dictionaries module
-------------------------------------

.. automodule:: Spectrum.spectrum_dictionaries
    :members:
    :undoc-members:
    :show-inheritance:


Module contents
---------------

.. automodule:: Spectrum
    :members:
    :undoc-members:
    :show-inheritance:

Examples
--------

The following example shows how to load the recorded FID from the file
'fid_example.dat'. ftype specifies the data format of that file ('ocf' stands
for one column format and contains only the intensity information. Thus the
time information is derived from the samplerate). An instance of the class
'FID' is returned.
:: 

  >>> from Spectrum import spectrum 
  >>> fid = spectrum.load_fid('fid_example.dat', ftype = 'ocf', samplerate = 3.125e9)

The class FID provides a number of methods to plot, filter and analyze the
spectral data. 

The frequency spectrum can be obtained with the method calc_power_spec. The
command

  >>> x, y, wx, wy = fid.calc_power_spec(time_start = 2.0e6, time_stop = 10.0e6)

will calculate the power spectrum with applied window function (wx, wy) and
without (x, y). An instance of spectrum can subsequently obtained via 

  >>> spec = spectrum.Spectrum(x, y)

The FID or its envelope as well as the spectrum in the frequency domain can be
plotted directly via the following commands:

  >>> fid.plot()
  >>> fid.plot_envelope(type = 'log')
  >>> fid.plot_power_spec(time_start = 2.0e6, time_stop = 10.0e6)
