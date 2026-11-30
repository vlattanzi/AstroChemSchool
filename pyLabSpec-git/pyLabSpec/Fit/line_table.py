#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
"""
Reading and writing of the line-analysis table of fid_gui.

Each line of the table is a list with the entries given in COLUMNS (the index
in the list is the column index). The file format (version 2) is a CSV file
with two comment lines and a header with the column keys:

    # pyLabSpec fid_gui line analysis
    # format_version: 2
    trans_frequency,if_frequency,...,qn_raw
    31096.0645...,-4903935457.71...,...

Quantum numbers are stored as space separated integers ("13 1 12 0"), floats
with full precision, missing values as empty fields. Filenames may contain
spaces or commas.

Files written by older versions (whitespace separated, no header) can still
be read. Their quantum numbers were corrupted by repeated save/load cycles
(numbers were merged or split, e.g. [13, 1, 12, 0] -> "13 112 0" or
"1 3 1 1 2 0"). The digit sequence is preserved in most cases, so the quantum
numbers are reconstructed from it (see repair_legacy_qns). The result is
marked in the column 'qn_status':

    'ok'          read unambiguously or assigned from a catalog
    'repaired'    reconstructed uniquely from the digit sequence
    'unresolved'  no unique reconstruction possible (none or several), the
                  quantum numbers are empty and the digits are kept in
                  'qn_raw'. These lines are not guessed, because they often
                  belong to other (unknown) species.

Lines that are not 'ok' can be re-assigned with a catalog (match_catalog).

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""
import csv
import functools
import re

import numpy as np

# (key, table header); the position is the index in a line_data row
COLUMNS = [
    ('trans_frequency', 'Trans. Freq [MHz]'),
    ('if_frequency', 'IF Freq [Hz]'),
    ('splitting', 'Splitting [Hz]'),
    ('tau', 'Tau [1/s]'),
    ('tau2', 'Tau2 [1/s^2]'),
    ('amplitude_i_peak1', 'Amplitude_i_peak1'),
    ('amplitude_i_peak2', 'Amplitude_i_peak2'),
    ('dt_i_peak1', 'dt_i_peak1'),
    ('dt_i_peak2', 'dt_i_peak2'),
    ('amplitude_q_peak1', 'Amplitude_q_peak1'),
    ('amplitude_q_peak2', 'Amplitude_q_peak2'),
    ('dt_q_peak1', 'dt_q_peak1'),
    ('dt_q_peak2', 'dt_q_peak2'),
    ('filename', 'Filename'),
    ('tag', 'Tag'),
    ('qn_up', 'QN-Up'),
    ('qn_low', 'QN-Low'),
    ('lo_frequency', 'LO [MHz]'),
    ('qn_status', 'QN status'),
    ('qn_raw', 'QN raw'),
    ('beta', 'Beta'),  # stretched exponential exp(-(tau t)^beta); empty: exp(-tau t - tau2 t^2)
]
KEYS = [key for key, _ in COLUMNS]
HEADERS = [header for _, header in COLUMNS]
NUM_COLUMNS = len(COLUMNS)
IDX = {key: idx for idx, key in enumerate(KEYS)}

FLOAT_KEYS = KEYS[0:13] + ['lo_frequency', 'beta']
STR_KEYS = ['filename', 'qn_up', 'qn_low', 'qn_status', 'qn_raw']

FORMAT_ID = '# pyLabSpec fid_gui line analysis'
FORMAT_VERSION = 2

QN_OK = 'ok'
QN_REPAIRED = 'repaired'
QN_UNRESOLVED = 'unresolved'


def empty_row():
    return [None] * NUM_COLUMNS


def normalize_row(row):
    """Pads (or truncates) a line_data row to NUM_COLUMNS entries."""
    row = list(row)[:NUM_COLUMNS]
    return row + [None] * (NUM_COLUMNS - len(row))


# ---------------------------------------------------------------------------
# quantum numbers
# ---------------------------------------------------------------------------
def qn_to_str(qns):
    """[13, 1, 12, 0] -> '13 1 12 0' (None for None/empty)."""
    if qns is None or len(qns) == 0:
        return None
    return ' '.join('%d' % int(q) for q in qns)


def qn_from_str(qn_str):
    """'13 1 12 0' -> [13, 1, 12, 0] (None for None/empty)."""
    if qn_str is None:
        return None
    tokens = str(qn_str).split()
    if len(tokens) == 0:
        return None
    return [int(q) for q in tokens]


def qn_digits(*qn_lists):
    """Digit sequence of one or more lists of quantum numbers."""
    return ''.join(''.join('%d' % abs(int(q)) for q in qns) for qns in qn_lists if qns)


@functools.lru_cache(maxsize=4096)
def _segmentations(digits, num):
    """All ways to split a digit string into num numbers with 1 or 2 digits."""
    if num == 0:
        return ((),) if digits == '' else ()
    if len(digits) < num or len(digits) > 2 * num:
        return ()
    result = []
    for width in (1, 2):
        if len(digits) >= width and not (width == 2 and digits[0] == '0'):
            for rest in _segmentations(digits[width:], num - 1):
                result.append((int(digits[:width]),) + rest)
    return tuple(result)


def _valid_asym_top(qn_up, qn_low):
    """
    Plausibility check for an asymmetric top transition J Ka Kc [further QNs]:
    Ka + Kc = J or J + 1, |dJ| <= 1, |dKa| <= 3, |dKc| <= 3 and all further
    quantum numbers (vibrational state, F, ...) change by at most 1.
    """
    for qns in (qn_up, qn_low):
        J, Ka, Kc = qns[:3]
        if not (Ka <= J and Kc <= J and Ka + Kc in (J, J + 1)):
            return False
    if (abs(qn_up[0] - qn_low[0]) > 1 or abs(qn_up[1] - qn_low[1]) > 3
            or abs(qn_up[2] - qn_low[2]) > 3):
        return False
    if any(abs(a - b) > 1 for a, b in zip(qn_up[3:], qn_low[3:])):
        return False
    return qn_up != qn_low


def qn_candidates(digits, num_qns=(3, 4, 5, 6)):
    """
    All plausible asymmetric top assignments (qn_up, qn_low) that are
    consistent with the digit sequence.
    """
    candidates = []
    for num in num_qns:
        for seg in _segmentations(digits, 2 * num):
            qn_up, qn_low = list(seg[:num]), list(seg[num:])
            if _valid_asym_top(qn_up, qn_low):
                candidates.append((qn_up, qn_low))
    return candidates


def _parse_fixed_width_qns(text):
    """
    Parses quantum numbers written by Catalog.QuantumNumbers.cat_str()
    (8 fields of width 2 each for upper and lower state, separated by a
    blank). Returns (qn_up, qn_low) or None.

    Only accepted if both states end with empty fields (less than 8 QNs),
    because QN lists joined with '%2d' (corrupted legacy lines) can produce
    the same 16 characters without padding.
    """
    if len(text) < 33 or text[16] != ' ' or text[33:].strip() != '':
        return None
    if text[14:16] != '  ' or text[31:33] != '  ':
        return None
    result = []
    for part in (text[0:16], text[17:33]):
        qns = []
        for i in range(0, 16, 2):
            field = part[i:i + 2]
            if field.strip() == '':
                # trailing empty fields only
                if part[i:].strip() != '':
                    return None
                break
            try:
                qns.append(int(field))
            except ValueError:
                return None
        if len(qns) == 0:
            return None
        result.append(qns)
    if len(result[0]) != len(result[1]):
        return None
    return result[0], result[1]


def repair_legacy_qns(qn_text, num_qns=None):
    """
    Reconstructs the quantum numbers from the QN part of a line in a legacy
    analysis file (the text after the tag).

    :param qn_text: text of the QN part (upper and lower state)
    :param num_qns: number of quantum numbers per state if known (e.g. from
                    other lines with the same tag)
    :returns: (qn_up, qn_low, status, raw); qn_up/qn_low are lists or None
    """
    if qn_text is None or qn_text.strip() == '' or qn_text.split()[0] == 'None':
        return None, None, None, None

    fixed = _parse_fixed_width_qns(qn_text)
    if fixed is not None:
        return fixed[0], fixed[1], QN_OK, None

    tokens = qn_text.split()
    try:
        digits = ''.join('%d' % abs(int(tok)) for tok in tokens)
    except ValueError:
        return None, None, QN_UNRESOLVED, ' '.join(tokens)

    candidates = qn_candidates(digits)
    if num_qns is not None:
        same_num = [c for c in candidates if len(c[0]) == num_qns]
        if len(same_num) > 0:
            candidates = same_num
    if len(candidates) == 1:
        return candidates[0][0], candidates[0][1], QN_REPAIRED, digits
    # none or ambiguous: leave it empty, it can be assigned with a catalog
    return None, None, QN_UNRESOLVED, digits


def _is_subsequence(short, long):
    it = iter(long)
    return all(ch in it for ch in short)


def match_catalog(digits, transitions):
    """
    Selects the catalog transition that matches the (corrupted) digit
    sequence of a legacy line.

    :param digits: digit sequence of the legacy QNs (column 'qn_raw')
    :param transitions: candidate transitions (with qn_up.qn, qn_low.qn),
                        sorted by increasing frequency difference
    :returns: the matching transition or None
    """
    exact = [t for t in transitions if qn_digits(t.qn_up.qn, t.qn_low.qn) == digits]
    if len(exact) > 0:
        return exact[0]
    # digits might have been lost (leading zeros)
    partial = [t for t in transitions if _is_subsequence(digits, qn_digits(t.qn_up.qn, t.qn_low.qn))]
    if len(partial) > 0:
        return partial[0]
    return None


# ---------------------------------------------------------------------------
# LO frequency
# ---------------------------------------------------------------------------
def derive_lo_frequency(trans_frequency, if_frequency, resolution=1.0e-3):
    """
    Derives the LO frequency [MHz] from the transition frequency [MHz] and the
    signed IF frequency [Hz] (trans = LO + IF or trans = LO - IF). The LO is
    the candidate that lies on a grid of 'resolution' MHz.
    """
    if trans_frequency is None or if_frequency is None:
        return None
    lo1 = trans_frequency - if_frequency * 1.0e-6
    lo2 = trans_frequency + if_frequency * 1.0e-6

    def dist(lo):
        return abs(lo / resolution - round(lo / resolution))
    lo = lo1 if dist(lo1) <= dist(lo2) else lo2
    return round(lo / resolution) * resolution


# ---------------------------------------------------------------------------
# file io
# ---------------------------------------------------------------------------
def _to_str(key, value):
    if value is None:
        return ''
    if key in FLOAT_KEYS:
        return repr(float(value))
    if key == 'tag':
        return '%d' % int(value)
    if key in ('qn_up', 'qn_low') and not isinstance(value, str):
        return qn_to_str(value) or ''
    return str(value)


def _from_str(key, value):
    if value is None or value == '' or value == 'None':
        return None
    if key in FLOAT_KEYS:
        return float(value)
    if key == 'tag':
        return int(value)
    return value


def save_lines(filename, rows):
    """
    Saves the line table (list of rows, see COLUMNS) in format version 2.
    """
    with open(filename, 'w', newline='') as fout:
        fout.write(FORMAT_ID + '\n')
        fout.write('# format_version: %d\n' % FORMAT_VERSION)
        writer = csv.writer(fout)
        writer.writerow(KEYS)
        for row in rows:
            row = normalize_row(row)
            writer.writerow([_to_str(key, row[idx]) for idx, key in enumerate(KEYS)])


def is_v2_file(filename):
    with open(filename, 'r') as fin:
        return fin.readline().startswith(FORMAT_ID)


def load_lines(filename):
    """
    Loads a line table (format version 2 or legacy).

    :returns: (rows, info) - rows sorted by transition frequency, info is a
              dict with 'format' ('v2' or 'legacy') and the number of lines
              per qn_status.
    """
    if is_v2_file(filename):
        rows = _load_v2(filename)
        fmt = 'v2'
    else:
        rows = _load_legacy(filename)
        fmt = 'legacy'
    rows.sort(key=lambda row: (row[0] is None, row[0] if row[0] is not None else 0.0))
    info = {'format': fmt, 'num_lines': len(rows)}
    for status in (QN_OK, QN_REPAIRED, QN_UNRESOLVED):
        info[status] = sum(1 for row in rows if row[IDX['qn_status']] == status)
    info['lo_frequencies'] = sorted(set(row[IDX['lo_frequency']] for row in rows
                                        if row[IDX['lo_frequency']] is not None))
    return rows, info


def _load_v2(filename):
    rows = []
    with open(filename, 'r', newline='') as fin:
        lines = [line for line in fin if not line.startswith('#')]
    reader = csv.DictReader(lines)
    for record in reader:
        row = empty_row()
        for idx, key in enumerate(KEYS):
            row[idx] = _from_str(key, record.get(key))
        rows.append(row)
    return rows


def _is_int(token):
    try:
        int(token)
        return True
    except ValueError:
        return False


def _split_legacy_line(line):
    """
    Splits a legacy line into the 13 numbers, filename, tag and QN text.
    The filename may contain blanks (but must not end with a number).
    """
    line = line.rstrip('\r\n')
    spans = [(m.start(), m.end()) for m in re.finditer(r'\S+', line)]
    tokens = [line[s:e] for s, e in spans]
    if len(tokens) < 14:
        return None
    numbers = [None if tok == 'None' else float(tok) for tok in tokens[:13]]

    # trailing part: tag and QNs are integers or 'None'
    k = len(tokens)
    while k > 14 and (_is_int(tokens[k - 1]) or tokens[k - 1] == 'None'):
        k -= 1
    filename = ' '.join(tokens[13:k])
    if filename == 'None':
        filename = None
    tag = None
    qn_text = ''
    if k < len(tokens):
        tag = None if tokens[k] == 'None' else int(tokens[k])
        # the QN text starts after the blank that follows the tag
        qn_text = line[spans[k][1] + 1:]
    return numbers, filename, tag, qn_text


def _load_legacy(filename):
    parsed = []
    with open(filename, 'r') as fin:
        for line in fin:
            if line.strip() == '' or line.startswith('#'):
                continue
            result = _split_legacy_line(line)
            if result is not None:
                parsed.append(result)

    # first pass: the number of QNs per tag from the unambiguous lines
    counts = {}
    for numbers, fname, tag, qn_text in parsed:
        qn_up, _, status, _ = repair_legacy_qns(qn_text)
        if status in (QN_OK, QN_REPAIRED):
            counts.setdefault(tag, {}).setdefault(len(qn_up), 0)
            counts[tag][len(qn_up)] += 1
    num_qns_per_tag = {tag: max(c, key=c.get) for tag, c in counts.items()}

    rows = []
    for numbers, fname, tag, qn_text in parsed:
        qn_up, qn_low, status, raw = repair_legacy_qns(qn_text, num_qns_per_tag.get(tag))
        row = empty_row()
        row[0:13] = numbers
        row[IDX['filename']] = fname
        row[IDX['tag']] = tag
        row[IDX['qn_up']] = qn_to_str(qn_up)
        row[IDX['qn_low']] = qn_to_str(qn_low)
        row[IDX['lo_frequency']] = derive_lo_frequency(numbers[0], numbers[1])
        row[IDX['qn_status']] = status
        row[IDX['qn_raw']] = raw
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# operations on the line table
# ---------------------------------------------------------------------------
def line_parameters(row):
    """
    Line parameters of a row: the 12 parameters of fit_fid.LINE_PARAMETER_NAMES
    and beta as 13th parameter if the line has a stretched exponential
    envelope. None if the row is not complete.
    """
    values = row[1:13]
    if any(value is None for value in values):
        return None
    values = [float(value) for value in values]
    beta = row[IDX['beta']]
    if beta is not None:
        values.append(float(beta))
    return values


def new_row(values, trans_frequency, filename=None, lo_frequency=None):
    """
    Row of the line table for a fitted line.

    :param values: 12 line parameters (fit_fid.LINE_PARAMETER_NAMES),
                   optionally beta as 13th
    :param trans_frequency: transition frequency [MHz]
    """
    row = empty_row()
    row[IDX['trans_frequency']] = float(trans_frequency)
    row[1:13] = [float(v) for v in values[:12]]
    if len(values) > 12 and values[12] is not None and np.isfinite(values[12]):
        row[IDX['beta']] = float(values[12])
    row[IDX['filename']] = filename
    row[IDX['lo_frequency']] = None if lo_frequency is None else float(lo_frequency)
    return row


def sort_rows(rows):
    """Sorts the rows by transition frequency (rows without frequency last)."""
    rows.sort(key=lambda r: (r[0] is None, r[0] if r[0] is not None else 0.0))


def parameters_by_tag(rows):
    """
    Line parameters (12 values each, 13 with beta) of the complete rows,
    grouped by tag.

    :returns: {tag: [parameters, ...]}
    """
    groups = {}
    for row in rows:
        values = line_parameters(row)
        if values is None:
            continue
        groups.setdefault(row[IDX['tag']], []).append(values)
    return groups


def assign_transitions(rows, catalogs, default_lo=None, max_obs_calc=0.1):
    """
    Assigns the lines of the table to catalog transitions.

    A line is assigned to the closest catalog line (both sidebands, within
    max_obs_calc MHz) of a catalog with the same tag (or any catalog if the
    line has no tag). Lines that were repaired or unresolved when an old
    file was read are checked again; for them the catalog transition has to
    match the stored digits (match_catalog).

    :param rows: line table (modified in place)
    :param catalogs: list of (calc_freqs [MHz] array, transitions array)
    :param default_lo: LO [MHz] for rows without LO
    :returns: number of assigned lines
    """
    recheck = (QN_REPAIRED, QN_UNRESOLVED)
    num_assigned = 0
    for frequencies, transitions in catalogs:
        if len(frequencies) == 0:
            continue
        frequencies = np.asarray(frequencies, dtype=float)
        cat_tag = transitions[0].tag
        order = np.argsort(frequencies)
        sorted_freqs = frequencies[order]
        for line in rows:
            tag = line[IDX['tag']]
            status = line[IDX['qn_status']]
            raw = line[IDX['qn_raw']]

            # skip the catalog if the line has another tag
            if (tag is not None) and (tag != cat_tag):
                continue
            # skip if it is assigned already (and not repaired from an old file)
            assigned = line[IDX['qn_up']] is not None and line[IDX['qn_low']] is not None
            if assigned and status not in recheck:
                continue

            lo_frequency = line[IDX['lo_frequency']]
            if lo_frequency is None:
                lo_frequency = default_lo
            if lo_frequency is None or line[IDX['if_frequency']] is None:
                continue

            # catalog lines within max_obs_calc in both sidebands, closest first
            cands = []
            if_freq = float(line[IDX['if_frequency']]) * 1.0e-6
            for exp_freq in (lo_frequency - if_freq, lo_frequency + if_freq):
                lo_idx = np.searchsorted(sorted_freqs, exp_freq - max_obs_calc)
                hi_idx = np.searchsorted(sorted_freqs, exp_freq + max_obs_calc, side='right')
                cands += [(abs(sorted_freqs[k] - exp_freq), int(order[k]), exp_freq)
                          for k in range(lo_idx, hi_idx)]
            if len(cands) == 0:
                continue
            cands.sort(key=lambda c: c[0])

            if raw:
                # old file: the catalog transition has to match the stored digits
                trans = match_catalog(raw, [transitions[c[1]] for c in cands])
                if trans is None:
                    continue
                exp_freq = next(c[2] for c in cands if transitions[c[1]] is trans)
            else:
                _, fidx, exp_freq = cands[0]
                trans = transitions[fidx]
            line[IDX['trans_frequency']] = exp_freq
            line[IDX['lo_frequency']] = lo_frequency
            line[IDX['tag']] = trans.tag
            line[IDX['qn_up']] = qn_to_str(trans.qn_up.qn)
            line[IDX['qn_low']] = qn_to_str(trans.qn_low.qn)
            line[IDX['qn_status']] = QN_OK
            line[IDX['qn_raw']] = None
            num_assigned += 1
    return num_assigned


def lin_file_lines(rows, uncertainty=0.02):
    """
    Lines of a lin-file (SPFIT) for the rows with quantum numbers.

    :returns: (list of strings, number of rows without QNs, number of
              exported rows whose QNs are not 'ok' (repaired))
    """
    lines = []
    skipped = 0
    not_checked = 0
    for row in rows:
        qn_up = qn_from_str(row[IDX['qn_up']])
        qn_low = qn_from_str(row[IDX['qn_low']])
        if qn_up is None or qn_low is None:
            skipped += 1  # SPFIT cannot use lines without quantum numbers
            continue
        if row[IDX['qn_status']] not in (None, QN_OK):
            not_checked += 1
        tag = row[IDX['tag']]
        line = "%-36s" % "".join("%3d" % q for q in qn_up + qn_low)
        line += "%16.4lf" % float(row[IDX['trans_frequency']])
        line += " %s" % uncertainty
        line += " 1.0"  # intensity
        line += " %16.4lf" % (float(row[IDX['if_frequency']]) * 1.0e-6)  # IF frequency
        line += " %s" % ("" if tag is None else tag)
        lines.append(line)
    return lines, skipped, not_checked

