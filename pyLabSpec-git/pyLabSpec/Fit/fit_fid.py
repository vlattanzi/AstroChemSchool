#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
This module provides functions for fitting FID data. Probably it should be merged into the fit.py module.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import sys, os
if not os.path.dirname(os.path.dirname(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import numpy as np
from scipy.optimize import least_squares

from pyLabSpec.Fit.fit import Parameters
from pyLabSpec.Fit.fit import Parameter

fit_control_parameters = {'x_scale': 'jac', 'ftol': 1.0e-12, 'gtol': 1.0e-12, 'xtol': 1.0e-12, 'method': 'lm', 'jac': '2-point'}


def phase(freq, freq_start, freq_stop, pulse_duration):
    return (freq - freq_start) / (freq_stop - freq_start) * pulse_duration

def peak(t, freq, tau, freq_start, freq_stop, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau * (t + dt)) * np.sin(2.0 * np.pi * freq * (t + dt))

def peak2(t, freq, tau1, tau2, freq_start, freq_stop, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau1 * (t )-tau2 * (t )**2) * np.sin(2.0 * np.pi * freq * (t + dt))

def peak3(t, freq, tau1, tau2, dt): #pulse_duration):
    #dt = phase(freq, freq_start, freq_stop, pulse_duration)
    return np.exp(-tau1 * t - tau2 * t**2) * np.sin(2.0 * np.pi * (freq * t + dt))

def doublepeak(t, freq, splitting, tau, freq_start, freq_stop, amplitude1, amplitude2, dt): #pulse_duration):
    return (amplitude1 * peak(t, freq - 0.5 * splitting, tau, freq_start, freq_stop, dt) #, pulse_duration)
            + amplitude2 * peak(t, freq + 0.5 * splitting, tau, freq_start, freq_stop, dt)) #pulse_duration))

def doublepeak2(t, freq, splitting, tau1, tau2, amplitude1, amplitude2, dt1, dt2): #pulse_duration):
    return (amplitude1 * peak3(t, freq - 0.5 * splitting, tau1, tau2, dt1) #, pulse_duration)
            + amplitude2 * peak3(t, freq + 0.5 * splitting, tau1, tau2, dt2)) #pulse_duration))

def line(p0, t, window=1.0):
    """
    Calculate a line in the time domain.
    """
    freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2 = p0
    return window * doublepeak2(t, freq, splitting, tau, tau2, amplitude1, amplitude2, dt1, dt2)

LINE_PARAMETER_NAMES = ['frequency', 'splitting', 'tau', 'tau2',
                        'amplitude_i_peak1', 'amplitude_i_peak2', 'dt_i_peak1', 'dt_i_peak2',
                        'amplitude_q_peak1', 'amplitude_q_peak2', 'dt_q_peak1', 'dt_q_peak2']


BETA_INDEX = 12  # optional 13th line parameter: exponent of the stretched exponential


def envelope(t, tau, tau2=0.0, beta=None):
    """
    Envelope of a line:

        exp(-tau t - tau2 t^2)      (beta None or NaN)
        exp(-(tau t)^beta)          (stretched exponential, tau2 is ignored)
    """
    t = np.asarray(t, dtype=float)
    if beta is None or not np.isfinite(beta):
        return np.exp(-tau * t - tau2 * t * t)
    return np.exp(-(max(tau, 0.0) * np.clip(t, 0.0, None)) ** beta)


def line_parameters(params):
    """
    Line parameters as an array (num_lines, 13); the 13th column is beta
    (NaN: envelope exp(-tau t - tau2 t^2)). Accepts lists of lines with 12
    or 13 parameters (also mixed).
    """
    rows = []
    for p in params:
        p = [np.nan if v is None else float(v) for v in p]
        if len(p) == 12:
            p = p + [np.nan]
        if len(p) != 13:
            raise ValueError("a line has 12 or 13 parameters (%s, beta)" % ", ".join(LINE_PARAMETER_NAMES))
        rows.append(p)
    return np.array(rows, dtype=float).reshape(-1, 13)


def _simulate_lines_chunk(t0, dt, num, params, block):
    """
    Complex I and Q signals of all lines for the uniform time grid
    t0 + dt * arange(num) (see simulate_lines_iq).
    """
    num_blocks = -(-num // block)
    num_padded = num_blocks * block
    t = t0 + dt * np.arange(num_padded)
    tb = t0 + dt * block * np.arange(num_blocks)  # start of each block
    tau_ = dt * np.arange(block)  # time within a block
    sum_i = np.zeros((num_blocks, block), dtype=complex)
    sum_q = np.zeros((num_blocks, block), dtype=complex)
    tmp = np.empty((num_blocks, block), dtype=complex)
    env = np.empty(num_padded)
    for freq, split, tau1, tau2, ai1, ai2, dti1, dti2, aq1, aq2, dtq1, dtq2, beta in params:
        if np.isfinite(beta):
            env[:] = envelope(t, tau1, 0.0, beta)
        else:
            # envelope exp(-tau1 t - tau2 t^2)
            np.multiply(t, -tau2, out=env)
            env -= tau1
            env *= t
            np.exp(env, out=env)
        env2 = env.reshape(num_blocks, block)
        for f, ai, dti, aq, dtq in ((freq - 0.5 * split, ai1, dti1, aq1, dtq1),
                                    (freq + 0.5 * split, ai2, dti2, aq2, dtq2)):
            # exp(2 pi i f (T + tau)) = exp(2 pi i f T) * exp(2 pi i f tau)
            phase_b = np.exp(2j * np.pi * f * tb)
            phase_t = np.exp(2j * np.pi * f * tau_)
            np.multiply(phase_b[:, None], phase_t[None, :], out=tmp)
            tmp *= env2
            # A sin(2 pi (f t + dt)) = Im(A exp(2 pi i dt) exp(2 pi i f t))
            sum_i += (ai * np.exp(2j * np.pi * dti)) * tmp
            sum_q += (aq * np.exp(2j * np.pi * dtq)) * tmp
    return sum_i.ravel()[:num].imag, sum_q.ravel()[:num].imag


def simulate_lines_iq(t, params, block=1024, chunk=65536, max_workers=None):
    """
    Simulates the I and Q signals of many lines (doublepeak2 for each channel),
    i.e. for each line

        I(t) = sum_k A_ik exp(-tau t - tau2 t^2) sin(2 pi (f_k t + dt_ik))
        Q(t) = sum_k A_qk exp(-tau t - tau2 t^2) sin(2 pi (f_k t + dt_qk))

    with f_1,2 = frequency -/+ splitting / 2. The result is identical to
    line() (within ~1e-10 relative) but much faster: the phase factor is
    computed block-separable and the time axis is processed in parallel.

    :param t: time axis (uniform spacing)
    :param params: array (num_lines, 12) with the parameters in the order of
                   LINE_PARAMETER_NAMES, optionally with beta as 13th column
                   (stretched exponential exp(-(tau t)^beta), see envelope)
    :returns: (i, q) arrays with the shape of t
    """
    t = np.asarray(t, dtype=float)
    i_sig = np.zeros_like(t)
    q_sig = np.zeros_like(t)
    if len(t) == 0 or len(params) == 0:
        return i_sig, q_sig
    params = line_parameters(params)

    dt = (t[-1] - t[0]) / (len(t) - 1) if len(t) > 1 else 1.0
    if len(t) > 1 and not np.allclose(np.diff(t), dt, rtol=1.0e-6, atol=0.0):
        # non-uniform time axis: direct evaluation
        for p in params:
            env = envelope(t, p[2], p[3], p[12])
            for comp, fk in enumerate((p[0] - 0.5 * p[1], p[0] + 0.5 * p[1])):
                i_sig += p[4 + comp] * env * np.sin(2.0 * np.pi * (fk * t + p[6 + comp]))
                q_sig += p[8 + comp] * env * np.sin(2.0 * np.pi * (fk * t + p[10 + comp]))
        return i_sig, q_sig

    starts = list(range(0, len(t), chunk))

    def work(start):
        num = min(chunk, len(t) - start)
        i_sig[start:start + num], q_sig[start:start + num] = _simulate_lines_chunk(
            t[0] + start * dt, dt, num, params, block)

    if len(starts) == 1:
        work(starts[0])
    else:
        from concurrent.futures import ThreadPoolExecutor
        if max_workers is None:
            max_workers = min(len(starts), os.cpu_count() or 1)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            list(pool.map(work, starts))
    return i_sig, q_sig


def slope(x, a, b):
    return a * x + b

def _free(parameters):
    """Returns the list of unlocked parameters."""
    return [param for param in parameters if not param.locked]


def _set_free(parameters, values):
    """Sets the unlocked parameters to the given values (in order)."""
    for param, value in zip(_free(parameters), values):
        param.set(value)


def covariance(res):
    """
    Covariance matrix of the fitted parameters from a least_squares result.

    The Jacobian columns are normalised before the inversion, because the fit
    parameters differ by many orders of magnitude (amplitudes ~1e-6,
    frequencies ~1e9), which makes J^T J numerically singular otherwise. The
    covariance is scaled with the reduced chi-square of the residuals.

    :param res: result of scipy.optimize.least_squares
    :returns: covariance matrix (filled with inf if it cannot be determined)
    :rtype: np.ndarray
    """
    jac = np.asarray(res.jac)
    num_points, num_params = jac.shape
    if num_params == 0:
        return np.zeros((0, 0))
    if num_points <= num_params:
        return np.full((num_params, num_params), np.inf)
    norm = np.linalg.norm(jac, axis=0)
    norm[norm == 0] = 1.0
    js = jac / norm
    try:
        cov_s = np.linalg.inv(js.T @ js)
    except np.linalg.LinAlgError:
        cov_s = np.linalg.pinv(js.T @ js)
    s_sq = (np.asarray(res.fun) ** 2).sum() / float(num_points - num_params)
    return cov_s / np.outer(norm, norm) * s_sq


def _run_fit(residual, parameters, output):
    p0 = [param() for param in _free(parameters)]
    res = least_squares(residual, p0,
                        x_scale=fit_control_parameters['x_scale'],
                        ftol=fit_control_parameters['ftol'],
                        gtol=fit_control_parameters['gtol'],
                        xtol=fit_control_parameters['xtol'],
                        method=fit_control_parameters['method'],
                        jac=fit_control_parameters['jac'],
                        )
    # make sure the parameters hold the optimum (and not the last evaluation)
    _set_free(parameters, res.x)

    if output == 'raw':
        return res

    covar = covariance(res)
    err = []
    for i, param in enumerate(_free(parameters)):
        unc = float(np.sqrt(np.abs(covar[i, i])))
        param.unc = unc
        param.error = unc
        err.append(unc)
    return res.x, err, res


def fit(function, parameters, y, x=None, output='raw'):
    """
    Fits x,y data points to the function using parameters.

    :param function: Function which is used in the fit (called with x, it reads
                     the current values of the parameters)
    :type function: method
    :param parameters: list of parameters
    :type parameters: list of type Parameter
    :param y: y-datapoints
    :type y: list of float
    :param x: x-datapoints
    :type x: list of float
    :param output: 'raw' returns the least_squares result, 'param' returns
                   (pfinal, uncertainties, result); the uncertainties are also
                   stored in Parameter.unc.
    :type output: str
    """
    y = np.asarray(y)
    if x is None:
        x = np.arange(y.shape[0])

    def f(params):
        _set_free(parameters, params)
        return y - function(x)

    return _run_fit(f, parameters, output)


def fit_functions(functions, parameters, y, x=None, output='raw'):
    """
    Fits several data sets (e.g. the I and Q signals) simultaneously, each to
    its own function but with a common set of parameters.

    :param functions: list of functions used in the fit (one per data set)
    :type functions: list of methods
    :param parameters: list of parameters
    :type parameters: list of type Parameter
    :param y: list of y-datapoints (one array per function)
    :type y: list of arrays
    :param x: x-datapoints (common to all data sets)
    :type x: list of float
    :param output: 'raw' returns the least_squares result, 'param' returns
                   (pfinal, uncertainties, result); the uncertainties are also
                   stored in Parameter.unc.
    :type output: str
    """
    y = [np.asarray(yy) for yy in y]
    if x is None:
        x = np.arange(len(y[0]))

    def f(params):
        _set_free(parameters, params)
        return np.concatenate([(y[i] - functions[i](x)) for i in range(len(functions))])

    return _run_fit(f, parameters, output)


class Analysis:

    def __init__(self):
        self.peaks = []
        self.properties = {}

    def load(self, fname, wdir=''):
        """
        Load stored results from previous analysis.
        """
        filename = wdir + fname

        try:
            fin = open(filename, 'rb')
            self.properties = np.load(fin, allow_pickle=True).item()
            self.peaks = self.properties['peaks']
            fin.close()
        except FileNotFoundError:
            pass

    def save(self, fname, wdir=''):
        """
        Save the properties of the peaks that have been fitted already
        """
        filename = wdir + fname

        fout = open(filename, 'wb')
        np.save(fout, self.properties)
        fout.close()

    def get_fit_parameter(self, idx):
        """
        Get the fit parameters of a peak
        """
        fit_p = np.array(self.properties['fit_parameter'][idx])
        try:
            fit_p_unc = np.array(self.properties['fit_parameter_unc'][idx])
        except:
            fit_p_unc = np.zeros_like(fit_p)

        fit_p_locked = fit_p_unc == 0.0

        pFreq = Parameter(name='frequency', value=fit_p[0], unc=fit_p_unc[0], locked=fit_p_locked[0])
        pSplitting = Parameter(name='splitting', value=fit_p[1], unc=fit_p_unc[1], locked=fit_p_locked[1])
        pTau = Parameter(name='tau', value=fit_p[2], unc=fit_p_unc[2], locked=fit_p_locked[2])
        pTau2 = Parameter(name='tau2', value=fit_p[3], unc=fit_p_unc[3], locked=fit_p_locked[3])

        amplitude_i1 = Parameter(name='amplitude_i_peak1', value=fit_p[4], unc=fit_p_unc[4], locked=fit_p_locked[4])
        amplitude_i2 =  Parameter(name='amplitude_i_peak2', value=fit_p[5], unc=fit_p_unc[5], locked=fit_p_locked[5])
        dt_i1 = Parameter(name='dt_i_peak1', value=fit_p[6], unc=fit_p_unc[6], locked=fit_p_locked[6])
        dt_i2 = Parameter(name='dt_i_peak2', value=fit_p[7], unc=fit_p_unc[7], locked=fit_p_locked[7])
#
        amplitude_q1 = Parameter(name='amplitude_q_peak1', value=fit_p[8], unc=fit_p_unc[8], locked=fit_p_locked[8])
        amplitude_q2 =  Parameter(name='amplitude_q_peak2', value=fit_p[9], unc=fit_p_unc[9], locked=fit_p_locked[9])
        dt_q1 = Parameter(name='dt_q_peak1', value=fit_p[10], unc=fit_p_unc[10], locked=fit_p_locked[10])
        dt_q2 = Parameter(name='dt_q_peak2', value=fit_p[11], unc=fit_p_unc[11], locked=fit_p_locked[11])

        p =  Parameters([pFreq, pSplitting, pTau, pTau2,
                         amplitude_i1, amplitude_i2, dt_i1, dt_i2,
                         amplitude_q1, amplitude_q2, dt_q1, dt_q2])
        
        return p

    def create_lin_file(self, filename=None, tag=None, lo_freq=13000.0, wdir=''):
        """
        Create a lin file from the fit results
        """

        if filename is not None:
            fout = open(os.path.join(wdir, filename), 'w')

        for idx in range(len(self.properties['peaks'])):

            if self.properties['popts'][idx] is not None:
                freq_exp = self.properties['fit_parameter'][idx][0]*1.0e-6
                splitting = self.properties['fit_parameter'][idx][1]*1.0e-6
                
                trans = self.properties['transitions'][idx][0]
                if tag is not None and trans.tag != tag:
                    continue

                if (trans.calc_freq - lo_freq) > 0.0:
                    freq_exp = lo_freq + freq_exp
                else:
                    freq_exp = lo_freq - freq_exp

                # print("%16.4lf" % freq_exp, "%10.4lf" % (freq_exp - trans.calc_freq), trans)
                qn_str = "".join("%3d" % int(q) for q in trans.qn_str.split()) 

                if filename is not None:
                    fout.write("%-36s %16.4lf  0.02  %10.8lf %16.4lf  %10.4lf  %d \n"
                               % (qn_str, freq_exp, trans.intensity, trans.calc_freq, splitting, trans.tag))
                else:
                    print("%-36s %16.4lf  0.02  %10.8lf %16.4lf  %10.4lf  %d"
                          % (qn_str, freq_exp, trans.intensity, trans.calc_freq, splitting, trans.tag))
        if filename is not None:
            fout.close()

