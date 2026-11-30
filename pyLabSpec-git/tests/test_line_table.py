"""
Tests for pyLabSpec.Fit.line_table (line-analysis files of fid_gui).

Run with:  python -m pytest tests
"""
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pyLabSpec.Fit import line_table as lt

TEST_DATA = os.path.join(ROOT, 'test_data')
LEGACY_FILE = os.path.join(TEST_DATA, 'fid_line_analysis_2026_11_20b.dat')

NUMBERS = ("31096.064542282005 -4903935457.717995 167166.6647997472 103113.5233955016 "
           "-632992238.1045554 5.417807703051072e-07 3.968812402957154e-07 0.4275172008433743 "
           "0.2858196894330784 4.1025922524584604e-07 2.9194327649655234e-07 "
           "0.12630390102953712 0.05342743765054663")


def make_row(**kwargs):
    row = lt.empty_row()
    row[0:13] = [float(v) for v in NUMBERS.split()]
    for key, value in kwargs.items():
        row[lt.IDX[key]] = value
    return row


# ---------------------------------------------------------------------------
# quantum numbers
# ---------------------------------------------------------------------------
def test_qn_str_roundtrip():
    assert lt.qn_to_str([13, 1, 12, 0]) == '13 1 12 0'
    assert lt.qn_from_str('13 1 12 0') == [13, 1, 12, 0]
    assert lt.qn_to_str(None) is None and lt.qn_to_str([]) is None
    assert lt.qn_from_str(None) is None and lt.qn_from_str('  ') is None


def test_repair_fixed_width():
    # written directly from QuantumNumbers.cat_str()
    text = '12 5 8 1        ' + ' ' + '11 5 7 1        ' + ' '
    assert lt.repair_legacy_qns(text) == ([12, 5, 8, 1], [11, 5, 7, 1], lt.QN_OK, None)


def test_repair_split_digits():
    up, low, status, raw = lt.repair_legacy_qns(' 1 1 3 9 1 1 0  3 8 1 ')
    assert (up, low, status, raw) == ([11, 3, 9, 1], [10, 3, 8, 1], lt.QN_REPAIRED, '1139110381')


def test_repair_ambiguous_stays_empty():
    # [13, 1, 12, 0] joined with '%2d' -> '13 112 0'; 13 11 2 0 is also possible
    up, low, status, raw = lt.repair_legacy_qns('13 112 0 12 111 0 ')
    assert (up, low, status, raw) == (None, None, lt.QN_UNRESOLVED, '131120121110')


def test_repair_uses_number_of_qns():
    text = ' 1 1 1 1 0 1 0 1 9 '  # 11 1 10 -> 10 1 9  or  1 1 1 10 -> 1 0 1 9
    assert lt.repair_legacy_qns(text)[:3] == (None, None, lt.QN_UNRESOLVED)
    up, low, status, _ = lt.repair_legacy_qns(text, num_qns=3)
    assert (up, low, status) == ([11, 1, 10], [10, 1, 9], lt.QN_REPAIRED)


def test_repair_padded_16_chars_is_not_fixed_width():
    # 8 single-digit fields without padding come from a corrupted line
    text = ' 1 1 4 7 2 9 1 0  1 0 4 6 2 1 0 9 '
    assert lt.repair_legacy_qns(text)[2] != lt.QN_OK


def test_repair_unresolved_and_empty():
    up, low, status, raw = lt.repair_legacy_qns(' 1 3 1 3 0 1 2 1 1 2 1 ')
    assert (up, low, status, raw) == (None, None, lt.QN_UNRESOLVED, '13130121121')
    assert lt.repair_legacy_qns('None None ') == (None, None, None, None)
    assert lt.repair_legacy_qns('') == (None, None, None, None)


def _transition(up, low):
    return SimpleNamespace(qn_up=SimpleNamespace(qn=up), qn_low=SimpleNamespace(qn=low))


def test_match_catalog():
    t1 = _transition([13, 11, 2, 0], [12, 11, 1, 0])
    t2 = _transition([13, 1, 12, 0], [12, 1, 11, 0])
    t3 = _transition([13, 1, 13, 0], [12, 1, 12, 1])
    assert lt.match_catalog('131120121110', [t1, t2]) is t1  # closest exact match
    assert lt.match_catalog('131120121110', [t3]) is None
    # a lost digit: the stored digits are a subsequence of the catalog digits
    assert lt.match_catalog('13130121121', [t1, t3]) is t3


# ---------------------------------------------------------------------------
# LO frequency
# ---------------------------------------------------------------------------
def test_derive_lo_frequency():
    assert lt.derive_lo_frequency(31096.064542282005, -4903935457.717995) == pytest.approx(36000.0)
    assert lt.derive_lo_frequency(40903.935457717995, -4903935457.717995) == pytest.approx(36000.0)
    assert lt.derive_lo_frequency(None, 1.0) is None


# ---------------------------------------------------------------------------
# file io
# ---------------------------------------------------------------------------
def test_v2_roundtrip(tmp_path):
    rows = [
        make_row(filename='/data/a b, c/meas_%%phasedeg.npy', tag=110901,
                 qn_up='11 3 9 1', qn_low='10 3 8 1', lo_frequency=36000.0,
                 qn_status=lt.QN_REPAIRED, qn_raw='1139110381'),
        make_row(filename=None, tag=None, lo_frequency=None),
    ]
    rows[1][0] = 30000.0
    fname = tmp_path / 'lines.csv'
    lt.save_lines(str(fname), rows)
    loaded, info = lt.load_lines(str(fname))
    assert info['format'] == 'v2'
    assert loaded == sorted(rows, key=lambda r: r[0])
    assert info[lt.QN_REPAIRED] == 1


def test_v2_missing_columns_are_none(tmp_path):
    fname = tmp_path / 'lines.csv'
    fname.write_text(lt.FORMAT_ID + '\n# format_version: 2\ntrans_frequency,if_frequency,tag\n'
                     '31096.06,-4903935457.7,110901\n')
    rows, _ = lt.load_lines(str(fname))
    assert len(rows) == 1 and len(rows[0]) == lt.NUM_COLUMNS
    assert rows[0][0] == 31096.06 and rows[0][lt.IDX['tag']] == 110901
    assert rows[0][lt.IDX['qn_up']] is None


def test_legacy_line_with_blanks_in_filename(tmp_path):
    fname = tmp_path / 'old.dat'
    fname.write_text(NUMBERS + ' /data/my measurement/file 1.npy 110901  1 1 3 9 1 1 0  3 8 1 \n'
                     + NUMBERS + ' /data/file.npy None None None \n')
    rows, info = lt.load_lines(str(fname))
    assert info['format'] == 'legacy'
    assert rows[0][lt.IDX['filename']] == '/data/my measurement/file 1.npy'
    assert rows[0][lt.IDX['tag']] == 110901
    assert rows[0][lt.IDX['qn_up']] == '11 3 9 1'
    assert rows[0][lt.IDX['lo_frequency']] == pytest.approx(36000.0)
    assert rows[1][lt.IDX['filename']] == '/data/file.npy'
    assert rows[1][lt.IDX['tag']] is None and rows[1][lt.IDX['qn_status']] is None


@pytest.mark.skipif(not os.path.exists(LEGACY_FILE), reason='test_data not available')
def test_legacy_test_data(tmp_path):
    rows, info = lt.load_lines(LEGACY_FILE)
    assert info['format'] == 'legacy'
    assert info['num_lines'] == 488
    assert info['lo_frequencies'] == [0.0, 36000.0]
    statuses = [row[lt.IDX['qn_status']] for row in rows]
    assert statuses.count(None) == 75
    # every line with quantum numbers has the same number for both states
    for row in rows:
        up, low = lt.qn_from_str(row[lt.IDX['qn_up']]), lt.qn_from_str(row[lt.IDX['qn_low']])
        assert (up is None) == (low is None)
        if up is not None:
            assert len(up) == len(low)
    # the frequency information is unchanged
    with open(LEGACY_FILE) as fin:
        freqs = sorted(float(line.split()[1]) for line in fin)
    assert sorted(row[1] for row in rows) == freqs

    fname = tmp_path / 'converted.csv'
    lt.save_lines(str(fname), rows)
    loaded, info2 = lt.load_lines(str(fname))
    assert info2['format'] == 'v2'
    assert loaded == rows


# ---------------------------------------------------------------------------
# operations on the line table
# ---------------------------------------------------------------------------
def _cat_transition(freq, tag, up, low):
    return SimpleNamespace(calc_freq=freq, tag=tag, qn_up=SimpleNamespace(qn=tuple(up)),
                           qn_low=SimpleNamespace(qn=tuple(low)))


def test_assign_transitions_and_lin_file():
    lo = 36000.0
    cat = [_cat_transition(31096.07, 110901, [8, 2, 7, 1], [7, 1, 6, 0]),   # lower sideband
           _cat_transition(40903.90, 110901, [5, 1, 4, 0], [4, 1, 3, 0]),   # upper sideband
           _cat_transition(35000.00, 110901, [1, 1, 1, 0], [0, 0, 0, 0])]
    catalogs = [(np.array([t.calc_freq for t in cat]), np.array(cat))]
    rows = [make_row(lo_frequency=lo),                                   # IF -4903.935 MHz
            make_row(lo_frequency=None, tag=55999),                      # other tag: not assigned
            make_row(lo_frequency=lo, qn_status=lt.QN_UNRESOLVED, qn_raw='82717160')]
    rows[2][1] = -4903.90e6
    num = lt.assign_transitions(rows, catalogs, default_lo=lo)
    assert num == 2
    assert rows[0][lt.IDX['qn_up']] == '8 2 7 1' and rows[0][lt.IDX['qn_status']] == lt.QN_OK
    assert rows[0][0] == pytest.approx(31096.064542282005)
    assert rows[1][lt.IDX['qn_up']] is None
    # unresolved line: the digits decide (not the closest line)
    assert rows[2][lt.IDX['qn_up']] == '8 2 7 1'

    lines, skipped, not_checked = lt.lin_file_lines(rows)
    assert len(lines) == 2 and skipped == 1 and not_checked == 0
    assert lines[0].startswith('  8  2  7  1  7  1  6  0')
    assert '31096.0645 0.02 1.0' in lines[0] and lines[0].endswith(' 110901')


def test_parameters_by_tag_and_new_row():
    values = [float(v) for v in NUMBERS.split()][1:]  # the 12 line parameters
    rows = [lt.new_row(values, 31096.06, 'a.npy', 36000.0), make_row(tag=5), lt.empty_row()]
    groups = lt.parameters_by_tag(rows)
    assert set(groups) == {None, 5}
    assert groups[None][0] == values
    assert len(groups[None]) == 1 and len(groups[5]) == 1
    assert rows[0][lt.IDX['filename']] == 'a.npy' and rows[0][lt.IDX['lo_frequency']] == 36000.0
    lt.sort_rows(rows)
    assert rows[-1][0] is None


def test_beta_column(tmp_path):
    values = [float(v) for v in NUMBERS.split()][1:] + [0.55]
    rows = [lt.new_row(values, 31096.06, 'a.npy', 36000.0), make_row()]
    assert rows[0][lt.IDX['beta']] == 0.55 and rows[1][lt.IDX['beta']] is None
    assert lt.line_parameters(rows[0]) == values
    assert len(lt.line_parameters(rows[1])) == 12
    fname = tmp_path / 'lines.csv'
    lt.save_lines(str(fname), rows)
    loaded, _ = lt.load_lines(str(fname))
    assert loaded == sorted(rows, key=lambda r: r[0])
