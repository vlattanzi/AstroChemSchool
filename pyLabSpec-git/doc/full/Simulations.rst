Simulations package
===================

About 
-------------
The package provides classes and methods used to simulate the evolution of the bloch vector and the 
polarization.

Simulations.bloch_simulation module
-----------------------------------

.. automodule:: Simulations.bloch_simulation
    :members:
    :undoc-members:
    :show-inheritance:

Simulations.simulate_data module
--------------------------------

.. automodule:: Simulations.simulate_data
    :members:
    :undoc-members:
    :show-inheritance:

Simulations.spectra module
--------------------------

.. automodule:: Simulations.spectra
    :members:
    :undoc-members:
    :show-inheritance:

Simulations.waveformbuilder module
----------------------------------

.. automodule:: Simulations.waveformbuilder
    :members:
    :undoc-members:
    :show-inheritance:


Module contents
---------------

.. automodule:: Simulations
    :members:
    :undoc-members:
    :show-inheritance:

Examples
--------

Simulate the evolution of the bloch vector for a resonant pulse with time constants T1 = 20 µs and T2 = 2µs.
:: 

  >>> import bloch_simulation as bs
  >>> bv = bs.bloch_vector(w = -1.0)
  >>> en = bs.environment(T1 = 20.0e-6, T2 = 2.0e-6, mu = 1.4, fieldstrength = 55.0, delta_w = 0.0)
  >>> t, w = bs.solve_bloch_equations(bv, en, -1.0)
  >>> bs.plot_simulation(t, w)
