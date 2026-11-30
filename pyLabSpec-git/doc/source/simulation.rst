Simulations 
=====================

About 
-------------
The package provides classes and methods used to simulate the evolution of the bloch vector and the 
polarization.

Library Classes and Methods
---------------------------

.. automodule:: bloch_simulation
   :members:

Examples
--------

Simulate the evolution of the bloch vector for a resonant pulse with time constants T1 = 20 µs and T2 = 2µs.
:: 

  >>> import bloch_simulation as bs
  >>> bv = bs.bloch_vector(w = -1.0)
  >>> en = bs.environment(T1 = 20.0e-6, T2 = 2.0e-6, mu = 1.4, fieldstrength = 55.0, delta_w = 0.0)
  >>> t, w = bs.solve_bloch_equations(bv, en, -1.0)
  >>> bs.plot_simulation(t, w)


