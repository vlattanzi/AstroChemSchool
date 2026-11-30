#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
Automated line fitting of chirped-pulse FID signals (I and Q channel).

Every transition consists of two Doppler components (molecular jet parallel to
the radiation, reflected by a mirror) with a splitting and a decay that are
nearly the same for the whole spectrum. The procedure is:

1. global parameters: the strongest isolated lines are fitted with free
   splitting and decay; the splitting is described by a linear function of
   the frequency (robust fit), the decay by the median.
2. detection: a doublet matched filter on the residual. I and Q are weighted
   with the decay envelope, the power spectra of both channels are added and
   the statistic is the sum of the power at f - s/2 and f + s/2, relative to
   the local noise level.
3. the candidates are grouped into clusters and fitted narrow-band
   (fid_narrowband) with fixed splitting and decay; lines that have been
   found before and lie in the same band are refitted together with them
   (blends). Lines whose amplitudes are not significant are discarded.
4. the accepted lines are subtracted and steps 2 - 4 are repeated until no
   candidates are left (or the maximum number of iterations/lines is reached).
5. the sideband (sign of the IF) of each line is determined from the upper
   and lower sideband signals u, l = I +- H(Q).

The result contains the lines with the 12 parameters of fit_fid (see
fit_fid.LINE_PARAMETER_NAMES) and their uncertainties.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import logging

import numpy as np
from scipy import fft as sp_fft
from scipy import signal

from pyLabSpec.Fit import fit_fid
from pyLabSpec.Fit.fid_narrowband import NarrowbandFitter

log = logging.getLogger(__name__)

AMPLITUDE_INDICES = (4, 5, 8, 9)  # amplitude_i_peak1/2, amplitude_q_peak1/2


class AutofitCancelled(Exception):
    pass


def default_settings(**kwds):
    """
    Settings of the automated fit (all frequencies in Hz).

    freq_min, freq_max      range of |IF|
    bandwidth               band width of the narrow-band fits
    detection_threshold     doublet statistic relative to the local median
                            (noise: chi^2 with 8 degrees of freedom; 6 gives
                            ~0.2 false candidates over 5 GHz)
    min_significance        minimum significance of the fitted amplitudes
                            sqrt(sum (A / sigma_A)^2)
    max_iterations          maximum number of detection/fit cycles
    max_lines               maximum number of lines
    lines_per_iteration     maximum number of new candidates per cycle
    splitting, tau, tau2    start values (global parameters)
    estimate_global         determine splitting and decay from the strongest lines
    num_global_lines        number of lines used for that
    vary_tau2               use tau2 (determined globally) or tau2 = 0
    envelope                'quadratic': exp(-tau t - tau2 t^2) (tau2 see vary_tau2),
                            'stretched': exp(-(tau t)^beta) with a global beta
    beta                    start value of beta (estimated with the global
                            parameters, if estimate_global)
    refit_neighbours        refit lines found before that blend with new candidates
    blend_distance          ... closer than blend_distance * splitting
    sideband_from_splitting determine the sideband of strong lines from their
                            Doppler splitting (see sideband_from_splitting);
                            requires lo_frequency [Hz]
    sideband_min_significance, sideband_threshold   see sideband_from_splitting
    min_new_fraction        stop if an iteration adds fewer new lines (relative)
    num_threads             threads for the cluster fits (0: number of CPUs)
    refine_significance     clusters whose strongest new line is more
                            significant are also fitted as one line with its
                            own splitting and decay (broad lines, spurs); the
                            model with the lower BIC is taken (0: off)
    """
    settings = dict(freq_min=50.0e6, freq_max=4950.0e6, bandwidth=1.0e6,
                    detection_threshold=6.0, min_significance=6.0,
                    max_iterations=8, max_lines=2000, lines_per_iteration=400,
                    splitting=170.0e3, tau=1.0e5, tau2=0.0,
                    estimate_global=True, num_global_lines=20, vary_tau2=False,
                    refit_neighbours=True, noise_block=10.0e6, refine_significance=40.0,
                    min_new_fraction=0.01, num_threads=1, blend_distance=2.5,
                    envelope='quadratic', beta=0.6,
                    sideband_from_splitting=False, lo_frequency=None,
                    sideband_min_significance=15.0, sideband_threshold=3.0)
    for key, value in kwds.items():
        if key not in settings:
            raise KeyError("unknown setting %s" % key)
        settings[key] = value
    return settings


class GlobalParameters(object):
    """Splitting (linear in |f|) and decay common to all lines."""

    def __init__(self, splitting, tau, tau2=0.0, slope=0.0, f_ref=0.0, beta=None):
        self.splitting0 = float(splitting)
        self.slope = float(slope)
        self.f_ref = float(f_ref)
        self.tau = float(tau)
        self.tau2 = float(tau2)
        self.beta = None if beta is None else float(beta)  # stretched exponential (tau2 = 0)

    def splitting(self, freq):
        return self.splitting0 + self.slope * (abs(freq) - self.f_ref)

    def __repr__(self):
        shape = "tau2=%.4g" % self.tau2 if self.beta is None else "beta=%.3f" % self.beta
        return ("GlobalParameters(splitting=%.1f Hz + %.3g * (|f| - %.4g Hz), tau=%.4g, %s)"
                % (self.splitting0, self.slope, self.f_ref, self.tau, shape))


# ----------------------------------------------------------------------
# detection
# ----------------------------------------------------------------------
def doublet_statistic(t, i, q, tstart, tstop, glob, oversampling=2, noise_block=10.0e6):
    """
    Doublet matched filter.

    :returns: (freqs, ratio) - frequency grid (>= 0) and the statistic relative
              to the local median
    """
    dt = (t[-1] - t[0]) / (len(t) - 1)
    inside = (t >= tstart) & (t <= tstop)
    env = np.where(inside, fit_fid.envelope(t, glob.tau, glob.tau2, glob.beta), 0.0)
    n_fft = sp_fft.next_fast_len(oversampling * len(t))
    power = (np.abs(sp_fft.rfft(i * env, n_fft)) ** 2 + np.abs(sp_fft.rfft(q * env, n_fft)) ** 2)
    freqs = sp_fft.rfftfreq(n_fft, dt)
    df = freqs[1] - freqs[0]
    half = 0.5 * glob.splitting(freqs) / df  # half splitting in bins (frequency dependent)
    index = np.arange(len(freqs), dtype=float)
    stat = np.interp(index - half, index, power) + np.interp(index + half, index, power)

    # local noise level: median in blocks
    block = max(16, int(noise_block / df))
    num_blocks = max(1, len(stat) // block)
    centers = []
    medians = []
    for b in range(num_blocks):
        chunk = stat[b * block:(b + 1) * block]
        centers.append((b + 0.5) * block)
        medians.append(np.median(chunk))
    baseline = np.interp(index, centers, medians)
    baseline[baseline <= 0] = np.inf
    return freqs, stat / baseline


def find_candidates(freqs, ratio, threshold, radius, freq_min, freq_max, exclude=(), exclude_radius=0.0):
    """
    Local maxima of the statistic above the threshold (strongest first);
    within 'radius' only the strongest maximum is kept, maxima closer than
    exclude_radius to the frequencies in 'exclude' are dropped.
    """
    df = freqs[1] - freqs[0]
    peaks, _ = signal.find_peaks(ratio, height=threshold, distance=max(1, int(radius / df)))
    peaks = peaks[(freqs[peaks] >= freq_min) & (freqs[peaks] <= freq_max)]
    peaks = peaks[np.argsort(-ratio[peaks])]
    exclude = np.sort(np.abs(np.asarray(list(exclude), dtype=float)))
    candidates = []
    for p in peaks:
        f = freqs[p]
        if len(exclude) > 0:
            k = np.searchsorted(exclude, f)
            near = [exclude[j] for j in (k - 1, k) if 0 <= j < len(exclude)]
            if any(abs(f - e) < exclude_radius for e in near):
                continue
        if any(abs(f - c[0]) < radius for c in candidates):
            continue
        candidates.append((f, ratio[p]))
    return candidates


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def significance(line):
    """sqrt(sum (A / sigma_A)^2) of the four amplitudes of a fitted line."""
    total = 0.0
    for k in AMPLITUDE_INDICES:
        unc = line.uncertainties[k]
        if unc > 0 and np.isfinite(unc):
            total += (line.values[k] / unc) ** 2
    return float(np.sqrt(total))


def clusters_of(freqs, max_span):
    """Groups sorted frequencies into clusters with a span <= max_span."""
    groups = []
    for f in sorted(freqs):
        if groups and f - groups[-1][0] <= max_span:
            groups[-1].append(f)
        else:
            groups.append([f])
    return groups


def sidebands(t, i, q, tstart, tstop, lines):
    """
    +1 (upper sideband, u = I + H(Q)) or -1 (lower sideband, l = I - H(Q))
    for each line, from the matched-filter power of u and l at the line.
    """
    if len(lines) == 0:
        return []
    dt = (t[-1] - t[0]) / (len(t) - 1)
    inside = (t >= tstart) & (t <= tstop)
    h = np.imag(signal.hilbert(q))
    n_fft = sp_fft.next_fast_len(2 * len(t))
    freqs = sp_fft.rfftfreq(n_fft, dt)
    result = []
    def shape_key(p):
        beta = p[12] if len(p) > 12 and p[12] is not None else None
        return (round(p[2], -2), None if beta is None else round(beta, 2))
    spectra = {}
    for key in sorted(set(shape_key(p) for p in lines), key=str):
        env = np.where(inside, fit_fid.envelope(t, key[0], 0.0, key[1]), 0.0)
        spectra[key] = (np.abs(sp_fft.rfft((i + h) * env, n_fft)) ** 2,
                        np.abs(sp_fft.rfft((i - h) * env, n_fft)) ** 2)
    for p in lines:
        pu, pl = spectra[shape_key(p)]
        fk = [abs(p[0]) - 0.5 * p[1], abs(p[0]) + 0.5 * p[1]]
        su = np.interp(fk, freqs, pu).sum()
        sl = np.interp(fk, freqs, pl).sum()
        result.append(1 if su >= sl else -1)
    return result


def sideband_from_splitting(fitter, lines, lo_frequency, min_significance=15.0, threshold=3.0,
                            bandwidth=1.0e6, max_iterations=20):
    """
    Sideband of strong lines from the Doppler splitting.

    The splitting is proportional to the transition frequency,
    s = kappa * nu with kappa = 2 v / c and nu = LO + |IF| (upper) or
    LO - |IF| (lower sideband). The lines with a significance above
    min_significance are refitted with free splitting and decay (the line is
    added back to the residual of the fitter); kappa and the sidebands are
    then determined alternately (starting with all lines in the lower
    sideband), the scatter of the splittings is the fit uncertainty and a
    common intrinsic scatter (robust estimate). A sideband is assigned if
    |z_other| - |z_chosen| > threshold.

    Sets line.sideband_splitting (+1, -1 or 0 = undecided), line.sideband_z
    (|z_other| - |z_chosen|) and line.splitting_free (fitted splitting,
    uncertainty) for every line.

    :returns: kappa (None if there are too few lines)
    """
    strong = []
    for line in lines:
        line.sideband_splitting = 0
        line.sideband_z = 0.0
        line.splitting_free = None
        if line.significance < min_significance:
            continue
        f = line.values[0]
        try:
            beta = line.values[12] if len(line.values) > 12 else None
            res = fitter.fit([f], line.values[1], line.values[2], line.values[3],
                             vary_splitting=True, vary_tau=True, vary_tau2=False,
                             bandwidth=bandwidth, add_lines=[line.values], beta=beta)
        except ValueError:
            continue
        fitted = res.lines[0]
        if not (0.0 < fitted.uncertainties[1] < np.inf):
            continue
        line.splitting_free = (fitted.values[1], fitted.uncertainties[1])
        strong.append(line)
    if len(strong) < 5:
        return None

    freq = np.array([abs(line.values[0]) for line in strong])
    split = np.array([line.splitting_free[0] for line in strong])
    unc = np.array([line.splitting_free[1] for line in strong])
    sign = -np.ones(len(strong))
    for _ in range(max_iterations):
        kappa = float(np.median(split / (lo_frequency + sign * freq)))
        dev = split - kappa * (lo_frequency + sign * freq)
        intrinsic = 1.4826 * np.median(np.abs(dev))
        total = np.sqrt(unc ** 2 + intrinsic ** 2)
        z_upper = (split - kappa * (lo_frequency + freq)) / total
        z_lower = (split - kappa * (lo_frequency - freq)) / total
        new_sign = np.where(np.abs(z_upper) < np.abs(z_lower), 1.0, -1.0)
        if np.array_equal(new_sign, sign):
            break
        sign = new_sign
    evidence = np.abs(np.abs(z_upper) - np.abs(z_lower))
    for line, sgn, z in zip(strong, sign, evidence):
        line.sideband_z = float(z)
        line.sideband_splitting = int(sgn) if z > threshold else 0
    log.info("sidebands from the splitting: kappa %.4e (v = %.0f m/s), %d of %d strong lines decided",
             kappa, 0.5 * kappa * 299792458.0, sum(1 for line in strong if line.sideband_splitting), len(strong))
    return kappa


def _with_sign(values, sign):
    """Line parameters with the sign of the IF changed (same signal)."""
    values = list(values)
    if (values[0] >= 0) == (sign > 0):
        return values
    # sin(2 pi (-f t + d)) = sin(2 pi (f t + 0.5 - d)); the components swap
    values[0] = -values[0]
    for a1, a2, d1, d2 in ((4, 5, 6, 7), (8, 9, 10, 11)):
        values[a1], values[a2] = values[a2], values[a1]
        values[d1], values[d2] = (0.5 - values[d2]) % 1.0, (0.5 - values[d1]) % 1.0
    return values


def _swap_uncertainties(unc, swapped):
    unc = list(unc)
    if swapped:
        for a1, a2, d1, d2 in ((4, 5, 6, 7), (8, 9, 10, 11)):
            unc[a1], unc[a2] = unc[a2], unc[a1]
            unc[d1], unc[d2] = unc[d2], unc[d1]
    return unc


# ----------------------------------------------------------------------
# global parameters
# ----------------------------------------------------------------------
def estimate_global_parameters(fitter, candidates, settings, glob):
    """
    Fits the strongest isolated candidates with free splitting and decay.

    :returns: (GlobalParameters, list of fitted lines)
    """
    bw = settings['bandwidth']
    s0 = glob.splitting0
    freqs = np.array([c[0] for c in candidates])
    ratios = np.array([c[1] for c in candidates])
    # strongest candidates without a comparably strong neighbour in the band
    # (candidates closer than 1.5 splittings may be the own components if
    # the start value of the splitting is poor)
    selected = []
    for f, r in sorted(candidates, key=lambda c: -c[1]):
        if any(abs(f - g) < bw for g in selected):
            continue
        d = np.abs(freqs - f)
        if np.any((d > 1.5 * s0) & (d < 0.5 * bw) & (ratios > 0.5 * r)):
            continue
        selected.append(f)
        if len(selected) >= settings['num_global_lines']:
            break
    fitted = []
    for f in selected:
        best = None
        for factor in (1.0, 0.6, 1.6):  # several start values of the splitting
            try:
                res = fitter.fit([f], factor * glob.splitting(f), glob.tau,
                                 glob.tau2 if settings['vary_tau2'] else 0.0,
                                 vary_tau2=settings['vary_tau2'], bandwidth=bw,
                                 beta=glob.beta, vary_beta=glob.beta is not None)
            except ValueError:
                continue
            rss = float(np.sum(np.abs(res.residual) ** 2))
            if best is None or rss < best[0]:
                best = (rss, res.lines[0])
        if best is not None and significance(best[1]) > 10.0:
            fitted.append(best[1])
    if len(fitted) == 0:
        log.warning("no lines to determine the global parameters, the start values are used")
        return glob, fitted

    f = np.abs([line.values[0] for line in fitted])
    split = np.array([line.values[1] for line in fitted])
    tau = np.array([line.values[2] for line in fitted])
    tau2 = np.array([line.values[3] for line in fitted])
    beta = np.array([line.values[12] if len(line.values) > 12 else np.nan for line in fitted])

    # robust selection: lines whose splitting and decay are close to the median
    def mad_mask(x, k=3.0):
        med = np.median(x)
        mad = 1.4826 * np.median(np.abs(x - med))
        return np.abs(x - med) <= k * max(mad, 1.0e-12 * abs(med) + 1.0e-300)
    good = mad_mask(split) & mad_mask(tau)
    if glob.beta is not None:
        good &= mad_mask(beta)
    f, split, tau, tau2, beta = f[good], split[good], tau[good], tau2[good], beta[good]

    f_ref = float(np.median(f))
    slope = 0.0
    if len(f) >= 5 and np.ptp(f) > 0:
        coef, cov = np.polyfit(f - f_ref, split, 1, cov=True)
        if abs(coef[0]) > 2.0 * np.sqrt(abs(cov[0, 0])):
            slope = float(coef[0])
    splitting0 = float(np.median(split - slope * (f - f_ref)))
    if glob.beta is None:
        new = GlobalParameters(splitting0, float(np.median(tau)),
                               float(np.median(tau2)) if settings['vary_tau2'] else 0.0, slope, f_ref)
    else:
        new = GlobalParameters(splitting0, float(np.median(tau)), 0.0, slope, f_ref,
                               beta=float(np.median(beta)))
    log.info("global parameters from %d lines: %s", len(f), new)
    return new, fitted


# ----------------------------------------------------------------------
# automated fit
# ----------------------------------------------------------------------
def autofit(t, i, q, tstart, tstop, settings=None, known_lines=None, progress=None):
    """
    Automated fit of all lines.

    :param t, i, q: time axis and I/Q signals
    :param tstart, tstop: time window [s]
    :param settings: see default_settings
    :param known_lines: lines (12 parameters) that are subtracted from the
                        data and kept (e.g. the lines of the line table)
    :param progress: callable(fraction, message); if it returns False the
                     fit is stopped (the lines found so far are returned)
    :returns: namespace with 'lines' (values, uncertainties, significance,
              detection), 'global_parameters', 'iterations', 'cancelled'
    """
    if settings is None:
        settings = default_settings()
    t = np.asarray(t, dtype=float)
    known = [] if known_lines is None else [list(map(float, p)) for p in known_lines]
    i_res = np.asarray(i, dtype=float).copy()
    q_res = np.asarray(q, dtype=float).copy()
    if len(known) > 0:
        ki, kq = fit_fid.simulate_lines_iq(t, known)
        i_res -= ki
        q_res -= kq

    cancelled = False

    def report(fraction, message):
        nonlocal cancelled
        log.info(message)
        if progress is not None and progress(fraction, message) is False:
            cancelled = True
            raise AutofitCancelled()

    bw = settings['bandwidth']
    if settings['envelope'] == 'stretched':
        glob = GlobalParameters(settings['splitting'], settings['tau'], 0.0, beta=settings['beta'])
    elif settings['envelope'] == 'quadratic':
        glob = GlobalParameters(settings['splitting'], settings['tau'], settings['tau2'])
    else:
        raise ValueError("unknown envelope %s" % settings['envelope'])
    fitter = NarrowbandFitter(t, i_res, q_res, tstart, tstop)
    accepted = {}  # id -> SimpleNamespace(values, uncertainties, significance, detection)
    rejected = []  # candidates that were not significant (not tried again)
    subtracted = {}  # id -> parameters subtracted from the residual
    next_id = 0
    iteration = 0

    try:
        report(0.0, "detection")
        freqs, ratio = doublet_statistic(t, fitter.i, fitter.q, tstart, tstop, glob,
                                         noise_block=settings['noise_block'])
        candidates = find_candidates(freqs, ratio, settings['detection_threshold'], 1.1 * glob.splitting0,
                                     settings['freq_min'], settings['freq_max'],
                                     exclude=[p[0] for p in known], exclude_radius=0.5 * glob.splitting0)
        if settings['estimate_global']:
            # from the full band (independent of the range that is fitted),
            # twice: the detection depends on the start values
            nyquist = 0.5 / ((t[-1] - t[0]) / (len(t) - 1))
            for step in range(2):
                report(0.01 + 0.01 * step, "global parameters (pass %d)" % (step + 1))
                freqs, ratio = doublet_statistic(t, fitter.i, fitter.q, tstart, tstop, glob,
                                                 noise_block=settings['noise_block'])
                full = find_candidates(freqs, ratio, settings['detection_threshold'], 1.1 * glob.splitting0,
                                       20.0e6, nyquist - 20.0e6,
                                       exclude=[p[0] for p in known], exclude_radius=0.5 * glob.splitting0)
                if len(full) == 0:
                    break
                glob, _ = estimate_global_parameters(fitter, full, settings, glob)

        for iteration in range(1, settings['max_iterations'] + 1):
            if iteration > 1 or settings['estimate_global']:
                freqs, ratio = doublet_statistic(t, fitter.i, fitter.q, tstart, tstop, glob,
                                                 noise_block=settings['noise_block'])
            existing = ([p[0] for p in known] + [line.values[0] for line in accepted.values()]
                        + rejected)
            candidates = find_candidates(freqs, ratio, settings['detection_threshold'], 1.1 * glob.splitting0,
                                         settings['freq_min'], settings['freq_max'],
                                         exclude=existing, exclude_radius=0.5 * glob.splitting0)
            room = settings['max_lines'] - len(accepted)
            candidates = candidates[:max(0, min(room, settings['lines_per_iteration']))]
            if len(candidates) == 0:
                break
            detection = {f: r for f, r in candidates}

            # clusters of candidates (the band also holds the splitting)
            max_span = max(0.0, 0.5 * bw - glob.splitting0)
            groups = clusters_of([c[0] for c in candidates], max_span)
            num_new = 0
            num_before = len(accepted)
            # the clusters are fitted in parallel (numpy releases the GIL);
            # lines found before are used as they were at the start of the
            # iteration, the results are applied in the order of the clusters
            snapshot = dict(accepted)
            jobs = []
            for group in groups:
                center = 0.5 * (group[0] + group[-1])
                neighbours = []
                if settings['refit_neighbours']:
                    reach = 0.5 * bw - glob.splitting0 - 0.5 * (group[-1] - group[0])
                    blend = settings['blend_distance'] * glob.splitting0
                    neighbours = [k for k, line in snapshot.items()
                                  if not line.own_profile
                                  and abs(abs(line.values[0]) - center) < reach
                                  and min(abs(abs(line.values[0]) - f) for f in group) < blend]
                jobs.append((group, neighbours))

            def work(job):
                return _fit_group(fitter, job[0], job[1], subtracted, snapshot, glob, settings)

            results = []
            stop = False
            if settings['num_threads'] == 1:
                futures = None
            else:
                pool = ThreadPoolExecutor(max_workers=settings['num_threads'] or None)
                futures = [pool.submit(work, job) for job in jobs]
            try:
                for num, job in enumerate(jobs):
                    if num % 10 == 0:
                        try:
                            report(min(0.98, 0.05 + 0.9 * ((iteration - 1) + num / len(groups))
                                       / settings['max_iterations']),
                                   "iteration %d: cluster %d of %d (%d lines)"
                                   % (iteration, num + 1, len(groups), len(accepted) + num))
                        except AutofitCancelled:
                            stop = True  # the clusters fitted so far are kept
                            break
                    results.append(work(job) if futures is None else futures[num].result())
            finally:
                if futures is not None:
                    for future in futures:
                        future.cancel()
                    pool.shutdown(wait=True)

            for (group, _), result in zip(jobs, results):
                if result is None:
                    rejected.extend(group)
                    continue
                new_lines, updated, weak = result
                rejected.extend(weak)
                for k, line in updated.items():
                    accepted[k] = line
                for f_start, line in new_lines:
                    line.detection = detection.get(f_start, 0.0)
                    line.start_frequency = f_start
                    accepted[next_id] = line
                    next_id += 1
                    num_new += 1
            if stop:
                _remove_duplicates(accepted, 0.5 * glob.splitting0)
                raise AutofitCancelled()

            # lines one splitting apart share a Doppler component ('ghosts'):
            # keep the weaker one only if it improves the BIC
            for line in _remove_ghosts(fitter, accepted, subtracted, glob, settings):
                rejected.append(getattr(line, 'start_frequency', line.values[0]))

            # remove duplicates (two lines within half a splitting: keep the
            # more significant one); their candidates are not tried again
            for line in _remove_duplicates(accepted, 0.5 * glob.splitting0):
                rejected.append(getattr(line, 'start_frequency', line.values[0]))
            num_new = len(accepted) - num_before

            # new residual: only the lines that changed are simulated
            changed_new = [list(line.values) for k, line in accepted.items()
                           if subtracted.get(k) != list(line.values)]
            changed_old = [p for k, p in subtracted.items()
                           if k not in accepted or list(accepted[k].values) != p]
            if changed_new or changed_old:
                di, dq = fit_fid.simulate_lines_iq(t, changed_new) if changed_new else (0.0, 0.0)
                oi, oq = fit_fid.simulate_lines_iq(t, changed_old) if changed_old else (0.0, 0.0)
                fitter.set_data(fitter.i - di + oi, fitter.q - dq + oq)
            subtracted = {k: list(line.values) for k, line in accepted.items()}
            log.info("iteration %d: %d candidates, %d new lines, %d lines in total (%d simulated)",
                     iteration, len(candidates), num_new, len(accepted), len(changed_new) + len(changed_old))
            if (num_new == 0 or len(accepted) >= settings['max_lines']
                    or num_new < settings['min_new_fraction'] * len(accepted)):
                break
        report(0.99, "sidebands")
    except AutofitCancelled:
        cancelled = True

    lines = list(accepted.values())
    kappa = None
    if settings['sideband_from_splitting'] and settings['lo_frequency'] and not cancelled and lines:
        try:
            report(0.99, "sidebands from the Doppler splitting")
            kappa = sideband_from_splitting(fitter, lines, settings['lo_frequency'],
                                            settings['sideband_min_significance'],
                                            settings['sideband_threshold'], settings['bandwidth'])
        except AutofitCancelled:
            cancelled = True
    signs = sidebands(t, np.asarray(i, dtype=float), np.asarray(q, dtype=float), tstart, tstop,
                      [line.values for line in lines]) if not cancelled else [1] * len(lines)
    for line, sign in zip(lines, signs):
        if getattr(line, 'sideband_splitting', 0) != 0:
            sign = line.sideband_splitting
        swapped = (line.values[0] >= 0) != (sign > 0)
        line.values = _with_sign(line.values, sign)
        line.uncertainties = _swap_uncertainties(line.uncertainties, swapped)
        line.sideband = sign
    lines.sort(key=lambda line: abs(line.values[0]))
    if progress is not None and not cancelled:
        progress(1.0, "%d lines" % len(lines))
    return SimpleNamespace(lines=lines, global_parameters=glob, iterations=iteration,
                           cancelled=cancelled, residual_i=fitter.i, residual_q=fitter.q,
                           kappa=kappa)


def _fit_group(fitter, group, neighbours, subtracted, accepted, glob, settings):
    """
    Fits a cluster of candidates together with the neighbours (lines found
    before, subtracted from the residual). Candidates that are not
    significant are removed and the cluster is fitted again.

    :returns: ([(start frequency, line), ...], {neighbour id: line}, [rejected
              start frequencies]) or None (no significant line)
    """
    bw = settings['bandwidth']
    new = list(group)
    weak_candidates = []
    while True:
        starts = new + [accepted[k].values[0] for k in neighbours]
        f_center = 0.5 * (min(abs(f) for f in starts) + max(abs(f) for f in starts))
        add = [subtracted[k] for k in neighbours if k in subtracted]
        try:
            res = fitter.fit(starts, glob.splitting(f_center), glob.tau, glob.tau2,
                             vary_frequency=True, vary_splitting=False, vary_tau=False, vary_tau2=False,
                             bandwidth=bw, add_lines=add, beta=glob.beta)
        except ValueError:
            if len(new) > 1:
                # too wide: fit the candidates one by one without neighbours
                out = ([], {}, list(weak_candidates))
                for f in new:
                    r = _fit_group(fitter, [f], [], subtracted, accepted, glob, settings)
                    if r is not None:
                        out[0].extend(r[0])
                        out[2].extend(r[2])
                    else:
                        out[2].append(f)
                return out
            return None
        lines = res.lines
        for line in lines:
            line.significance = significance(line)
        weak = [k for k, line in enumerate(lines[:len(new)])
                if line.significance < settings['min_significance']]
        if len(weak) == 0:
            break
        weak_candidates.extend(f for k, f in enumerate(new) if k in weak)
        new = [f for k, f in enumerate(new) if k not in weak]
        if len(new) == 0:
            return None
    for line in lines:
        line.own_profile = False

    # strong line: alternatively one line with its own splitting and decay
    # (broad lines would otherwise be described by several narrow ones)
    k_max = int(np.argmax([line.significance for line in lines[:len(new)]]))
    if 0 < settings['refine_significance'] <= lines[k_max].significance:
        alternative = _fit_own_profile(fitter, lines[k_max].values[0], res, glob, settings)
        if alternative is not None:
            return [(new[k_max], alternative)], {}, weak_candidates + [f for k, f in enumerate(new) if k != k_max]

    new_lines = []
    for f, line in zip(new, lines[:len(new)]):
        line.detection = 0.0
        new_lines.append((f, line))
    updated = {}
    for k, line in zip(neighbours, lines[len(new):]):
        line.detection = getattr(accepted[k], 'detection', 0.0)
        updated[k] = line
    return new_lines, updated, weak_candidates


def _bic(res, num_params):
    """BIC with the effective number of independent points of the filtered data."""
    rss = float(np.sum(np.abs(res.residual) ** 2))
    n_eff = res.num_points / 1.5  # the decimated data are slightly oversampled
    return n_eff * np.log(rss / n_eff) + num_params * np.log(n_eff)


def _fit_own_profile(fitter, freq, res_cluster, glob, settings):
    """
    Fits one line with free splitting and decay in the band of the cluster
    fit (the neighbours stay subtracted). Returns the line if its BIC is lower
    than the one of the cluster fit, otherwise None.
    """
    try:
        res = fitter.fit([freq], glob.splitting(freq), glob.tau, glob.tau2,
                         vary_splitting=True, vary_tau=True, beta=glob.beta,
                         vary_tau2=settings['vary_tau2'] and glob.beta is None,
                         bandwidth=settings['bandwidth'], f0=res_cluster.f0)
    except ValueError:
        return None
    k_own = 9 + 2 + (1 if settings['vary_tau2'] and glob.beta is None else 0)
    k_cluster = 9 * len(res_cluster.lines)
    if _bic(res, k_own) >= _bic(res_cluster, k_cluster):
        return None
    line = res.lines[0]
    line.significance = significance(line)
    line.own_profile = True
    line.detection = 0.0
    return line


def _remove_ghosts(fitter, accepted, subtracted, glob, settings):
    """
    Pairs of lines whose distance is about one splitting share one Doppler
    component; such a pair is also fitted with the stronger line only and the
    weaker one is removed if the single line has the lower BIC (or if the
    weaker line is not significant anymore).

    :returns: removed lines
    """
    removed = []
    keys = sorted(accepted, key=lambda k: abs(accepted[k].values[0]))
    gone = set()
    for a, b in zip(keys[:-1], keys[1:]):
        if a in gone or b in gone:
            continue
        la, lb = accepted[a], accepted[b]
        if la.own_profile or lb.own_profile:
            continue
        split = glob.splitting(la.values[0])
        if abs(abs(abs(lb.values[0]) - abs(la.values[0])) - split) > 0.2 * split:
            continue
        strong, weak = (a, b) if la.significance >= lb.significance else (b, a)
        add = [subtracted[k] for k in (a, b) if k in subtracted]
        f_center = 0.5 * (abs(la.values[0]) + abs(lb.values[0]))
        try:
            f0 = fitter.snap_frequency(f_center)
            pair = fitter.fit([accepted[strong].values[0], accepted[weak].values[0]], split, glob.tau, glob.tau2,
                              vary_splitting=False, vary_tau=False, vary_tau2=False,
                              bandwidth=settings['bandwidth'], f0=f0, add_lines=add, beta=glob.beta)
            single = fitter.fit([accepted[strong].values[0]], split, glob.tau, glob.tau2,
                                vary_splitting=False, vary_tau=False, vary_tau2=False,
                                bandwidth=settings['bandwidth'], f0=f0, add_lines=add, beta=glob.beta)
        except ValueError:
            continue
        weak_sig = significance(pair.lines[1])
        if weak_sig >= settings['min_significance'] and _bic(pair, 18) < _bic(single, 9):
            continue
        line = single.lines[0]
        line.significance = significance(line)
        line.own_profile = False
        line.detection = getattr(accepted[strong], 'detection', 0.0)
        line.start_frequency = getattr(accepted[strong], 'start_frequency', line.values[0])
        accepted[strong] = line
        removed.append(accepted.pop(weak))
        gone.add(weak)
    return removed


def _remove_duplicates(accepted, min_distance):
    keys = sorted(accepted, key=lambda k: abs(accepted[k].values[0]))
    remove = set()
    for a, b in zip(keys[:-1], keys[1:]):
        if a in remove:
            continue
        if abs(abs(accepted[a].values[0]) - abs(accepted[b].values[0])) < min_distance:
            weaker = a if accepted[a].significance < accepted[b].significance else b
            remove.add(weaker)
    removed = [accepted[k] for k in remove]
    for k in remove:
        del accepted[k]
    return removed
