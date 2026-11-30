#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
Narrow-band fitting of FID signals (I and Q channel) recorded with a chirped
pulse spectrometer.

Each line consists of two (Doppler) components at f -/+ splitting / 2 with a
common envelope exp(-tau t - tau2 t^2). In each channel (I, Q) a component
has its own amplitude and phase:

    X(t) = sum_k A_Xk exp(-tau t - tau2 t^2) sin(2 pi (f_k t + dt_Xk))

(the same model as fit_fid.doublepeak2 / line). Instead of fitting the full
band (600k samples, all other lines in the residual) the signal is mixed down
to the frequency of the line (or a cluster of lines) and decimated in two
stages:

1. mixing with exp(-2 pi i f0 t) and decimation to fs1 (default 40 MHz) with a
   short FIR filter. The samples whose filter support crosses the edges of
   the time window are dropped, so the transient of the excitation pulse does
   not enter the fit.
2. a narrow FIR low pass (the fit bandwidth) that suppresses all other lines.
   It is applied in exactly the same way to the data and to the model, so no
   further samples have to be dropped.

Amplitudes and phases enter the model linearly (a sin + b cos), so they are
determined by linear least squares for each set of nonlinear parameters
(variable projection). The nonlinear parameters are the line frequencies and
the common splitting, tau and tau2 (each of them can be fixed).

The uncertainties are derived from the full Jacobian (nonlinear and linear
parameters) and the reduced chi-square of the fit.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
from types import SimpleNamespace

import numpy as np
from scipy import signal
from scipy import fft as sp_fft
from scipy.optimize import least_squares

from pyLabSpec.Fit import fit_fid
from pyLabSpec.Fit.fit_fid import LINE_PARAMETER_NAMES

# scaling of the nonlinear parameters in the optimizer
_SCALE = {'frequency': 1.0e3, 'splitting': 1.0e3, 'tau': 1.0e4, 'tau2': 1.0e9, 'beta': 1.0}


class NarrowbandFitter(object):
    """
    Narrow-band fits of lines in an I/Q FID signal.

    :param t: time axis [s] (uniform)
    :param i: I signal
    :param q: Q signal
    :param tstart: start of the time window [s]
    :param tstop: end of the time window [s]
    :param fs1: sample rate after the first decimation stage [Hz]
    :param stage1_length: length of the FIR filter of the first stage [s]
    """

    def __init__(self, t, i, q, tstart, tstop, fs1=40.0e6, stage1_length=0.4e-6):
        self.t = np.asarray(t, dtype=float)
        self.i = np.asarray(i, dtype=float)
        self.q = np.asarray(q, dtype=float)
        self.dt = (self.t[-1] - self.t[0]) / (len(self.t) - 1)
        self.tstart = float(tstart)
        self.tstop = float(tstop)

        self.decimation = max(1, int(round(1.0 / (fs1 * self.dt))))
        self.fs1 = 1.0 / (self.decimation * self.dt)

        # stage 1 FIR filter: pass band +-0.3 fs1, symmetric, odd length
        half = int(round(0.5 * stage1_length / self.dt))
        half = max(half, 2 * self.decimation)
        self.h1 = signal.firwin(2 * half + 1, 0.3 * self.fs1, fs=1.0 / self.dt)  # unity gain
        self.h1_half = half

        # The first stage is done in the frequency domain: the spectrum of the
        # (zero padded) signal is calculated once, for each band only the bins
        # around the line are multiplied with the frequency response of h1 and
        # transformed back (equivalent to mixing, filtering with h1 and
        # decimation). The padding (> filter length) avoids wrap-around.
        num_dec = int(np.ceil((len(self.t) + 2 * half) / self.decimation))
        self.num_dec = sp_fft.next_fast_len(num_dec)
        self.num_pad = self.num_dec * self.decimation
        self.df = 1.0 / (self.num_pad * self.dt)
        h1_pad = np.zeros(self.num_pad)
        h1_pad[:len(self.h1)] = self.h1
        h1_pad = np.roll(h1_pad, -half)  # zero phase (center of the filter at index 0)
        response = sp_fft.fft(h1_pad)
        k = np.arange(-(self.num_dec // 2), self.num_dec - self.num_dec // 2)
        self._band_offsets = k
        self._h1_response = response[k % self.num_pad]

        # decimated time axis
        self.t1 = self.t[0] + self.decimation * self.dt * np.arange(self.num_dec)
        # samples whose filter support lies completely inside the window
        margin = (self.h1_half + 1) * self.dt
        self.valid1 = (self.t1 - margin >= self.tstart) & (self.t1 + margin <= self.tstop)
        self.t_fit = self.t1[self.valid1]

        self.set_data(self.i, self.q)

    def set_data(self, i, q):
        """
        Replaces the I and Q signals (e.g. by the residual after subtracting
        fitted lines); data outside the time window are set to zero.
        """
        self.i = np.asarray(i, dtype=float)
        self.q = np.asarray(q, dtype=float)
        inside = (self.t >= self.tstart) & (self.t <= self.tstop)
        self.i_win = np.where(inside, self.i, 0.0)
        self.q_win = np.where(inside, self.q, 0.0)
        self._spec_i = sp_fft.fft(self.i_win, n=self.num_pad)
        self._spec_q = sp_fft.fft(self.q_win, n=self.num_pad)

    # ------------------------------------------------------------------
    def snap_frequency(self, f0):
        """Mixing frequency on the frequency grid of the first stage."""
        return round(f0 / self.df) * self.df

    def baseband(self, f0):
        """
        Mixes the windowed I and Q signals with exp(-2 pi i f0 t) and
        decimates them (stage 1).

        :param f0: mixing frequency [Hz] (> 0); it is rounded to the
                   frequency grid (see snap_frequency)
        :returns: (zi, zq) complex signals on self.t_fit
        """
        k0 = int(round(f0 / self.df))
        idx = (k0 + self._band_offsets) % self.num_pad
        # phase of the mixing signal at t[0]
        phase = np.exp(-2j * np.pi * k0 * self.df * self.t[0])
        result = []
        for spec in (self._spec_i, self._spec_q):
            band = spec[idx] * self._h1_response
            z = sp_fft.ifft(sp_fft.ifftshift(band)) * (self.num_dec / self.num_pad) * phase
            result.append(z[self.valid1])
        return result[0], result[1]

    def baseband_resample(self, f0):
        """
        Same as baseband (time-domain implementation with
        scipy.signal.resample_poly, slower; used for tests).
        """
        f0 = self.snap_frequency(f0)
        mix = np.exp(-2j * np.pi * f0 * self.t)
        result = []
        for x in (self.i_win, self.q_win):
            z = signal.resample_poly(x * mix, 1, self.decimation, window=self.h1)
            z = np.concatenate([z, np.zeros(max(0, self.num_dec - len(z)), dtype=complex)])
            result.append(z[:self.num_dec][self.valid1])
        return result[0], result[1]

    def line_baseband(self, lines, f0):
        """
        Baseband signals (as returned by baseband) of model lines.

        :param lines: list of lines (12 parameters, LINE_PARAMETER_NAMES)
        :param f0: mixing frequency (on the grid, see snap_frequency)
        """
        t = self.t_fit
        zi = np.zeros(len(t), dtype=complex)
        zq = np.zeros(len(t), dtype=complex)
        for p in fit_fid.line_parameters(lines):
            f, split, tau, tau2 = p[0:4]
            env = fit_fid.envelope(t, tau, tau2, p[12])
            for comp, fk in enumerate((f - 0.5 * split, f + 0.5 * split)):
                carrier = env * np.exp(2j * np.pi * (abs(fk) - f0) * t)
                zi += _amplitude_phase_to_coefficient(p[4 + comp], p[6 + comp], fk) * carrier
                zq += _amplitude_phase_to_coefficient(p[8 + comp], p[10 + comp], fk) * carrier
        return zi, zq

    # ------------------------------------------------------------------
    def fit(self, frequencies, splitting, tau, tau2=0.0,
            vary_frequency=True, vary_splitting=True, vary_tau=True, vary_tau2=False,
            bandwidth=2.0e6, f0=None, edge_taper=0.5e-6, add_lines=None,
            envelope=None, limits=None, scales=None, beta=None, vary_beta=False):
        """
        Fits one line or a cluster of lines with common splitting and decay.

        :param frequencies: start values of the (signed) IF frequencies [Hz]
        :param splitting: Doppler splitting [Hz]
        :param tau: linear decay constant [1/s]
        :param tau2: quadratic decay constant [1/s^2]
        :param vary_*: fit the parameter (True) or keep it fixed
        :param bandwidth: band width of the second filter stage [Hz]; it has
                          to contain all lines of the cluster
        :param f0: center frequency of the band [Hz] (default: center of the
                   lines)
        :param edge_taper: length of the cosine taper at both edges of the
                           time window [s] (applied to data and model)
        :param add_lines: lines (12 parameters each) that are added to the
                          data before the fit, e.g. lines that have been
                          subtracted from the data (set_data) and are refitted
                          together with new ones
        :param envelope: function env(t, tau, tau2) of the envelope that is
                         used instead of exp(-tau t - tau2 t^2) (tau and tau2
                         are then its two shape parameters)
        :param limits: bounds of the nonlinear parameters, e.g.
                       {'tau2': (0.1, 2.0)} (overrides the defaults)
        :param scales: scales of the nonlinear parameters in the optimizer
                       (overrides the defaults, e.g. {'tau2': 1.0})
        :param beta: exponent of the stretched exponential envelope
                     exp(-(tau t)^beta); None: exp(-tau t - tau2 t^2). With
                     beta, tau2 is 0 and the lines get beta as 13th parameter.
        :param vary_beta: fit beta (common to all lines of the fit)
        :returns: NarrowbandResult
        """
        freqs = np.atleast_1d(np.asarray(frequencies, dtype=float))
        signs = np.where(freqs < 0.0, -1.0, 1.0)
        g_start = np.abs(freqs)
        if f0 is None:
            f0 = 0.5 * (g_start.min() + g_start.max())
        span = g_start.max() - g_start.min() + abs(splitting)
        if span > 0.8 * bandwidth:
            raise ValueError("the lines (span %.0f kHz) do not fit into the band width (%.0f kHz)"
                             % (span * 1.0e-3, bandwidth * 1.0e-3))
        if 0.5 * bandwidth >= 0.3 * self.fs1:
            raise ValueError("band width too large for fs1")

        f0 = self.snap_frequency(f0)
        zi, zq = self.baseband(f0)
        if add_lines is not None and len(add_lines) > 0:
            ai, aq = self.line_baseband(add_lines, f0)
            zi = zi + ai
            zq = zq + aq
        t = self.t_fit

        # stage 2 filter (applied to data and model)
        transition = 0.25 * bandwidth
        num_taps = int(np.ceil(4.0 * self.fs1 / transition)) | 1
        h2 = signal.firwin(num_taps, 0.5 * bandwidth + 0.5 * transition, fs=self.fs1)

        # cosine taper at the edges of the window (data and model): the abrupt
        # start/end of strong lines outside the band would otherwise leak into it
        taper = np.ones(len(t))
        num_taper = int(round(edge_taper * self.fs1))
        if 0 < num_taper < len(t) // 4:
            ramp = 0.5 - 0.5 * np.cos(np.pi * (np.arange(num_taper) + 0.5) / num_taper)
            taper[:num_taper] = ramp
            taper[-num_taper:] = ramp[::-1]
        step = max(1, int(self.fs1 // (bandwidth + 2.0 * transition)))

        # The filtered and decimated noise is correlated (and weaker at the
        # edges of the window); its covariance (for white noise of unit
        # variance before the filter) is A A^T with the convolution/decimation
        # matrix A. The fit itself is an ordinary least squares fit of the
        # filtered data (whitening would undo the filter and give the
        # suppressed neighbours their full weight again); the correlation is
        # taken into account in the covariance of the parameters.
        n_in = len(t)
        out_idx = np.arange(0, n_in + num_taps - 1, step)
        k = out_idx[:, None] - np.arange(n_in)[None, :]
        conv_matrix = np.where((k >= 0) & (k < num_taps), h2[np.clip(k, 0, num_taps - 1)], 0.0)
        conv_matrix *= taper[None, :]
        noise_cov = conv_matrix @ conv_matrix.T

        def filt(x):
            # taper, convolution with h2 ('full') and decimation in one step
            # (real matrix: real and imaginary part separately, no complex copy)
            return conv_matrix @ x.real + 1j * (conv_matrix @ x.imag)

        data = np.concatenate([filt(zi), filt(zq)])
        # normalize the data (the tolerances of the optimizer are absolute)
        scale = float(np.sqrt(np.mean(np.abs(data) ** 2)))
        if scale == 0.0:
            scale = 1.0
        data = data / scale
        num_lines = len(freqs)

        if beta is not None:
            tau2, vary_tau2 = 0.0, False
        else:
            vary_beta = False
        pscale = dict(_SCALE)
        pscale.update(scales or {})

        # nonlinear parameters (scaled) with bounds that keep the lines in the band
        names = []
        start = []
        lower = []
        upper = []
        for idx in range(num_lines):
            if vary_frequency:
                names.append(('frequency', idx))
                start.append(0.0)
                lower.append(-0.25 * bandwidth / pscale['frequency'])
                upper.append(0.25 * bandwidth / pscale['frequency'])
        bounds = {'splitting': (0.0, 0.6 * bandwidth), 'tau': (0.0, np.inf), 'tau2': (-np.inf, np.inf),
                  'beta': (0.1, 3.0)}
        bounds.update(limits or {})
        for name, value, vary in (('splitting', splitting, vary_splitting),
                                  ('tau', tau, vary_tau), ('tau2', tau2, vary_tau2),
                                  ('beta', beta, vary_beta)):
            if vary:
                lo, hi = bounds[name]
                names.append((name, None))
                start.append(np.clip(value, lo, hi) / pscale[name])
                lower.append(lo / pscale[name])
                upper.append(hi / pscale[name])

        def unpack(x):
            g = g_start.copy()
            values = {'splitting': splitting, 'tau': tau, 'tau2': tau2, 'beta': beta}
            for (name, idx), value in zip(names, x):
                if name == 'frequency':
                    g[idx] = g_start[idx] + value * pscale['frequency']
                else:
                    values[name] = value * pscale[name]
            return g, values['splitting'], values['tau'], values['tau2'], values['beta']

        # filtered basis functions, cached (the numerical derivatives change
        # only some of them)
        cache = {}
        envelopes = {}

        def column(fk, tau_, tau2_, beta_):
            key = (abs(fk), tau_, tau2_, beta_)
            col = cache.get(key)
            if col is None:
                env = envelopes.get((tau_, tau2_, beta_))
                if env is None:
                    if envelope is None:
                        env = fit_fid.envelope(t, tau_, tau2_, beta_)
                    else:
                        env = np.asarray(envelope(t, tau_, tau2_), dtype=float)
                    envelopes[(tau_, tau2_, beta_)] = env
                col = filt(env * np.exp(2j * np.pi * (abs(fk) - f0) * t))
                cache[key] = col
            return col

        def basis(x):
            g, split, tau_, tau2_, beta_ = unpack(x)
            cols = []
            for idx in range(num_lines):
                f = signs[idx] * g[idx]
                for fk in (f - 0.5 * split, f + 0.5 * split):
                    cols.append(column(fk, tau_, tau2_, beta_))
            if len(cache) > 400:
                cache.clear()
            return np.array(cols).T

        n = data.shape[0] // 2

        rhs = np.stack([data[:n], data[n:]], axis=1)

        def solve(x):
            b = basis(x)
            c = np.linalg.lstsq(b, rhs, rcond=None)[0]
            return b, c[:, 0], c[:, 1]

        def residual(x):
            b, ci, cq = solve(x)
            r = np.concatenate([data[:n] - b @ ci, data[n:] - b @ cq])
            return np.concatenate([r.real, r.imag])

        if len(start) > 0:
            res = least_squares(residual, np.array(start, dtype=float), method='trf',
                                bounds=(lower, upper), x_scale='jac',
                                xtol=1.0e-10, ftol=1.0e-10, gtol=1.0e-10)
            x_opt = res.x
            success, nfev, message = res.success, res.nfev, res.message
        else:
            x_opt = np.zeros(0)
            success, nfev, message = True, 1, 'linear parameters only'

        b, ci, cq = solve(x_opt)
        r = np.concatenate([data[:n] - b @ ci, data[n:] - b @ cq])
        r_real = np.concatenate([r.real, r.imag])

        # full Jacobian (nonlinear parameters numerically, linear ones analytically)
        num_c = b.shape[1]
        jac_cols = []
        for j in range(len(x_opt)):
            hstep = 1.0e-6 * max(1.0, abs(x_opt[j]))
            xp = x_opt.copy()
            xp[j] += hstep
            xm = x_opt.copy()
            xm[j] -= hstep
            bp, bm = basis(xp), basis(xm)
            d = np.concatenate([-(bp - bm) @ ci, -(bp - bm) @ cq]) / (2.0 * hstep)
            jac_cols.append(np.concatenate([d.real, d.imag]))
        zeros = np.zeros_like(b)
        for channel in (0, 1):
            for k in range(num_c):
                for factor in (1.0, 1.0j):
                    col = factor * b[:, k]
                    d = -np.concatenate([col, zeros[:, k]] if channel == 0 else [zeros[:, k], col])
                    jac_cols.append(np.concatenate([d.real, d.imag]))
        jac = np.array(jac_cols).T
        cov = _sandwich_covariance(jac, r_real, noise_cov)
        num_nl = len(x_opt)
        cov_nl = cov[:num_nl, :num_nl]
        # back to the units of the data (linear parameters scale with the data)
        par_scale = np.concatenate([np.ones(num_nl), np.full(jac.shape[1] - num_nl, scale)])
        cov = cov * np.outer(par_scale, par_scale)
        ci, cq, r, r_real, data = ci * scale, cq * scale, r * scale, r_real * scale, data * scale
        cov_c = cov[num_nl:, num_nl:]

        g, split, tau_, tau2_, beta_ = unpack(x_opt)
        unc_nl = {}
        for j, (name, idx) in enumerate(names):
            unc_nl[(name, idx)] = float(np.sqrt(abs(cov_nl[j, j]))) * pscale[name]

        lines = []
        for idx in range(num_lines):
            f = signs[idx] * g[idx]
            params = {'frequency': f, 'splitting': split, 'tau': tau_, 'tau2': tau2_}
            unc = {'frequency': unc_nl.get(('frequency', idx), 0.0),
                   'splitting': unc_nl.get(('splitting', None), 0.0),
                   'tau': unc_nl.get(('tau', None), 0.0),
                   'tau2': unc_nl.get(('tau2', None), 0.0)}
            for channel, coeffs, label in ((0, ci, 'i'), (1, cq, 'q')):
                for comp in (0, 1):
                    k = 2 * idx + comp
                    fk = f - 0.5 * split if comp == 0 else f + 0.5 * split
                    # index of Re(c) in the covariance of the linear parameters
                    pos = 2 * (channel * num_c + k)
                    amp, dt, s_amp, s_dt = _coefficient_to_amplitude_phase(
                        coeffs[k], fk, cov_c[pos:pos + 2, pos:pos + 2])
                    params['amplitude_%s_peak%d' % (label, comp + 1)] = amp
                    params['dt_%s_peak%d' % (label, comp + 1)] = dt
                    unc['amplitude_%s_peak%d' % (label, comp + 1)] = s_amp
                    unc['dt_%s_peak%d' % (label, comp + 1)] = s_dt
            extra, extra_unc = [], []
            if beta_ is not None:
                params['beta'] = beta_
                unc['beta'] = unc_nl.get(('beta', None), 0.0)
                extra, extra_unc = [beta_], [unc['beta']]
            lines.append(SimpleNamespace(
                values=[params[name] for name in LINE_PARAMETER_NAMES] + extra,
                uncertainties=[unc[name] for name in LINE_PARAMETER_NAMES] + extra_unc,
                params=params, unc=unc))

        dof = len(r_real) - jac.shape[1]
        return SimpleNamespace(
            lines=lines, success=success, nfev=nfev, message=message,
            residual_variance=float((r_real ** 2).sum() / max(dof, 1)),
            num_points=len(r_real), num_params=jac.shape[1],
            residual=r, data=data, f0=f0, bandwidth=bandwidth, covariance=cov)


def _sandwich_covariance(jac, residual, noise_cov):
    """
    Covariance of least squares parameters for correlated noise:

        cov = sigma^2 (J^T J)^-1 J^T S J (J^T J)^-1

    S is the noise covariance of one block (the residual consists of 4
    independent blocks with the same covariance: Re I, Re Q, Im I, Im Q),
    sigma^2 = RSS / tr((1 - H) S) with the hat matrix H.
    """
    num_points, num_params = jac.shape
    if num_params == 0:
        return np.zeros((0, 0))
    norm = np.linalg.norm(jac, axis=0)
    norm[norm == 0] = 1.0
    js = jac / norm
    try:
        jtj_inv = np.linalg.inv(js.T @ js)
    except np.linalg.LinAlgError:
        jtj_inv = np.linalg.pinv(js.T @ js)
    n = noise_cov.shape[0]
    blocks = num_points // n
    s_js = np.concatenate([noise_cov @ js[b * n:(b + 1) * n] for b in range(blocks)])
    meat = js.T @ s_js
    trace_s = blocks * np.trace(noise_cov)
    dof_eff = trace_s - np.trace(jtj_inv @ meat)
    sigma_sq = (residual ** 2).sum() / max(dof_eff, 1.0e-300)
    cov_s = jtj_inv @ meat @ jtj_inv * sigma_sq
    return cov_s / np.outer(norm, norm)


def _amplitude_phase_to_coefficient(amp, dt, fk):
    """Inverse of _coefficient_to_amplitude_phase (without uncertainties)."""
    if fk >= 0:
        return amp * np.exp(2j * np.pi * dt) / 2j
    return -amp * np.exp(-2j * np.pi * dt) / 2j


def _coefficient_to_amplitude_phase(c, fk, cov):
    """
    Converts the complex coefficient c of a component at the signed frequency
    fk (baseband model c exp(2 pi i (|fk| - f0) t)) to the amplitude A and
    phase dt of A sin(2 pi (fk t + dt)), with uncertainties.

    sin(x) = (exp(ix) - exp(-ix)) / 2i, the component at +|fk| is
    A exp(2 pi i dt) / 2i (fk > 0) or -A exp(-2 pi i dt) / 2i (fk < 0).
    """
    w = 2j * c if fk >= 0 else -2j * c
    amp = abs(w)
    phase = np.angle(w) / (2.0 * np.pi)
    dt = phase if fk >= 0 else -phase
    # uncertainties: |c| and arg(c) from the 2x2 covariance of (Re c, Im c)
    if abs(c) > 0:
        u = np.array([c.real, c.imag]) / abs(c)
        v = np.array([-c.imag, c.real]) / abs(c)
        s_abs = np.sqrt(abs(u @ cov @ u))
        s_arg = np.sqrt(abs(v @ cov @ v)) / abs(c)
    else:
        s_abs, s_arg = np.inf, np.inf
    return amp, dt, 2.0 * s_abs, s_arg / (2.0 * np.pi)
