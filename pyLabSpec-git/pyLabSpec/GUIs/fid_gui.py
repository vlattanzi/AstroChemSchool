#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# TODO
#
#	(HIGH priority)
# - fix calculation for scan duration
# - stopping a monitor scan should also update the DG trigger state (like a normal scan)
#
#	(MED priority)
# - add 'ghost' window to show when next pulse cycle picks up
#
#	(LOW priority)
# - fix remaining MFCRead() issues
# - consider removing all "temperature"-related things
# - consider removing frequency sweep things
# - make separate doc for GUI (see CASAC)
#
"""
This module provides a class for the GUI that views FIDs recorded with the
chirped pulse instrument.

Note that this module is typically called directly as a standalone program.
When this is done, there are a number of optional commandline arguments
that can be used to enhanced functionality. If this is of interest to you,
try calling the file directly with the `-h` or `--help` argument.

Also, see the hover text that appears above each tab, for both generalized
operation, as well as keyboard shortcuts.

Copyright (c) 2020 pyLabSpec Development Team
Distributed under the 3-clause BSD license. See LICENSE for more infomation.
"""

# standard library
import os
import sys
import argparse
import time
import datetime
import numpy as np
import copy
from concurrent.futures import ThreadPoolExecutor

from packaging.version import parse
import logging
import logging.handlers

logformat = '%(asctime)s - %(name)s:%(levelname)s - %(message)s'
logging.basicConfig(level=logging.INFO, format=logformat)
log = logging.getLogger("fidgui-%s" % os.getpid())
logpath = os.path.expanduser("~/.log/pyLabSpec/fid_gui.log")
try:
    os.makedirs(os.path.dirname(logpath))
except Exception:
    pass
try:
    loghandler = logging.handlers.RotatingFileHandler(logpath, maxBytes=5e5, backupCount=10)
    loghandler.setFormatter(logging.Formatter(logformat))
    log.addHandler(loghandler)
    logging.getLogger("pyLabSpec").addHandler(loghandler)  # messages of the core modules
except Exception:
    e = sys.exc_info()
    log.info("warning: couldn't set up a log handler at '%s' (e: %s)" % (logpath, e))
log.info("starting a new session (PID: %s)" % os.getpid())

try:
    import pyqtgraph as pg
    from pyqtgraph import siScale
except ImportError as e:
    msg = "Could not import pyqtgraph!"
    if 'anaconda' in str(sys.version).lower():
        msg += "\n\tTry doing something like 'conda install pyqtgraph'\n"
    elif sys.platform == 'darwin':
        msg += "\n\tTry doing something like 'sudo port install py-pyqtgraph'\n"
    else:
        msg += "\n\tTry doing something like 'sudo pip install pyqtgraph'\n"
    raise ImportError(msg)

from pyqtgraph.Qt import QtGui, QtCore, QtWidgets
try:
    from pyqtgraph.Qt import uic
    loadUiType = uic.loadUiType
except ImportError:
    from PySide6.QtUiTools import loadUiType
if parse(pg.Qt.QtVersion) >= parse("6"):
    QtCore.pyqtSlot = QtCore.Slot
    QtCore.pyqtSignal = QtCore.Signal
    QtWidgets.QShortcut = QtGui.QShortcut
elif parse(pg.Qt.QtVersion) >= parse("5.6"):
    try:
        from PyQt5 import QtWebEngineWidgets    # must be imported now, if ever
    except:
        pass
    try:
        from OpenGL import GL               # to fix an issue with NVIDIA drivers
    except:
        pass
# local
if not os.path.dirname(os.path.realpath(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.realpath(__file__)))
import Dialogs
from Dialogs import *
import Widgets
from Widgets import *
import DateAxisItem
if not os.path.dirname(os.path.dirname(os.path.realpath(__file__))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
# import Instruments
import miscfunctions
from miscfunctions import *

# local
if not os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))) in sys.path:
    sys.path.append(os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
if not os.path.dirname(os.path.dirname(os.path.realpath(__file__))) in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
if not os.path.dirname(os.path.realpath(__file__)) in sys.path:
    sys.path.append(os.path.dirname(os.path.realpath(__file__)))

from pyLabSpec.Spectrum import spectrum
from pyLabSpec.Catalog import catalog
from pyLabSpec.Fit.fit import Parameters
from pyLabSpec.Fit.fit import Parameter

from pyLabSpec.Fit import fit_fid
from pyLabSpec.Fit import line_table
from pyLabSpec.Fit import fid_narrowband
from pyLabSpec.Fit import fid_autofit
from pyLabSpec.Fit.fid_measurement import Measurement, nearest_index, phase_template  # noqa: F401

# determine the correct containing the *.ui files
ui_filename = "FidViewerMainWindow.ui"
ui_path = ""
for p in (os.path.dirname(os.path.realpath(__file__)),
          os.path.dirname(__file__),
          os.path.dirname(os.path.realpath(sys.argv[0]))):
    log.info("checking %s for the ui_path" % p)
    if os.path.isfile(os.path.join(p, ui_filename)):
        ui_path = p  # should be most reliable, even through symlinks
        log.info("that was it..")
        break
    elif os.path.isfile(os.path.join(p, "resources", ui_filename)):
        ui_path = os.path.join(p, "resources")  # should be most reliable, even through symlinks
        log.info("used the resources subdirectory..")
        break
if ui_path == "":
    raise IOError("could not identify the *.ui files")

Ui_MainWindow, QMainWindow = loadUiType(os.path.join(ui_path, ui_filename))

class FIDViewerGUI(QMainWindow, Ui_MainWindow):
    """
    Defines the main window of the GUI.
    """
    signalShowMessage = QtCore.pyqtSignal(str, list)

    # number formats of the fit-table columns (the line table has one more column in front)
    FIT_COLUMN_FORMATS = {2: '{:.4f}',  # frequency [MHz]
                          3: '{:.1f}', 4: '{:.4g}', 5: '{:.4g}',  # splitting [Hz], tau, tau2
                          6: '{:.4e}', 7: '{:.4e}', 8: '{:.4f}', 9: '{:.4f}',  # I: amplitudes, dt
                          10: '{:.4e}', 11: '{:.4e}', 12: '{:.4f}', 13: '{:.4f}'}  # Q: amplitudes, dt

    def __init__(self):
        """
        All the functionality of the main buttons should be defined here,
        as well as additional initializations (e.g. the plot window) and
        looping timers.
        """
        # super is basically mandatory; see
        # http://stackoverflow.com/questions/23981625/why-is-super-used-so-much-in-pyside-pyqt
        # for more info
        super(self.__class__, self).__init__()
        self.setupUi(self)  # was defined in a skeleton automatically
        self.timeGUIStart = datetime.datetime.now()
        self.programName = "FID Viewer GUI"
        self.programGitHash = miscfunctions.get_git_hash()
        # self.setWindowIcon(QtGui.QIcon(os.path.join(ui_path, 'xxx.svg')))
        self.debugging = False

        self.measurement = []
        self.catalogs = {'filename': [],
                         'catalog': [],
                         'calc_freqs': [],
                         'intensities': [],
                         'transitions': []}
        
        self.line_data = []
        
        # self.data = Measurement()
        #self.measurement.append(Measurement())
        #self.data = self.measurement[-1]

        self.create_menu()
        # self.init_measurement_table()
        self.init_measurements_tree()
        self.init_averaging_table()
        self.init_peaks_table()
        self.init_fit_table()
        self.init_catalog_table()
        self.init_line_table()  # table that will contain properties of fitted lines 

        #new_row = [0, 1, 2, self.measurement[-1].filename]
        #self.model.insertRow(self.model.rowCount(), new_row)
        #        
        self.tV_Peaks.resizeColumnsToContents()
        self.tV_Peaks.resizeRowsToContents()

        self.tV_lines.resizeColumnsToContents()
        # print(self.model.data(0,0))

        # create plot widgets for the different plots
        self.plt_spectrum = self.FID.plot()  # Frequency domain spectrum
        self.plt_fids = {}  # Contains a dictionary with plot items for FID signals
        self.plt_iq_i = self.FID.plot()  # IQ spectrum
        self.plt_iq_q = self.FID.plot()  # IQ spectrum
        self.plt_iq_sim = self.FID.plot()  # IQ spectrum of the simulated FID
        self.plt_spectrum_sim = self.FID.plot(pen='r')  # Frequency domain spectrum of the simulated FID
        self.plt_lines = {None: self.FID.plot(pen='b')}  # dictionary that contains the plot widgets for the lines (key is the tag)
        self.plt_residual = self.FID.plot(pen=0.5)  # Residual of the fit

        self.plt_catalogs = {}  # dictionary that contains the plot widgets for the catalogs
        self.plt_peaks = self.FID.plot(pen=None, symbol='o')  # Peaks found in the spectrum

        self.FID.setLabel('bottom', 'Frequency', 'Hz')
        self.FID.setLabel('left', 'Intensity', 'a.u.')
        self.FID.showGrid(x=True, y=True)

        self.FIDSigMouseClick = pg.SignalProxy(
            self.FID.scene().sigMouseClicked,
            rateLimit=10,
            slot=self.FIDMouseClick)
        
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()
        self.plt_spectrum.hide()
        self.plt_peaks.hide()
        self.plt_iq_sim.hide()
        self.plt_spectrum_sim.hide()
        for plot in self.plt_lines.values():
            plot.hide()

        for plot in self.plt_fids.values():
            plot.show()

        # connect Buttons
        self.pB_CalculateSpectrum.clicked.connect(self.calculate_spectrum)
        self.pB_Average_fd.clicked.connect(self.average_spectra)
        self.pB_Average_td.clicked.connect(self.average_fid)
        self.pB_Difference_fd.clicked.connect(self.calc_difference_spectra)
        self.pB_Difference_td.clicked.connect(self.calc_difference_fid) 
        self.pB_AssignLines.clicked.connect(self.assign_transitions)
        self.pB_find_peaks.clicked.connect(self.find_peaks)
        self.pB_ExportPeaks.clicked.connect(self.export_peaks)
        self.pB_FitPeaks.clicked.connect(self.fit_peaks)
        self.pB_FitMultiPeaks.clicked.connect(self.fit_multi_peaks)
        self.pB_CopyToFit.clicked.connect(self.copy_peaks_to_fit)
        self.pB_ClearPeaks.clicked.connect(self.clear_peaks)
        self.pB_CopyPeaks.clicked.connect(self.copy_fit_to_analysis)
        self.pB_AnalysisDelete.clicked.connect(self.delete_line_row)
        self.pB_AnalysisRefit.clicked.connect(self.refit_line_row)
        self.pB_CatalogCopyToFit.clicked.connect(self.copy_catalog_peaks_to_fit)


        # connect ComboBoxes
        self.cB_SelectViewerObject.currentIndexChanged.connect(
            self.select_viewer_object)
        # data.plot_fid(0, phases=(0, 90, 180, 270), pwidget=mainGUI.FID)
        #self.data.plot_fid_iq(pwidget=self.FID)
        self.cB_SelectCatalog.currentIndexChanged.connect(
            self.update_catalog_table)

        self.dSB_StartTime.setValue(2.0)
        self.dSB_StopTime.setValue(60.0)



        # connect SpinBoxes; without keyboard tracking the (expensive) spectrum
        # is recalculated when the input is finished, not for every key stroke
        for spin_box in (self.dSB_StartTime, self.dSB_StopTime, self.dSB_LOFrequency,
                         self.dSB_RaiseTime, self.dSB_FallTime):
            spin_box.setKeyboardTracking(False)
        self.dSB_StartTime.valueChanged.connect(self.calculate_spectrum)

        # fit method (the entries of the ui-file were not used)
        self.cB_FitMethod.clear()
        self.cB_FitMethod.addItems(["Narrow-band", "Full-band (old)"])
        self.cB_FitMethod.setToolTip(
            "Narrow-band: the signal is mixed down and filtered around the line(s); amplitudes and\n"
            "phases are determined linearly. 'fit multiple peaks' fits neighbouring peaks together\n"
            "with common splitting and decay. Full-band: fit of the full time signal (slow).")
        self.dSB_FitBandwidth = QtWidgets.QDoubleSpinBox(self)
        self.dSB_FitBandwidth.setPrefix("band width ")
        self.dSB_FitBandwidth.setSuffix(" MHz")
        self.dSB_FitBandwidth.setDecimals(2)
        self.dSB_FitBandwidth.setRange(0.2, 20.0)
        self.dSB_FitBandwidth.setSingleStep(0.25)
        self.dSB_FitBandwidth.setValue(1.0)
        self.dSB_FitBandwidth.setToolTip("Band width of the narrow-band fit (all peaks of a cluster have to fit in)")
        self.verticalLayout_12.insertWidget(
            self.verticalLayout_12.indexOf(self.cB_FitMethod) + 1, self.dSB_FitBandwidth)
        self.pB_AutoFit = QtWidgets.QPushButton("Automated line fit ...", self)
        self.pB_AutoFit.setToolTip("Find and fit all lines (narrow-band fits, common splitting and decay)")
        self.pB_AutoFit.clicked.connect(self.auto_fit_lines)
        self.verticalLayout_12.insertWidget(
            self.verticalLayout_12.indexOf(self.dSB_FitBandwidth) + 1, self.pB_AutoFit)
        # envelope of the lines (narrow-band fits)
        self.cB_Envelope = QtWidgets.QComboBox(self)
        self.cB_Envelope.addItems(["decay exp(-tau t - tau2 t^2)", "decay exp(-(tau t)^beta)"])
        self.cB_Envelope.setToolTip(
            "Envelope of the narrow-band fits. The stretched exponential uses a global beta\n"
            "(fixed, see below; the automated fit determines it from the strongest lines).")
        self.dSB_Beta = QtWidgets.QDoubleSpinBox(self)
        self.dSB_Beta.setPrefix("beta ")
        self.dSB_Beta.setDecimals(3)
        self.dSB_Beta.setRange(0.1, 3.0)
        self.dSB_Beta.setSingleStep(0.01)
        self.dSB_Beta.setValue(0.6)
        self.dSB_Beta.setToolTip("Global exponent of the stretched exponential exp(-(tau t)^beta)")
        self.verticalLayout_12.insertWidget(
            self.verticalLayout_12.indexOf(self.pB_AutoFit) + 1, self.cB_Envelope)
        self.verticalLayout_12.insertWidget(
            self.verticalLayout_12.indexOf(self.cB_Envelope) + 1, self.dSB_Beta)
        self.dSB_StopTime.valueChanged.connect(self.calculate_spectrum)
        self.dSB_LOFrequency.valueChanged.connect(self.calculate_spectrum)
        self.dSB_RaiseTime.valueChanged.connect(self.calculate_spectrum)
        self.dSB_FallTime.valueChanged.connect(self.calculate_spectrum)

        self.dSB_NoiseScale.setValue(1.0)
        self.dSB_PeakHeight.setValue(1.0e-6)
        self.dSB_PeakWidth.setValue(6.0)
        self.sB_RickerWidth.setValue(10)
        self.sB_RickerPoints.setValue(25)

        self.dSB_CatalogFreqFrom.valueChanged.connect(self.update_stick_diagram)
        self.dSB_CatalogFreqTo.valueChanged.connect(self.update_stick_diagram)
        self.dSB_CatalogMinIntensity.valueChanged.connect(self.update_stick_diagram) 
        self.dSB_CatalogCutoutWidth.valueChanged.connect(self.update_stick_diagram)
        self.cB_CatalogCutoutLines.stateChanged.connect(self.update_stick_diagram)

        self.dSB_CatalogMinIntensity.setValue(-4.0)

        self.expSB_CatalogScale.opts['formatString'] = "%.2e"
        self.expSB_CatalogScale.setValue(1.0)
        self.expSB_CatalogScale.textEdited.connect(self.update_stick_diagram)

        self.expSB_Threshold.opts['formatString'] = "%.2e"
        self.expSB_Threshold.setValue(1.0e-6)
        
        self.dSB_Splitting.setValue(0.100)
        self.dSB_tau.setValue(6.777e4)
        self.dSB_tau2.setValue(-3.184e8)
        self.dSB_AmplitudePeak1_i.setValue(-3.5e-5)
        self.dSB_AmplitudePeak2_i.setValue(3.5e-5)
        self.dSB_AmplitudePeak1_q.setValue(-3.5e-5)
        self.dSB_AmplitudePeak2_q.setValue(3.5e-5)
        self.dSB_dtPeak1_i.setValue(-3.603e-2)
        self.dSB_dtPeak2_i.setValue(3.674e-1)
        self.dSB_dtPeak1_q.setValue(-3.603e-2)
        self.dSB_dtPeak2_q.setValue(3.674e-1)

        # connect LineEdits
        self.lE_NumAverages.editingFinished.connect(self.set_num_averages)
        # connect QTableViews
        #self.tableView.selectionModel().selectionChanged.connect(
        #    self.select_measurement)

        # connect QCheckBox
        self.cB_ShowPeaks.stateChanged.connect(self.show_peaks)

        # connect QTreeView
        self.tV_Measurements.selectionModel().selectionChanged.connect(
            self.select_measurement)

        self.tV_Average.dropEvent = self.dropEvent

        self.tV_Average.openContextMenu = self.openContextMenuAverage
        self.tV_Average.remove_measurement_avg = self.remove_measurement_avg
        #self.tV_Average.action2_triggered = self.action2_triggered

        self.tV_Average.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tV_Average.customContextMenuRequested.connect(self.tV_Average.openContextMenu)

        self.tV_Measurements.openContextMenu = self.openContextMenuMeas
        self.tV_Measurements.remove_measurement = self.remove_measurement
        self.tV_Measurements.save_measurement = self.save_measurement

        self.tV_Measurements.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tV_Measurements.customContextMenuRequested.connect(self.tV_Measurements.openContextMenu)


    def has_data(self):
        """Whether a measurement is selected."""
        return getattr(self, 'data', None) is not None

    def has_spectrum(self):
        """Whether the selected measurement has a frequency-domain spectrum."""
        return self.has_data() and getattr(self.data, 'spectrum', None) is not None

    def has_iq(self):
        """Whether the selected measurement has all four phases (I and Q signals)."""
        return self.has_data() and self.data.has_iq()

    def FIDMouseClick(self, mouseEvent):
        """
        This is the function that is called each time the mouse button
        is clicked on the top plot.

        It first processes the coordinates of the click, and some bounding
        ranges around these coordinates. Then it checks what modifying
        buttons may be active (i.e. CTRL, ALT or SHIFT), and possibly
        performs additional things.

        :param mouseEvent: the mouse event that is sent by the PlotWidget signal
        :type mouseEvent: tuple(pyqtgraph.GraphicsScene.mouseEvents.MouseClickEvent, None)
        """
        # convert mouse coordinates to XY wrt the plot
        mousePos = mouseEvent[0].scenePos()
        viewBox = self.FID.getViewBox()
        mousePos = viewBox.mapSceneToView(mousePos)
        mousePos = (mousePos.x(), mousePos.y())
        modifier = QtWidgets.QApplication.keyboardModifiers()
        print("mousePos: ", mousePos)
        print("Modifier: ", modifier)
        pos = mousePos
        if modifier != QtCore.Qt.ControlModifier or not self.has_spectrum():
            return

        if hasattr(self, 'plt_spectrum') and self.plt_spectrum.isVisible():

            viewBox = self.plt_spectrum.getViewBox()
            x_range = viewBox.viewRange()[0][1] - viewBox.viewRange()[0][0]
            freq_pos = mousePos[0] - self.data.lo_frequency * 1.0e6

            print("X-Range: ", x_range)
            print("Frequency Position: ", freq_pos)
            print("0.025 x X-Range: ", 0.025 * x_range)

            # initialize peakfinder_properties
            if self.data.peakfinder_properties is None:
                self.data.peakfinder_properties = {}
                for key in ['peak_heights', 'prominences', 'left_bases', 'right_bases', 'widths',
                            'width_heights', 'left_ips', 'right_ips', 'peaks', 'frequency']:
                    if key in ['peaks']:
                        self.data.peakfinder_properties[key] = np.array([], dtype=int)
                    else:
                        self.data.peakfinder_properties[key] = []

            # If the the position clicked is close to an existing peak, delete this peak, otherwise add a new peak
            if len(self.data.peakfinder_properties['frequency']) > 0:
                closest_peak = np.argmin(np.abs(self.data.peakfinder_properties['frequency'] - freq_pos))

            if (len(self.data.peakfinder_properties['frequency'])> 0 and np.abs(self.data.peakfinder_properties['frequency'][closest_peak] - freq_pos) < 0.025 * x_range):
                print("Delete Peak: ", closest_peak, "Position: ", self.data.peakfinder_properties['frequency'][closest_peak])
                # self.data.spectrum.peaks = np.delete(self.data.spectrum.peaks, closest_peak)

                for key in self.data.peakfinder_properties.keys():
                    try:
                        self.data.peakfinder_properties[key] = np.delete(self.data.peakfinder_properties[key], closest_peak)
                    except IndexError:
                        print("Index Error")
                        print("Key: ", key)
                        print("Properties: ", self.data.peakfinder_properties[key])
                        print("Closest Peak: ", closest_peak)

                self.peakModel.removeRow(closest_peak)
            else:
                # add a peak at this position
                idx = np.abs(self.data.spectrum.x - freq_pos).argmin()
                print("Index: ", idx)
                for key in self.data.peakfinder_properties.keys():
                    if key == 'frequency':
                        # frequency = (freq_pos - self.data.lo_frequency) * 1.0e-
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], freq_pos)
                    elif key == 'peaks':
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], idx)
                    elif key == 'peak_heights':
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], self.data.spectrum.y[idx])
                    else:
                        self.data.peakfinder_properties[key] = np.append(self.data.peakfinder_properties[key], np.nan)
                # self.data.spectrum.peaks = np.append(self.data.spectrum.peaks,
                #                                      np.argmin(np.abs(self.data.spectrum.x - freq_pos)))
                self.peakModel.insertRow(
                    self.peakModel.rowCount(),
                    [1, self.peakModel.rowCount(), freq_pos * 1.0e-6 + self.data.lo_frequency,
                     self.data.spectrum.y[idx]])
                
                print("Add Peak: ", freq_pos * 1.0e-6 + self.data.lo_frequency)

            # update peaks in the plot
            try:
                self.plt_peaks.setData(
                    x=self.data.spectrum.x[self.data.peakfinder_properties['peaks']] + 1.0e6 * self.data.lo_frequency,
                    y=self.data.spectrum.y[self.data.peakfinder_properties['peaks']])
            except Exception as e:
                print(self.data.peakfinder_properties['peaks'])
                print(type(self.data.peakfinder_properties['peaks']))
                print(e)


            self.tV_Peaks.resizeColumnsToContents()


    def dropEvent(self, event):
        if event.source() == self.tV_Measurements:
            mimeData = event.mimeData()
            print("MimeData: ", mimeData.text())
            if mimeData.hasFormat('application/x-qabstractitemmodeldatalist'):
                encodedData = mimeData.data('application/x-qabstractitemmodeldatalist')
                stream = QtCore.QDataStream(encodedData, QtCore.QIODevice.ReadOnly)
                while not stream.atEnd():
                    mid = stream.readInt32()
                    idx = stream.readInt32()
                    stype = stream.readQVariant()
                    text = stream.readQVariant()

                    # print("Mid: ", mid, "IDX: ", idx,
                    #       "Type: ", stype,
                    #       "Text: ", text)

                    fname = self.measurement[mid].filename  
                    num_avg = self.measurement[mid].num_averages

                    item = QtGui.QStandardItem(text)
                    # self.tableModel.appendRow(item)
                    # self.tableModel.insertRow(self.tableModel.rowCount(), [text, 0])
                    self.tableModel.insertRow(
                        self.tableModel.rowCount(),
                        [1, mid, stype, idx, fname, num_avg])   

                event.acceptProposedAction()

    def openContextMenuAverage(self, position):
        contextMenu = QtWidgets.QMenu(self)
        action1 = contextMenu.addAction("Remove")
        # action2 = contextMenu.addAction("Action 2")
        action1.triggered.connect(self.remove_measurement_avg)
        # action2.triggered.connect(self.action2_triggered)
        contextMenu.exec_(QtGui.QCursor.pos())

    def remove_measurement_avg(self):
        selected_indexes = self.tV_Average.selectionModel().selectedIndexes()  
        if selected_indexes:
            idx = selected_indexes[0]
            # self.tableModel.removeRow(idx.row())
            self.tV_Average.model().removeRow(idx.row())
            # self.tv_model.removeRow(idx.row())
            # print("Remove Measurement: ", idx.row())

    def openContextMenuMeas(self, position):
        contextMenu = QtWidgets.QMenu(self)
        action1 = contextMenu.addAction("Save Spectrum")
        action2 = contextMenu.addAction("Remove")
        action1.triggered.connect(self.save_measurement)
        action2.triggered.connect(self.remove_measurement)
        
        contextMenu.exec_(QtGui.QCursor.pos())

    def remove_measurement(self):
        """
        Removes the selected measurement (the top-level item of the selection)
        from the tree, the list of measurements and the averaging table.
        """
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()
        if not selected_indexes:
            return
        mindex = self.tv_model.getUppermostParentBelowRoot(selected_indexes[0])
        mid = mindex.row()
        self.tv_model.removeRow(mid)
        removed = self.measurement.pop(mid)
        if getattr(self, 'data', None) is removed:
            self.data = None
        # averaging table: drop rows of the removed measurement, shift the others
        for row in reversed(range(len(self.tableModel._items))):
            item_mid = self.tableModel._items[row][1]
            if item_mid == mid:
                self.tableModel.removeRow(row)
            elif item_mid > mid:
                self.tableModel._items[row][1] = item_mid - 1
        self.tableModel.layoutChanged.emit()

    def save_measurement(self):
        """
        Save the selected spectrum to a file.
        """
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            idx = self.tv_model.getUppermostParentBelowRoot(selected_indexes[0])
        else:
            return
        if getattr(self.measurement[idx.row()], 'spectrum', None) is None:
            return

        default_filename = self.measurement[idx.row()].filename.replace('.npy', '_spec.dat')

        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Spectrum",default_filename,
            filter="Spectrum files (*_spec.dat);;All files (*)",
            )
        s = spectrum.Spectrum(
            self.measurement[idx.row()].spectrum.x * 1.0e-6 + self.measurement[idx.row()].lo_frequency,
            self.measurement[idx.row()].spectrum.y)

        if filename:
            # self.data.spectrum.save(filename)
            s.save(filename)

    def copy_peaks_to_fit(self):
        selected_indexes = self.tV_Peaks.selectionModel().selectedIndexes()  
        # for idx in selected_indexes:
        #     print("Copy peak: ", idx.row())
        # print("IDX: ", selected_indexes)    
        pidx = np.unique(np.array([int(self.peakModel._items[idx.row()][1]) for idx in selected_indexes]))
        print("Copy Peaks: ", pidx)
        print("Frequencies: ", self.data.peakfinder_properties['frequency'][pidx])

        if 'frequency' in self.data.fit_data.properties:
            self.data.fit_data.properties['frequency'] = np.concatenate((
                self.data.fit_data.properties['frequency'],
                self.data.peakfinder_properties['frequency'][pidx]))
            self.data.fit_data.properties['peak_heights'] = np.concatenate((
                self.data.fit_data.properties['peak_heights'],
                self.data.peakfinder_properties['peak_heights'][pidx]))
            self.data.fit_data.properties['popts'] = self.data.fit_data.properties['popts'] + [None] * len(pidx)
            self.data.fit_data.properties['fitresult'] = self.data.fit_data.properties['fitresult'] + [None] * len(pidx)
            self.data.fit_data.properties['transitions'] = self.data.fit_data.properties['transitions'] + [None] * len(pidx)
            self.data.fit_data.properties['parameters'] = self.data.fit_data.properties['parameters'] + [None] * len(pidx)
            self.data.fit_data.properties['fit_parameter'] = self.data.fit_data.properties['fit_parameter'] + [None] * len(pidx)
            self.data.fit_data.properties['fit_parameter_unc'] = self.data.fit_data.properties['fit_parameter_unc'] + [None] * len(pidx)
        else:
            num_entries = len(pidx)
            self.data.fit_data.properties['frequency'] = self.data.peakfinder_properties['frequency'][pidx]
            self.data.fit_data.properties['peak_heights'] = self.data.peakfinder_properties['peak_heights'][pidx]
            self.data.fit_data.properties['parameters'] = [None] * num_entries
            self.data.fit_data.properties['popts'] = [None] * num_entries
            self.data.fit_data.properties['fitresult'] = [None] * num_entries
            self.data.fit_data.properties['transitions'] = [None] * num_entries
            self.data.fit_data.properties['fit_parameter'] = [None] * num_entries
            self.data.fit_data.properties['fit_parameter_unc'] = [None] * num_entries

        self.update_fit_table()

    def copy_catalog_peaks_to_fit(self):
        """
        Loops through the peaks of one catalog and copies line to the peakfinder table
        if a peak is seen in the spectrum whose intensity is greater than the threshold.
        """

        # get the catalog that is selected
        idx = self.cB_SelectCatalog.currentIndex()

        freq_from = self.dSB_CatalogFreqFrom.value()
        freq_to = self.dSB_CatalogFreqTo.value()
        min_intensity = 10**self.dSB_CatalogMinIntensity.value()
        # scale = self.expSB_CatalogScale.value()  # could be needed if catalog frequencies are filtered by intensity.
        threshold = self.expSB_Threshold.value() # / scale

        splitting = 150.0e3

        # get all frequencies from the catalog that are within the frequency range of the spectrum
        freqs = np.array([float(trans.calc_freq) * 1.0e6
                          for trans in self.catalogs['transitions'][idx]
                          if trans.calc_freq > freq_from
                            and trans.calc_freq < freq_to
                            and trans.intensity > min_intensity])
        
        intensities = np.array([float(trans.intensity)
                                for trans in self.catalogs['transitions'][idx]
                                if trans.calc_freq > freq_from
                                  and trans.calc_freq < freq_to
                                  and trans.intensity > min_intensity])


        # check if there is a peak in the spectrum that is close to the frequency of the catalog line
        self.data.peakfinder_properties = {'frequency': [], 'peak_heights': []}

        # print("Frequencies", freqs[:10])
        # print("LO Frequency: ", self.data.lo_frequency)
        for freq in freqs:
            idx_peak1 = np.abs(self.data.spectrum.x - (freq - self.data.lo_frequency * 1.0e6) - 0.5 * splitting).argmin()
            idx_peak2 = np.abs(self.data.spectrum.x - (freq - self.data.lo_frequency * 1.0e6) + 0.5 * splitting).argmin()
            # print(idx_peak1, idx_peak2)
            # print(self.data.spectrum.x[idx_peak1], self.data.spectrum.x[idx_peak2])
            # print(self.data.spectrum.y[idx_peak1], self.data.spectrum.y[idx_peak2])

            # if yes, copy the catalog line to the fit table
            if self.data.spectrum.y[idx_peak1] > threshold and self.data.spectrum.y[idx_peak2] > threshold:
                self.data.peakfinder_properties['frequency'].append((freq - self.data.lo_frequency * 1.0e6))
                self.data.peakfinder_properties['peak_heights'].append(0.5 * (self.data.spectrum.y[idx_peak1]
                                                                              + self.data.spectrum.y[idx_peak2]))

        self.data.peakfinder_properties['frequency'] = np.array(self.data.peakfinder_properties['frequency'])
        self.data.peakfinder_properties['peak_heights'] = np.array(self.data.peakfinder_properties['peak_heights'])

        self.update_peaks_table()

        if hasattr(self, 'plt_peaks'):
            idx = np.array([np.abs((self.data.spectrum.x-freq)).argmin() for freq in self.data.peakfinder_properties['frequency']])

            self.plt_peaks.setData(
                x = self.data.spectrum.x[idx] + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum.y[idx])


    def clear_peaks(self):
        """
        Remove all peaks from the peakfinder table.
        """
        self.data.peakfinder_properties = None
        self.update_peaks_table()

    def init_averaging_table(self):
        data = []
        headers = ["Use", "ID", "Type", "Index", "Name", "# Avg"]

        self.tableModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Average.setModel(self.tableModel)
        self.tV_Average.setAcceptDrops(True)
        self.tV_Average.setDropIndicatorShown(True)
        self.tV_Average.setDragDropMode(QtWidgets.QAbstractItemView.DropOnly)

    def init_peaks_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Height"]

        self.peakModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Peaks.setModel(self.peakModel)
        self.peakModel.setColumnFloat(2, '{:.4f}')
        self.peakModel.setColumnFloat(3, '{:.4f}')

#         self.addRowBtn = QtWidgets.QPushButton()
        # self.addRowBtn.clicked.connect(self.addRowBtn_clicked)
        # self.peakModel.addWidget(self.addRowBtn)

        # self.peakModel.insertRow(self.peakModel.rowCount(), [1, 2, 2222.0]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])

    def init_fit_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Splitting", "Tau", "Tau2",
                   "Amplitude_i_peak1", "Amplitude_i_peak2",
                   "dt_i_peak1", "dt_i_peak2",
                   "Amplitude_q_peak1", "Amplitude_q_peak2",
                   "dt_q_peak1", "dt_q_peak2",]

        self.fitModel = TableModel(data, headers, checkableColumns=0)
        self.tV_FitPeaks.setModel(self.fitModel)
        for col, fmt in self.FIT_COLUMN_FORMATS.items():
            self.fitModel.setColumnFloat(col, fmt)

        self.tV_FitPeaks.resizeColumnsToContents()


    def init_catalog_table(self):
        data = []  #[[1, 0, 1200.0]]
        headers = ["Use", "ID", "Frequency", "Intensity", "QN-Up", "QN-Low"]

        self.catModel = TableModel(data, headers, checkableColumns=0)
        self.tV_Catalog.setModel(self.catModel)
        self.catModel.setColumnFloat(2, '{:.4f}')
        self.catModel.setColumnFloat(3, '{:.3f}')
        
        # self.peakModel.insertRow(self.peakModel.rowCount(), [1, 2, 2222.0]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])

    def init_line_table(self):
        """
        Initialize the table that will contain the properties of the fitted lines and will be used for line assignment etc. .
        """
        data = []
        headers = ["Use", "ID", "Trans.Frequency", 
                   "Frequency", "Splitting", "Tau", "Tau2",  # parameters derived from fit
                   "Amplitude_i_peak1", "Amplitude_i_peak2",
                   "dt_i_peak1", "dt_i_peak2",
                   "Amplitude_q_peak1", "Amplitude_q_peak2",
                   "dt_q_peak1", "dt_q_peak2",
                   "Filename",
                   "Tag", "QN-Up", "QN-Low",  # additional information from line assignment
                   "LO", "QN status", "QN raw", "Beta",  # see line_table.COLUMNS
                   ]
        self.linModel = TableModel(data, headers, checkableColumns=0)
        self.tV_lines.setModel(self.linModel)
        for col, fmt in self.FIT_COLUMN_FORMATS.items():
            self.linModel.setColumnFloat(col + 1, fmt)  # one extra column (transition frequency)
        self.linModel.setColumnFloat(2, '{:.4f}')
        self.linModel.setColumnFloat(2 + line_table.IDX['lo_frequency'], '{:.3f}')
        self.linModel.setColumnFloat(2 + line_table.IDX['beta'], '{:.3f}')

    def delete_line_row(self):
        """
        Delete the selected line from the line table.
        """
        selected_indexes = self.tV_lines.selectionModel().selectedIndexes()  
        if selected_indexes:
            for row in np.sort(np.unique([idx.row() for idx in selected_indexes]))[::-1]:
                self.line_data.pop(row)
                self.linModel.removeRow(row)
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()

    def refit_line_row(self):
        """
        Refit the selected line.

        Line is moved from the line table to the fit table.
        """

        selected_indexes = self.tV_lines.selectionModel().selectedIndexes()
        if selected_indexes:

            pidx = np.sort(np.unique([idx.row() for idx in selected_indexes]))[::-1]
            frequencies = []
            parameters = []
            peak_heights = []

            for row in pidx:

                if hasattr(self, 'data') is False:
                    continue
                # insert row again in fit table
                # self.fitModel.insertRow(self.fitModel.rowCount(), self.line_data[row][:15])
                
                # remove row from line table
                data = self.line_data.pop(row)
                self.linModel.removeRow(row)

                frequencies.append(float(data[1]))  # fitted IF [Hz], keeps the sign/sideband
                parameters.append(data[0:])
                peak_heights.append(0.25 * (np.abs(data[5])+np.abs(data[6])+np.abs(data[9])+np.abs(data[10])))

            print("Copy Peaks: ", pidx)
            print("Frequencies: ", frequencies)

            if 'frequency' in self.data.fit_data.properties:
                self.data.fit_data.properties['frequency'] = np.concatenate((
                    self.data.fit_data.properties['frequency'],
                    np.array(frequencies)))
                self.data.fit_data.properties['peak_heights'] = np.concatenate((
                    self.data.fit_data.properties['peak_heights'],
                    np.array(peak_heights)))
                self.data.fit_data.properties['popts'] = self.data.fit_data.properties['popts'] + [None] * len(pidx)
                self.data.fit_data.properties['fitresult'] = self.data.fit_data.properties['fitresult'] + [None] * len(pidx)
                self.data.fit_data.properties['transitions'] = self.data.fit_data.properties['transitions'] + [None] * len(pidx)
                self.data.fit_data.properties['parameters'] = self.data.fit_data.properties['parameters'] + [None] * len(pidx)
                self.data.fit_data.properties['fit_parameter'] = self.data.fit_data.properties['fit_parameter'] + [None] * len(pidx)
                self.data.fit_data.properties['fit_parameter_unc'] = self.data.fit_data.properties['fit_parameter_unc'] + [None] * len(pidx)
            else:
                num_entries = len(pidx)
                self.data.fit_data.properties['frequency'] = np.array(frequencies)
                self.data.fit_data.properties['peak_heights'] = np.array(peak_heights)
                self.data.fit_data.properties['parameters'] = [None] * num_entries
                self.data.fit_data.properties['popts'] = [None] * num_entries
                self.data.fit_data.properties['fitresult'] = [None] * num_entries
                self.data.fit_data.properties['transitions'] = [None] * num_entries
                self.data.fit_data.properties['fit_parameter'] = [None] * num_entries
                self.data.fit_data.properties['fit_parameter_unc'] = [None] * num_entries

            self.update_fit_table()

            self.update_line_plot()
            self.plot_spectrum_lines()
            self.plot_residual()


    def assign_transitions(self):
        """
        Assign the transitions in the line table to catalog lines.
        """
        catalogs = list(zip(self.catalogs['calc_freqs'], self.catalogs['transitions']))
        num = line_table.assign_transitions(
            self.line_data, catalogs, default_lo=self.data.lo_frequency if self.has_data() else None)
        self.statusBar().showMessage("%d lines assigned" % num, 10000)
        self.update_line_table()

    def init_measurements_tree(self):

        data = {}
#            'Parent 1': ['Child 1.1', 'Child 1.2'],
#            'Parent 2': ['Child 2.1', 'Child 2.2', 'Child 2.3'],
#            'Parent 3': ['Child 3.1']
#        }
        headers = ["Name"]

        #self.treeView = QtWidgets.QTreeView(self)
        self.tv_model = MeasurementsModel(data, headers)
        self.tV_Measurements.setModel(self.tv_model)
        self.tV_Measurements.setDragEnabled(True)

    def select_measurement(self, selected, deselected):
        """
        Select the measurement from the treeview and update the
        data in the FID plots.
        """
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()  
        if selected_indexes:
            parentIndex = selected_indexes[0]
        else:
            return

        print("Selected Index: ", parentIndex.row())
        print("Selected Data: ", self.tv_model.getItemData(parentIndex))
        mindex = self.tv_model.getUppermostParentBelowRoot(parentIndex)
        print("Uppermost Parent: ", mindex.row())
        print("Selected Data: ", self.tv_model.getItemData(mindex))

        print(len(self.measurement))
        self.data = self.measurement[mindex.row()]

        try:
            self.plot_fid(phases=self.data.fids.keys())
        except AttributeError:
            pass

        try:
            self.plot_fid_iq()
        except AttributeError:
            pass

        try:
            self.plot_spectrum()
        except AttributeError:
            pass

        try:
            self.plot_peaks()
        except AttributeError:
            pass

        # self.data.plot_spectrum(pwidget=self.FID)
        self.select_viewer_object()
        self.show_info()
        self.update_peaks_table()

    def used_average_items(self, minimum=1):
        """
        Rows of the averaging table whose 'Use' box is checked. Shows a warning
        and returns None if there are fewer than `minimum` rows.
        """
        items = [item for item in self.tableModel._items if item[0]]
        if len(items) < minimum:
            QtWidgets.QMessageBox.warning(
                self, self.programName,
                "Please drag at least %d measurement(s) into the table and check 'Use'." % minimum)
            return None
        return items

    def average_spectra(self):
        """
        Average the selected spectra and add the averaged spectrum to the
        list of measurements.
        """
        items = self.used_average_items()
        if items is None:
            return

        sum_avg = 0
        for cc, item in enumerate(items):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                avg_spec = spectrum.Spectrum(
                    self.measurement[item[1]].spectrum.x,
                    num_avg * self.measurement[item[1]].spectrum.y)
            else:
                avg_spec.y += num_avg * self.measurement[item[1]].spectrum.y

        avg_spec.y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = sum_avg
        self.measurement[-1].lo_frequency = lo_freq

        # self.data = self.measurement[-1]
        self.measurement[-1].spectrum = avg_spec
        self.measurement[-1].filename = "Average_Spectrum"

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={# "FIDs": ["0°", "90°", "180°", "270°"],
                  # "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})

    def average_fid(self):
        """
        Average the selected FIDs and add the averaged measurement to the
        list of measurements.
        """
        items = self.used_average_items()
        if items is None:
            return
        fids = {}
        sum_avg = 0

        for cc, item in enumerate(items):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase] = spectrum.FID(
                        self.measurement[item[1]].fids[phase].x,
                        num_avg * self.measurement[item[1]].fids[phase].y)
            else:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase].y += num_avg * self.measurement[item[1]].fids[phase].y

        for phase in fids.keys():
            fids[phase].y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = sum_avg
        self.measurement[-1].lo_frequency = lo_freq
        
        # self.data = self.measurement[-1]
        self.measurement[-1].fids = fids
        self.measurement[-1].filename = "Average_TimeDomain"

        self.measurement[-1].calculate_spectrum()

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={"FIDs": ["0°", "90°", "180°", "270°"],
                  "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})
        
    def calc_difference_spectra(self):
        """
        Calculate the difference between two spectra (first minus second checked row).
        """
        items = self.used_average_items(minimum=2)
        if items is None:
            return

        for cc, item in enumerate(items[:2]):
            num_avg = float(self.measurement[item[1]].num_averages)
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                diff_spec = spectrum.Spectrum(
                    self.measurement[item[1]].spectrum.x,
                    self.measurement[item[1]].spectrum.y)
            elif cc == 1:
                diff_spec.y -= self.measurement[item[1]].spectrum.y


        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = num_avg
        self.measurement[-1].lo_frequency = lo_freq

        # self.data = self.measurement[-1]
        self.measurement[-1].spectrum = diff_spec
        self.measurement[-1].filename = "Difference_Spectrum"

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={# "FIDs": ["0°", "90°", "180°", "270°"],
                  # "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})


    def calc_difference_fid(self):
        """
        Calculate the difference between two FIDs (first minus second checked row).
        """
        items = self.used_average_items(minimum=2)
        if items is None:
            return
        fids = {}
        sum_avg = 0

        for cc, item in enumerate(items[:2]):
            num_avg = float(self.measurement[item[1]].num_averages)
            sum_avg += num_avg
            lo_freq = float(self.measurement[item[1]].lo_frequency)
            if cc == 0:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase] = spectrum.FID(
                        self.measurement[item[1]].fids[phase].x,
                        self.measurement[item[1]].fids[phase].y)
            elif cc == 1:
                for phase in self.measurement[item[1]].fids.keys():
                    fids[phase].y -= self.measurement[item[1]].fids[phase].y 
            else:
                pass

        # for phase in fids.keys():
        #     fids[phase].y /= sum_avg # len(self.tableModel._items)

        self.measurement.append(Measurement())
        self.measurement[-1].num_averages = num_avg
        self.measurement[-1].lo_frequency = lo_freq
        
        # self.data = self.measurement[-1]
        self.measurement[-1].fids = fids
        self.measurement[-1].filename = "Difference_TimeDomain"

        self.measurement[-1].calculate_spectrum()

        self.add_item_below_last_child(
            name=self.measurement[-1].filename,
            data={"FIDs": ["0°", "90°", "180°", "270°"],
                  "IQ-FID": ["I", "Q"],
                  "Spectrum": ["Default"]})
        
    def find_peaks(self):
        """
        Runs the peak finder on the spectrum of the selected measurement.
        """
        if not self.has_spectrum():
            return
        noise_scale = float(self.dSB_NoiseScale.value())
        peak_height = float(self.dSB_PeakHeight.value())
        peak_width = float(self.dSB_PeakWidth.value())
        ricker_width = int(self.sB_RickerWidth.value())
        ricker_points = int(self.sB_RickerPoints.value())

        self.data.find_peaks(peak_height=peak_height,
                             peak_width=peak_width,
                             noise_scale=noise_scale,
                             ricker_width=ricker_width,
                             ricker_points=ricker_points)
        
        # insert the data in the View
        print(self.data.peakfinder_properties.keys())

        # empty the table
        # self.peakModel._items = []        
        self.peakModel.removeRows(0, self.peakModel.rowCount())

        for pidx, peak in enumerate(self.data.peakfinder_properties['frequency']):
            self.peakModel.insertRow(
                self.peakModel.rowCount(),
                [1,  # clickbox
                 pidx,  # idx
                 float(peak * 1.0e-6 + self.data.lo_frequency),  # frequency
                 float(self.data.peakfinder_properties['peak_heights'][pidx]),  # height
                 ]) 
                # [1, pidx, peak * 1.0e-6 + self.data.lo_frequency]) # self.data.spectrum.x[peak] + 1.0e6 * self.data.lo_frequency])
            print("Peak: ", peak * 1.0e-6 + self.data.lo_frequency)

        if hasattr(self, 'plt_peaks'):
            idx = np.array([np.abs((self.data.spectrum.x-freq)).argmin() for freq in self.data.peakfinder_properties['frequency']])

            self.plt_peaks.setData(
                x = self.data.spectrum.x[idx] + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum.y[idx])
                # y = self.data.spectrum.convolved_spec[idx])
                # x=self.data.spectrum.x[self.data.peakfinder_properties['peaks']] + 1.0e6 * self.data.lo_frequency,
                # y=self.data.spectrum.convolved_spec[self.data.peakfinder_properties['peaks']])
            
            
    def update_peaks_table(self):

        # empty the table
        self.peakModel.removeRows(0, self.peakModel.rowCount())

        if hasattr(self.data, 'peakfinder_properties') and self.data.peakfinder_properties is not None:
            for pidx, peak in enumerate(self.data.peakfinder_properties['frequency']):
                self.peakModel.insertRow(
                    self.peakModel.rowCount(),
                    [1,
                     pidx,
                     float(peak * 1.0e-6 + self.data.lo_frequency),
                     float(self.data.peakfinder_properties['peak_heights'][pidx]),
                     ]) 

    def update_fit_table(self):
        if not self.has_data():
            return
        self.read_default_parameters()

        # empty the table
        self.fitModel.removeRows(0, self.fitModel.rowCount())

        if hasattr(self.data.fit_data, 'properties') \
               and self.data.fit_data.properties is not None \
               and 'frequency' in self.data.fit_data.properties:
            
            for pidx, peak in enumerate(self.data.fit_data.properties['frequency']):
                pars = self.data.fit_data.properties['parameters'][pidx]
                if pars is None:
                    pars = self.data.get_init_parameter()
                    pars.getByName('frequency').set(float(peak))  # * 1.0e-6 + self.data.lo_frequency))

                row_data = [1, pidx, pars.getByName('frequency')() * 1.0e-6 + self.data.lo_frequency] + \
                            [pars.getByName(key)() for key in ['splitting', 'tau', 'tau2',
                                                               'amplitude_i_peak1', 'amplitude_i_peak2',
                                                               'dt_i_peak1', 'dt_i_peak2',
                                                               'amplitude_q_peak1', 'amplitude_q_peak2',
                                                               'dt_q_peak1', 'dt_q_peak2']]
                # else:
                #     row_data = [1, pidx, float(peak * 1.0e-6 + self.data.lo_frequency)] + [None] * 11                                  

                self.fitModel.insertRow(
                    self.fitModel.rowCount(),
                    row_data)

    def update_line_table(self):
        
        # empty the table
        self.linModel.removeRows(0, self.linModel.rowCount())
        len_cols = self.linModel.columnCount()
        # insert the data in the View
        if hasattr(self, 'line_data') and self.line_data is not None:
            for pidx, data in enumerate(self.line_data):

                row = [1, pidx] + list(data) + [None] * (len_cols - len(data) - 2)
                row = row[:len_cols]
                self.linModel.insertRow(
                    self.linModel.rowCount(), row)
                
    def update_line_plot(self):
        """
        Simulates the lines of the line table and calculates their spectra
        and the residual (see Measurement.simulate_line_table).
        """
        if not self.has_iq() or self.line_data is None:
            return
        self.data.simulate_line_table(self.line_data)

    def export_peaks(self):
        """
        Export the peaks to a file.
        """
        if not self.has_data() or self.data.peakfinder_properties is None:
            return
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Peaks", "peaks.dat",
            filter="Peaks files (*.dat);;All files (*)",
            )
        if not filename:
            return

        props = self.data.peakfinder_properties
        keys = [key for key in props.keys() if len(props[key]) == len(props['frequency'])]
        with open(filename, 'w') as f:
            f.write("# " + " ".join(keys) + "\n")
            for pidx in range(len(props['frequency'])):
                f.write(" ".join("%.6f" % float(props[key][pidx]) for key in keys) + "\n")

                # self.data.spectrum.export_peaks(filename)

    def export_lin_file(self):
        """
        Export lines to a lin-file (spfit).
        """    
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export lin-file (spfit)", "lin-file.lin",
            filter="Peaks files (*.lin);;All files (*)",
            )
        if not filename:
            return

        lines, skipped, not_checked = line_table.lin_file_lines(self.line_data)
        with open(filename, 'w') as f:
            for line in lines:
                f.write(line + "\n")

        if skipped > 0 or not_checked > 0:
            QtWidgets.QMessageBox.information(
                self, "Export lin-file",
                "%d lines without quantum numbers were not exported.\n"
                "%d exported lines have repaired quantum numbers (QN status)."
                % (skipped, not_checked))


    def show_peaks(self):
        """
        Show the peaks in the spectrum.
        """
        if self.cB_ShowPeaks.isChecked():
            if hasattr(self, 'plt_peaks'):
                self.plt_peaks.show()
        #    else:
        #        self.plt_peaks = self.FID.plot(
        #            self.data.spectrum.x[self.data.spectrum.peaks] + 1.0e6 * self.data.lo_frequency,
        #            self.data.spectrum.convolved_spec[self.data.spectrum.peaks],
        #            pen=None, #(10,10),
        #            symbol='o') #, connect=None)
                        
        else:
            if hasattr(self, 'plt_peaks'):
                self.plt_peaks.hide()
        #    else:
        #        self.plt_peaks = self.FID.plot(pen=None, symbol='o')


    def show_info(self):
        self.lE_filename.setText(self.data.filename)
        if hasattr(self.data, 'num_averages'):
            self.lE_NumAverages.setText(str(self.data.num_averages))
        else:
            self.lE_NumAverages.setText("1")

    def set_num_averages(self):
        """
        Set the number of averages for the selected measurement.
        """
        try:
            num_avg = int(self.lE_NumAverages.text())
        except ValueError:
            return
        selected_indexes = self.tV_Measurements.selectionModel().selectedIndexes()
        if not selected_indexes:
            return
        parentIndex = selected_indexes[0]

        mindex = self.tv_model.getUppermostParentBelowRoot(parentIndex)
        self.measurement[mindex.row()].num_averages = num_avg

    def open_file(self, title='Select File', filter="All files (*)"):
        """
        Select a file with FileDialog and returns filename.
         :returns: filepath
        """
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, title,
                filter=filter,
            )

        return filename

    def load_measurement(self):
        """
        Load a measurement from a file.
        """
        filename = self.open_file(
            title='Select Measurement File',
            filter="4 Phases (*_0deg*.npy);;All files (*)",
            )
        if not filename:
            return
        filename = phase_template(filename)

        self.measurement.append(Measurement())
        self.data = self.measurement[-1]

        self.data.load_fid(filename, phases=(0, 90, 180, 270))
 
        # determine if there is an integer followed by 'deg' in the filename!
        # and get the integer number and its position
        
        self.data.calculate_spectrum()
        self.plot_fid(phases=self.data.fids.keys())
        self.plot_fid_iq()
        self.cB_SelectViewerObject.setCurrentIndex(0)
        # self.data.plot_spectrum(pwidget=self.FID)

        new_row = [0, 1, 2, self.measurement[-1].filename]
        # self.model.insertRow(self.model.rowCount(), new_row)
        # self.add_new_item()
        self.add_item_below_last_child(name=filename)

    def load_catalog(self):
        """
        Load a catalog from a file.
        """
        filename = self.open_file(
            title='Select Measurement File',
            filter='spcat-file (*.cat);;All files (*)',
            )
        if not filename:
            return
        
        # dname = os.path.dirname(filename)
        fname = os.path.basename(filename)

        self.catalogs['catalog'].append(catalog.load_predictions(filename))
        self.catalogs['filename'].append(filename)

        self.catalogs['calc_freqs'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx].calc_freq
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
        self.catalogs['transitions'].append(
                np.array([self.catalogs['catalog'][-1].transitions[idx]
                          for idx in range(len(self.catalogs['catalog'][-1].transitions))]))
        self.catalogs['intensities'].append(
                np.array([float(trans.intensity) for trans in self.catalogs['catalog'][-1].transitions]))
            
        self.cB_SelectCatalog.addItem(fname)
        self.cB_SelectCatalog.setCurrentIndex(self.cB_SelectCatalog.count()-1)

        # new_row = [0, 1, 2, self.measurement[-1].filename]       
        # self.add_item_below_last_child(name=filename)

        # create stick diagram for the catalog
        self.add_stick_diagram(len(self.catalogs['transitions'])-1)


    def add_new_item(self):
        selectedIndexes = self.tV_Measurements.selectionModel().selectedIndexes()
        if selectedIndexes:
            parentIndex = selectedIndexes[0]
        else:
            parentIndex = QtCore.QModelIndex()
        self.tv_model.insertItem(parentIndex, ["New Item"])

    def add_item_below_last_child(self, name="New Item", data=None):
        rootIndex = QtCore.QModelIndex()
        if data is None:
            self.tv_model.insertDict(rootIndex,
                {"FIDs": ["0°", "90°", "180°", "270°"],
                 "IQ-FID": ["I", "Q"],
                 "Spectrum": ["Default"]
                },
                name)
        else:
            self.tv_model.insertDict(rootIndex, data, name)

    def save_spectrum(self):
        """
        Save the spectrum to a file.
        """
        if not self.has_spectrum():
            return
        default_filename = self.data.filename.replace('.npy', '_spec.dat')

        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Spectrum",default_filename,
            filter="Spectrum files (*_spec.dat);;All files (*)",
            )
        s = spectrum.Spectrum(
            self.data.spectrum.x * 1.0e-6 + self.data.lo_frequency,
            self.data.spectrum.y)

        if filename:
            # self.data.spectrum.save(filename)
            s.save(filename)

    def create_menu(self):
        """
        Creates the menu for the main widget
        """
        ActOpen = QtGui.QAction("&Load Measurement (4 phases)", self)
        #ActLoad.setShortcut("Ctrl+L")
        ActOpen.setShortcuts(QtGui.QKeySequence.Open)
        ActOpen.setStatusTip("Load Measurement")
        ActOpen.triggered.connect(self.load_measurement)

        ActSave = QtGui.QAction("&Save Spectrum", self)
        #ActSave.setShortcut("Ctrl+L")
        ActSave.setShortcuts(QtGui.QKeySequence.Save)
        ActSave.setStatusTip("Save Spectrum")
        ActSave.triggered.connect(self.save_spectrum)

        CatOpen = QtGui.QAction("&Load Catalog", self)
        #ActLoad.setShortcut("Ctrl+L")
        # CatOpen.setShortcuts(QtGui.QKeySequence.Open)
        CatOpen.setStatusTip("Load Catalog")
        CatOpen.triggered.connect(self.load_catalog)

        AnaOpen = QtGui.QAction("&Load Analysis", self)
        AnaOpen.setStatusTip("Load Analysis")
        AnaOpen.triggered.connect(self.open_line_table_data)

        AnaSave = QtGui.QAction("&Save Analysis", self)
        AnaSave.setStatusTip("Save Analysis")
        AnaSave.triggered.connect(self.save_line_table_data)

        Assign = QtGui.QAction("&Assign Transitions", self)
        Assign.setStatusTip("Assign Transitions")
        Assign.triggered.connect(self.assign_transitions)

        ExportLin = QtGui.QAction("&Export Lines to lin-file", self)
        ExportLin.setStatusTip("Export Lines to lin-file")
        ExportLin.triggered.connect(self.export_lin_file)
        
        mainMenu = self.menuBar()
        fileMenu = mainMenu.addMenu('&File')
        fileMenu.addAction(ActOpen)
        fileMenu.addAction(ActSave)
        fileMenu.addAction(CatOpen)
        fileMenu.addAction(AnaOpen)
        fileMenu.addAction(AnaSave)
        
        AssMenue = mainMenu.addMenu('&Assign')
        AssMenue.addAction(Assign)
        AssMenue.addAction(ExportLin)

        AutoFit = QtGui.QAction("&Automated line fit ...", self)
        AutoFit.setStatusTip("Find and fit all lines of the selected measurement")
        AutoFit.triggered.connect(self.auto_fit_lines)
        FitMenu = mainMenu.addMenu('F&it')
        FitMenu.addAction(AutoFit)


    def calculate_spectrum(self):
        if not self.has_iq():
            return

        self.data.tstart = float(self.dSB_StartTime.value())
        self.data.tstop = float(self.dSB_StopTime.value())
        self.data.raise_time = float(self.dSB_RaiseTime.value())
        self.data.fall_time = float(self.dSB_FallTime.value())

        self.data.lo_frequency = float(self.dSB_LOFrequency.value())
        self.data.window_function = self.cB_WindowFunction.currentText()
        self.data.tau = float(self.dSB_Tau.value())

        print("LO Frequency: ", self.data.lo_frequency, type(self.data.lo_frequency))

        self.data.calculate_spectrum()
        self.plot_spectrum()

        self.data.calculate_spectrum_sim()
        self.plot_spectrum_sim()
        self.data.calculate_spectrum_lines()
        self.plot_spectrum_lines()
        self.plot_residual()

    def show_spectrum(self):
        self.FID.setLabel('bottom', 'Frequency', 'Hz')
        self.FID.setLabel('left', 'Intensity', 'V')
        for p in self.plt_fids.values():
            p.hide()
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()

        self.plt_spectrum.show()
        self.plt_spectrum_sim.show()
        for plot in self.plt_lines.values():
            plot.show()
            print("Show Lines")

        self.plt_residual.show()
        self.plot_spectrum()

        

    def show_fids(self):

        self.FID.setLabel('bottom', 'Time', 's')
        self.FID.setLabel('left', 'Intensity', 'V')
        
        self.plt_iq_i.hide()
        self.plt_iq_q.hide()
        self.plt_spectrum.hide()
        self.plt_spectrum_sim.hide()
        self.plt_peaks.hide()

        for plot in self.plt_lines.values():
            plot.hide()
        self.plt_residual.hide()

        for p in self.plt_fids.values():
            p.show()

        # self.data.plot_fid_iq(pwidget=self.FID)

    def show_fid_iq(self):

        self.FID.setLabel('bottom', 'Time', 's')
        self.FID.setLabel('left', 'Intensity', 'V')
        for p in self.plt_fids.values():
            p.hide()
        self.plt_spectrum.hide()
        self.plt_peaks.hide()
        self.plt_spectrum_sim.hide()

        for plot in self.plt_lines.values():
            plot.hide()
        self.plt_residual.hide()

        self.plt_iq_i.show()
        self.plt_iq_q.show()

    def plot_spectrum(self):
        """
        Plots the spectrum of the selected measurement (with catalog lines
        cut out, if this has been selected).
        """
        if not self.has_spectrum():
            return
        connect = getattr(self.data, 'connection_spec', None)
        if connect is None or len(connect) != len(self.data.spectrum.x):
            connect = 'all'
        self.plt_spectrum.setData(
            x=self.data.spectrum.x + 1.0e6 * self.data.lo_frequency,
            y=self.data.spectrum.y,
            connect=connect)

    def plot_spectrum_sim(self):
        if self.has_data() and getattr(self.data, 'spectrum_sim', None) is not None:
            self.plt_spectrum_sim.setData(
            # self.plt_spectrum_sim = self.FID.plot(
                x = self.data.spectrum_sim.x + 1.0e6 * self.data.lo_frequency,
                y = self.data.spectrum_sim.y)
            # , pen='r')
            # self.plt_spectrum_sim.show()

    def plot_spectrum_lines(self):
        """
        Plot the fitted lines in the spectrum.
        """

        spectrum_lines = getattr(self.data, 'spectrum_lines', None) if self.has_data() else None
        if spectrum_lines is None:
            spectrum_lines = {}
        num_tags = len(spectrum_lines)

        # hide the lines of tags that are not present (anymore)
        for tag, plot in self.plt_lines.items():
            if tag not in spectrum_lines:
                plot.setData(x=[], y=[])

        # plot the simulated spectrum of the fitted / assigned lines
        if num_tags == 0:
            return

        for idx, tag in enumerate(spectrum_lines.keys()):
            if tag in self.plt_lines:
                self.plt_lines[tag].setData(
                    x = self.data.spectrum_lines[tag].x + 1.0e6 * self.data.lo_frequency,
                    y = self.data.spectrum_lines[tag].y
                )
                self.plt_lines[tag].show()
            else:
                self.plt_lines[tag] = self.FID.plot(
                    x = self.data.spectrum_lines[tag].x + 1.0e6 * self.data.lo_frequency,
                    y = self.data.spectrum_lines[tag].y,
                    pen=(idx, num_tags))

    def plot_residual(self):
        """
        Plot the residual of the spectrum.
        """

        if hasattr(self.data, 'spectrum') and hasattr(self.data, 'residual'):
            self.plt_residual.setData(
                x=self.data.residual.x + 1.0e6 * self.data.lo_frequency,
                y=-self.data.residual.y,
                pen=0.5)
                
    def plot_peaks(self):
        """
        Plot the peaks of the peak finder in the spectrum.
        """
        props = getattr(self.data, 'peakfinder_properties', None) if self.has_spectrum() else None
        if props is None or len(props.get('frequency', [])) == 0:
            self.plt_peaks.setData(x=[], y=[])
            return
        idx = np.array([np.abs(self.data.spectrum.x - freq).argmin() for freq in props['frequency']])
        self.plt_peaks.setData(
            x=self.data.spectrum.x[idx] + 1.0e6 * self.data.lo_frequency,
            y=self.data.spectrum.y[idx])

    def plot_fid(self, phases=None):
        """
        Plot the FID.
        """
        i = 1
        if phases is None:
            return
        phases = list(phases)

        for phase in phases:
            if phase not in self.plt_fids.keys():
                self.plt_fids[phase] = self.FID.plot(
                    self.data.fids[phase].x,
                    self.data.fids[phase].y,
                    pen=(i,len(phases)))
            else:
                self.plt_fids[phase].setData(
                    x=self.data.fids[phase].x,
                    y=self.data.fids[phase].y)
                self.plt_fids[phase].setPen((i,len(phases)))
            i += 1
        # remove phases that are not in the data
        for phase in list(self.plt_fids.keys()):
            if phase not in phases:
                self.FID.remove(self.plt_fids[phase])
                del(self.plt_fids[phase])


    def plot_fid_iq(self):
        """
        Plot the FID.
        """
        if not hasattr(self.data, 'fid_iq'):
            return
         
        self.plt_iq_i.setData(
            x=self.data.fid_iq.t,
            y=self.data.fid_iq.i)
        self.plt_iq_i.setPen((1,5))
        self.plt_iq_i.hide()

        self.plt_iq_q.setData(
            x=self.data.fid_iq.t,
            y=self.data.fid_iq.q,
            )
        self.plt_iq_q.setPen((2,5))
        self.plt_iq_q.hide()

        
    def select_viewer_object(self):
        """
        Select the object to be viewed in the plotwidget.
        """
        if self.cB_SelectViewerObject.currentText() == "Single FIDs":
            self.show_fids()
        elif self.cB_SelectViewerObject.currentText() == "IQ - FID":
            self.show_fid_iq()
        elif self.cB_SelectViewerObject.currentText() == "Spectrum":
            self.show_spectrum()
            self.show_peaks()

    # Catalog Model / Treatment
    def update_catalog_table(self):

        # empty the table
        idx = self.cB_SelectCatalog.currentIndex()
        if idx >= 0:
            self.catModel.removeRows(0, self.catModel.rowCount())

            # for pidx, peak in enumerate(self.catalogs['calc_freqs'][idx]):
            for pidx, trans in enumerate(self.catalogs['transitions'][idx]):
                self.catModel.insertRow(
                    self.catModel.rowCount(),
                    [1, pidx,
                     float(trans.calc_freq),
                     np.log10(float(trans.intensity)),
                     trans.qn_up.cat_str(),
                     trans.qn_low.cat_str(),
                     ])
                
    def add_stick_diagram(self, idx):
        """
        Add a stick diagram to the plot.
        """
        freqs = np.array([float(trans.calc_freq) * 1.0e6 for trans in self.catalogs['transitions'][idx]])
        intensities = np.array([float(trans.intensity) for trans in self.catalogs['transitions'][idx]])

        print("Number of transitions: ", len(freqs), len(intensities))

        # there have been issues with the bargraphitem, so the regular plot is used and y=0 values are added and
        # only every second connection is drawn

        #bars = pg.BarGraphItem(x=freqs, height=intensities * 1.0e9, width = 1000.0, pen='r', brush='b')
        #self.plt_catalogs[idx] = bars
        #self.FID.addItem(bars)
        x = np.zeros(2 * len(freqs))
        y = np.zeros(2 * len(freqs))
        connection = np.zeros(2 * len(freqs))
        x[0::2] = freqs
        x[1::2] = freqs
        # y[0::2] = 0
        y[1::2] = intensities
        # connection[0::2] = 0
        connection[::2] = 1

        try:
            scale = self.expSB_CatalogScale.value()
        except Exception as e:
            print(e)
            scale = 1.0

        self.plt_catalogs[idx] = self.FID.plot(x=x, y=y*scale, connect=connection, pen=(idx, len(self.catalogs['transitions'])))

    def update_stick_diagram(self):
        """
        Update the stick diagram in the plot.
        """

        idx = self.cB_SelectCatalog.currentIndex()
        if idx < 0:
            return

        freq_from = self.dSB_CatalogFreqFrom.value()
        freq_to = self.dSB_CatalogFreqTo.value()
        min_intensity = 10**self.dSB_CatalogMinIntensity.value()

        calc_freqs = self.catalogs['calc_freqs'][idx]
        selected = ((calc_freqs > freq_from) & (calc_freqs < freq_to)
                    & (self.catalogs['intensities'][idx] > min_intensity))
        freqs = calc_freqs[selected].astype(float) * 1.0e6
        intensities = self.catalogs['intensities'][idx][selected]

        print("Number of transitions: ", len(freqs), len(intensities))

        # self.plt_catalogs[idx].setOpts(x=freqs, height=intensities)

        x = np.zeros(2 * len(freqs))
        y = np.zeros(2 * len(freqs))
        connection = np.zeros(2 * len(freqs))
        x[0::2] = freqs
        x[1::2] = freqs
        # y[0::2] = 0
        y[1::2] = intensities
        # connection[0::2] = 0
        connection[::2] = 1

        try:
            scale = self.expSB_CatalogScale.value()
        except:
            scale = 1.0

        self.plt_catalogs[idx].setData(x=x, y=y*scale, connect=connection)
        
        # cutout catalog lines from spectrum
        cutout_lines = self.cB_CatalogCutoutLines.isChecked()
        cutout_width = self.dSB_CatalogCutoutWidth.value() * 1.0e6

        if not self.has_spectrum():
            return
        if cutout_lines is False:
            self.data.connection_spec = None
            self.plot_spectrum()
            return

        # remove the ranges [f - width/2, f + width/2) around the catalog lines
        x_abs = self.data.spectrum.x + 1.0e6 * self.data.lo_frequency
        idx1 = nearest_index(x_abs, freqs - 0.5 * cutout_width)
        idx2 = nearest_index(x_abs, freqs + 0.5 * cutout_width)
        delta = np.zeros(len(x_abs) + 1, dtype=int)
        valid = idx2 > idx1
        np.add.at(delta, idx1[valid], 1)
        np.add.at(delta, idx2[valid], -1)
        self.data.connection_spec = (np.cumsum(delta[:-1]) == 0).astype(int)

        self.plot_spectrum()

       
    def read_default_parameters(self):
        """
        Copies the start values (and lock states) of the fit parameters from
        the GUI to the selected measurement.
        """
        if not self.has_data():
            return
        self.data.default_parameters = {
            'frequency': 0.0,  # will be replaced by the peak frequency
            'frequency_locked': self.cB_fixFrequency.isChecked(),
            'splitting': self.dSB_Splitting.value() * 1.0e6,
            'splitting_locked': self.cB_fix_Splitting.isChecked(),
            'tau': self.dSB_tau.value(),
            'tau_locked': self.cB_fixTau.isChecked(),
            'tau2': self.dSB_tau2.value(),
            'tau2_locked': self.cB_fixTau2.isChecked(),
            'amplitude_i_peak1': self.dSB_AmplitudePeak1_i.value(),
            'amplitude_i_peak1_locked': self.cB_fixAmplitudePeak1_i.isChecked(),
            'amplitude_i_peak2': self.dSB_AmplitudePeak2_i.value(),
            'amplitude_i_peak2_locked': self.cB_fixAmplitudePeak2_i.isChecked(),
            'dt_i_peak1': self.dSB_dtPeak1_i.value(),
            'dt_i_peak1_locked': self.cB_fix_dtPeak1_i.isChecked(),
            'dt_i_peak2': self.dSB_dtPeak2_i.value(),
            'dt_i_peak2_locked': self.cB_fix_dtPeak2_i.isChecked(),
            'amplitude_q_peak1': self.dSB_AmplitudePeak1_q.value(),
            'amplitude_q_peak1_locked': self.cB_fixAmplitudePeak1_q.isChecked(),
            'amplitude_q_peak2': self.dSB_AmplitudePeak2_q.value(),
            'amplitude_q_peak2_locked': self.cB_fixAmplitudePeak2_q.isChecked(),
            'dt_q_peak1': self.dSB_dtPeak1_q.value(),
            'dt_q_peak1_locked': self.cB_fix_dtPeak1_q.isChecked(),
            'dt_q_peak2': self.dSB_dtPeak2_q.value(),
            'dt_q_peak2_locked': self.cB_fix_dtPeak2_q.isChecked(),
            }

    def fit_peaks(self):
        """
        Fit the peaks in the fit table one after the other.
        """
        if not self.has_iq():
            return
        self.read_default_parameters()
        self.read_fit_settings()
        self.data.fit_peaks(fitResidual=self.cB_fitResidual.isChecked())
        self.show_merged_peaks()
        self.update_fit_table()
        self.plot_spectrum_sim()

    def fit_multi_peaks(self):
        """
        Fit all peaks in the fit table simultaneously.
        """
        if not self.has_iq():
            return
        self.read_default_parameters()
        self.read_fit_settings()
        self.data.fit_multi_peaks(fitResidual=self.cB_fitResidual.isChecked())
        self.show_merged_peaks()
        self.update_fit_table()
        self.plot_spectrum_sim()

    def show_merged_peaks(self):
        num = getattr(self.data, 'num_merged_peaks', 0) if self.has_data() else 0
        if num:
            self.statusBar().showMessage(
                "%d peaks were removed from the fit table: other Doppler component or "
                "image of a stronger peak" % num, 10000)

    def auto_fit_lines(self):
        """
        Automated fit of all lines of the selected measurement (in a
        background thread). The lines are added to the line table.
        """
        if not self.has_iq() or not self.has_spectrum():
            QtWidgets.QMessageBox.warning(self, "Automated line fit", "No I/Q data available.")
            return
        settings = self.autofit_settings_dialog()
        if settings is None:
            return
        settings, keep_lines = settings

        known = []
        if keep_lines:
            known = [[float(v) for v in row[1:13]] for row in self.line_data
                     if all(v is not None for v in row[1:13])]

        fid_iq = self.data.fid_iq
        self._autofit_measurement = self.data
        self._autofit_worker = AutofitWorker(
            np.array(fid_iq.t), np.array(fid_iq.i), np.array(fid_iq.q),
            self.data.tstart * 1.0e-6, self.data.tstop * 1.0e-6, settings, known)
        dialog = QtWidgets.QProgressDialog("Automated line fit", "Cancel", 0, 1000, self)
        dialog.setWindowTitle("Automated line fit")
        modality = getattr(QtCore.Qt, 'WindowModal', None)
        if modality is None:
            modality = QtCore.Qt.WindowModality.WindowModal
        dialog.setWindowModality(modality)
        dialog.setMinimumDuration(0)
        dialog.setValue(0)
        self._autofit_dialog = dialog

        def cancel():
            self._autofit_worker.cancel_requested = True
            dialog.setLabelText("cancelling (the lines found so far are kept) ...")

        def progress(fraction, message):
            if dialog.wasCanceled() and not self._autofit_worker.cancel_requested:
                cancel()
            if not self._autofit_worker.cancel_requested:
                dialog.setLabelText(message)
                dialog.setValue(min(999, int(1000 * fraction)))  # 1000 would close the dialog

        dialog.canceled.connect(cancel)
        self._autofit_worker.progress.connect(progress)
        self._autofit_worker.done.connect(self.auto_fit_done)
        self._autofit_worker.start()

    def autofit_settings_dialog(self):
        """
        Dialog for the settings of the automated fit.

        :returns: (settings, keep_lines) or None if cancelled
        """
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Automated line fit")
        form = QtWidgets.QFormLayout(dialog)

        def spin(value, minimum, maximum, decimals, step, suffix=""):
            box = QtWidgets.QDoubleSpinBox(dialog)
            box.setRange(minimum, maximum)
            box.setDecimals(decimals)
            box.setSingleStep(step)
            box.setSuffix(suffix)
            box.setValue(value)
            return box

        x_max = float(np.max(np.abs(self.data.spectrum.x))) * 1.0e-6
        f_min = spin(50.0, 0.0, x_max, 1, 10.0, " MHz")
        f_max = spin(min(4950.0, x_max), 0.0, x_max, 1, 10.0, " MHz")
        threshold = spin(6.0, 2.0, 1000.0, 1, 0.5)
        threshold.setToolTip("Doublet matched filter relative to the local noise level")
        min_sig = spin(6.0, 2.0, 1000.0, 1, 0.5)
        min_sig.setToolTip("Minimum significance of the fitted amplitudes")
        splitting = spin(self.dSB_Splitting.value() * 1.0e3, 1.0, 2000.0, 1, 5.0, " kHz")
        tau = spin(self.dSB_tau.value(), 1.0, 1.0e8, 0, 1.0e4, " 1/s")
        estimate = QtWidgets.QCheckBox("determine splitting and decay from the strongest lines", dialog)
        estimate.setChecked(True)
        envelope = QtWidgets.QComboBox(dialog)
        envelope.addItems(["exp(-tau t - tau2 t^2)", "stretched exp(-(tau t)^beta), global beta"])
        envelope.setCurrentIndex(self.cB_Envelope.currentIndex())
        beta = spin(self.dSB_Beta.value(), 0.1, 3.0, 3, 0.01)
        beta.setToolTip("start value (determined from the strongest lines if the option above is set)")
        vary_tau2 = QtWidgets.QCheckBox("use tau2 (quadratic decay term)", dialog)
        sideband_split = QtWidgets.QCheckBox("sideband of strong lines from the Doppler splitting", dialog)
        sideband_split.setToolTip(
            "The splitting is proportional to the transition frequency (LO +- |IF|); strong lines are\n"
            "refitted with free splitting and the sideband that fits better is taken (if the\n"
            "difference is > 3 sigma). Otherwise the amplitudes of the sideband spectra decide.")
        keep = QtWidgets.QCheckBox("keep the lines of the line table (they are subtracted first)", dialog)
        keep.setChecked(len(self.line_data) > 0)
        max_lines = QtWidgets.QSpinBox(dialog)
        max_lines.setRange(1, 100000)
        max_lines.setValue(2000)

        form.addRow("|IF| from", f_min)
        form.addRow("|IF| to", f_max)
        form.addRow("detection threshold", threshold)
        form.addRow("minimum significance", min_sig)
        form.addRow("splitting (start value)", splitting)
        form.addRow("tau (start value)", tau)
        form.addRow(estimate)
        form.addRow("envelope", envelope)
        form.addRow("beta (start value)", beta)
        form.addRow(vary_tau2)
        form.addRow(sideband_split)
        form.addRow(keep)
        form.addRow("maximum number of lines", max_lines)
        form.addRow(QtWidgets.QLabel("band width of the fits: %.2f MHz (Fit Properties)"
                                     % self.dSB_FitBandwidth.value()))
        buttons = QtWidgets.QDialogButtonBox(dialog)
        buttons.addButton("Start", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole
                          if hasattr(QtWidgets.QDialogButtonBox, 'ButtonRole')
                          else QtWidgets.QDialogButtonBox.AcceptRole)
        buttons.addButton("Cancel", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole
                          if hasattr(QtWidgets.QDialogButtonBox, 'ButtonRole')
                          else QtWidgets.QDialogButtonBox.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        self._autofit_settings_dialog = dialog  # for tests

        run = dialog.exec() if hasattr(dialog, 'exec') else dialog.exec_()
        if not run:
            return None
        settings = fid_autofit.default_settings(
            freq_min=f_min.value() * 1.0e6, freq_max=f_max.value() * 1.0e6,
            detection_threshold=threshold.value(), min_significance=min_sig.value(),
            splitting=splitting.value() * 1.0e3, tau=tau.value(),
            estimate_global=estimate.isChecked(),
            vary_tau2=vary_tau2.isChecked() and envelope.currentIndex() == 0,
            envelope='stretched' if envelope.currentIndex() == 1 else 'quadratic', beta=beta.value(),
            max_lines=max_lines.value(), bandwidth=self.dSB_FitBandwidth.value() * 1.0e6,
            sideband_from_splitting=sideband_split.isChecked(),
            lo_frequency=self.data.lo_frequency * 1.0e6)
        return settings, keep.isChecked()

    def auto_fit_done(self, result):
        """Adds the lines of the automated fit to the line table."""
        if getattr(self, '_autofit_dialog', None) is not None:
            self._autofit_dialog.close()
            self._autofit_dialog = None
        if isinstance(result, Exception):
            log.error("automated fit failed: %s", result)
            QtWidgets.QMessageBox.warning(self, "Automated line fit", "The fit failed:\n%s" % result)
            return
        data = self._autofit_measurement
        self.autofit_result = result
        num_split = 0
        for line in result.lines:
            sign = getattr(line, 'sideband_splitting', 0)
            if sign:
                num_split += 1
            else:
                sign = data.sideband(line.values[0])
            values = fid_autofit._with_sign(line.values, sign)
            self.line_data.append(line_table.new_row(
                values, data.lo_frequency + 1.0e-6 * values[0], data.filename, data.lo_frequency))
        line_table.sort_rows(self.line_data)
        self.update_line_table()
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()
        glob = result.global_parameters
        message = ("%d lines found%s; splitting %.1f kHz, tau %.3g 1/s"
                   % (len(result.lines), " (cancelled)" if result.cancelled else "",
                      glob.splitting0 * 1.0e-3, glob.tau))
        if glob.beta is not None:
            # the manual fits use the same envelope
            message += ", beta %.3f" % glob.beta
            self.cB_Envelope.setCurrentIndex(1)
            self.dSB_Beta.setValue(glob.beta)
        if result.kappa is not None:
            message += ("; sideband from the splitting for %d lines (jet velocity %.0f m/s)"
                        % (num_split, 0.5 * result.kappa * 299792458.0))
        log.info(message)
        self.statusBar().showMessage(message, 20000)

    def read_fit_settings(self):
        """Copies fit method and band width from the GUI to the selected measurement."""
        if not self.has_data():
            return
        self.data.fit_method = 'fullband' if self.cB_FitMethod.currentIndex() == 1 else 'narrowband'
        self.data.fit_bandwidth = self.dSB_FitBandwidth.value() * 1.0e6
        self.data.fit_envelope = 'stretched' if self.cB_Envelope.currentIndex() == 1 else 'quadratic'
        self.data.fit_beta = self.dSB_Beta.value()

    def copy_fit_to_analysis(self):
        """
        Copy fitted peaks to the analysis/line - view.
        """
        if not self.has_spectrum() or 'parameters' not in self.data.fit_data.properties:
            return
        props = self.data.fit_data.properties
        fitted = [pidx for pidx, fp in enumerate(props.get('fit_parameter', [])) if fp is not None]
        if len(fitted) == 0:
            return
        for pidx in fitted:
            pars = props['parameters'][pidx]
            properties = {param.name: param.value for param in pars.params}

            fname = self.data.filename

            # make sure that all properties are present
            for prop in ['frequency', 'splitting', 'tau', 'tau2',
                         'amplitude_i_peak1', 'amplitude_i_peak2',
                         'dt_i_peak1', 'dt_i_peak2',
                         'amplitude_q_peak1', 'amplitude_q_peak2',
                         'dt_q_peak1', 'dt_q_peak2']:
                if prop not in properties.keys():
                    properties[prop] = None

            # check intensities of both sidebands to derive the transition frequency
            properties['trans_frequency'] = self.data.transition_frequency(properties['frequency'])

            values = [properties[name] for name in fit_fid.LINE_PARAMETER_NAMES]
            if 'beta' in properties:
                values.append(properties['beta'])  # stretched exponential
            self.line_data.append(line_table.new_row(
                values, properties['trans_frequency'], fname, self.data.lo_frequency))

        self.update_line_table()
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()
        # remove the fitted lines from the fit table, keep the ones not fitted yet
        keep = [pidx for pidx in range(len(props['frequency'])) if pidx not in fitted]
        if len(keep) == 0:
            self.data.fit_data.properties = {}
        else:
            for key in list(props.keys()):
                value = props[key]
                if isinstance(value, np.ndarray) and len(value) == len(props['frequency']):
                    props[key] = value[keep]
                elif isinstance(value, list) and len(value) == len(props['frequency']):
                    props[key] = [value[k] for k in keep]
        self.update_fit_table()

    def save_line_table_data(self):
        """
        Save the line table data to a file.
        """
        
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Line Table", "fid_line_analysis.csv",
            filter="Line files (*.csv);;All files (*)",
            )
        if not filename:
            return

        try:
            line_table.save_lines(filename, self.line_data)
        except Exception as e:
            log.exception("Could not save the line table")
            QtWidgets.QMessageBox.warning(self, "Save Line Table", "Could not save %s:\n%s" % (filename, e))

    def open_line_table_data(self):
        """
        Open a line table data file.
        """
        filename = self.open_file(
            title='Select Line Table File',
            filter='Line files (*.csv *.dat);;All files (*)',
            )
        if not filename:
            return

        try:
            rows, info = line_table.load_lines(filename)
        except Exception as e:
            log.exception("Could not load the line table")
            QtWidgets.QMessageBox.warning(self, "Open Line Table", "Could not read %s:\n%s" % (filename, e))
            return
        self.line_data = rows

        if info['format'] == 'legacy':
            msg = ("%s was written in the old format. The quantum numbers were "
                   "reconstructed (see column 'QN status'):\n\n"
                   "  ok: %d\n  repaired: %d\n  unresolved (left empty): %d\n\n"
                   "Load the catalogs and use 'Assign Transitions' to check the repaired "
                   "and unresolved lines. Save the table to convert it to the new format.\n\n"
                   "LO frequencies found: %s MHz"
                   % (os.path.basename(filename), info['ok'], info['repaired'],
                      info['unresolved'], ", ".join("%g" % lo for lo in info['lo_frequencies'])))
            QtWidgets.QMessageBox.information(self, "Open Line Table", msg)

        self.update_line_table()
        self.update_line_plot()
        self.plot_spectrum_lines()
        self.plot_residual()


class AutofitWorker(QtCore.QThread):
    """Runs fid_autofit.autofit in a background thread."""
    progress = QtCore.pyqtSignal(float, str)
    done = QtCore.pyqtSignal(object)

    def __init__(self, t, i, q, tstart, tstop, settings, known_lines):
        super(AutofitWorker, self).__init__()
        self.args = (t, i, q, tstart, tstop, settings, known_lines)
        self.cancel_requested = False

    def _progress(self, fraction, message):
        self.progress.emit(float(fraction), str(message))
        return not self.cancel_requested

    def run(self):
        t, i, q, tstart, tstop, settings, known = self.args
        try:
            result = fid_autofit.autofit(t, i, q, tstart, tstop, settings, known_lines=known,
                                         progress=self._progress)
        except Exception as e:  # reported in the GUI thread
            log.exception("automated fit failed")
            result = e
        self.done.emit(result)


class TableModel(QtCore.QAbstractTableModel):
    """
    General class to handle data in a table.
    """
    def __init__(self, data=None, header=None, checkableColumns=None):
        super(TableModel, self).__init__()
        self._items = [] if data == None else data
        self._header = header
        self._columns_floats = []
        self._columns_float_format = []
        
        if checkableColumns is None:
            checkableColumns = []
        elif isinstance(checkableColumns, int):
            checkableColumns = [checkableColumns]
        self.checkableColumns = set(checkableColumns)
    
    def setColumnFloat(self, column, format='{:.2f}'):
        self._columns_floats.append(column)
        self._columns_float_format.append(format)

    def setColumnCheckable(self, column, checkable=True):
        if checkable:
            self.checkableColumns.add(column)
        else:
            self.checkableColumns.discard(column)
        self.dataChanged.emit(
            self.index(0, column), self.index(self.rowCount() - 1, column))

    def rowCount(self, parent = QtCore.QModelIndex):
        return len(self._items)

    def columnCount(self, parent = QtCore.QModelIndex):
        return len(self._header)

    def flags(self, index):
        flags = QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsDropEnabled
        if index.column() in self.checkableColumns:
            # only this flag is required
            flags |= QtCore.Qt.ItemIsUserCheckable
        return flags

    def headerData(self, section, orientation, role):
        if role == QtCore.Qt.DisplayRole:
            if orientation == QtCore.Qt.Horizontal:
                return self._header[section]
            if orientation == QtCore.Qt.Vertical:
                return section + 1
        return None

    def data(self, index, role = QtCore.Qt.DisplayRole):
        if not index.isValid():
           return None
        if (role == QtCore.Qt.CheckStateRole and 
            index.column() in self.checkableColumns):
                value = self._items[index.row()][index.column()]
                return QtCore.Qt.Checked if value else QtCore.Qt.Unchecked
        elif (index.column() not in self.checkableColumns and 
            role in (QtCore.Qt.DisplayRole, QtCore.Qt.EditRole)):
                value = self._items[index.row()][index.column()]
                if value is None:
                    return ""
                if (index.column() in self._columns_floats):
                    return self._columns_float_format[self._columns_floats.index(index.column())].format(
                        self._items[index.row()][index.column()])
                else:
                    return self._items[index.row()][index.column()]
        else:
            return None

    def setData(self, index, value, role = QtCore.Qt.EditRole):
        if (role == QtCore.Qt.CheckStateRole and 
            index.column() in self.checkableColumns):
                self._items[index.row()][index.column()] = bool(value)
                self.dataChanged.emit(index, index)
                return True
        if value is not None and role == QtCore.Qt.EditRole:
            self._items[index.row()][index.column()] = value
            self.dataChanged.emit(index, index)
            return True
        return False

    def insertRow(self, position, row_data, parent=QtCore.QModelIndex()):
        self.beginInsertRows(parent, position, position)
        self._items.insert(position, row_data)
        self.endInsertRows()
        return True

    def removeRow(self, position, parent=QtCore.QModelIndex()):
        self.beginRemoveRows(parent, position, position)
        self._items.pop(position)
        self.endRemoveRows()
        return True

    def removeRows(self, row, count, parent=QtCore.QModelIndex()):
        if count <= 0:
            return True
        self.beginRemoveRows(parent, row, row + count - 1)
        del self._items[row:row + count]
        self.endRemoveRows()
        return True    

class TreeItem:
    def __init__(self, data, parent=None):
        self.parentItem = parent
        self.itemData = data
        self.childItems = []

    def appendChild(self, item):
        self.childItems.append(item)

    def child(self, row):
        return self.childItems[row]

    def childCount(self):
        return len(self.childItems)

    def columnCount(self):
        return len(self.itemData)

    def data(self, column):
        if column < len(self.itemData):
            return self.itemData[column]
        return None

    def parent(self):
        return self.parentItem

    def row(self):
        if self.parentItem:
            return self.parentItem.childItems.index(self)
        return 0

    def removeChild(self, position):
        if 0 <= position < len(self.childItems):
            self.childItems.pop(position)
            return True
        return False

class MeasurementsModel(QtCore.QAbstractItemModel):
    """
    Class to handle measurements organized in a treeview.
    """
    def __init__(self, data, headers, parent=None):
        super().__init__(parent)
        self.rootItem = TreeItem(headers)
        self.setupModelData(data, self.rootItem)

    def columnCount(self, parent):
        if parent.isValid():
            return parent.internalPointer().columnCount()
        return self.rootItem.columnCount()

    def data(self, index, role):
        if not index.isValid():
            return None
        if role == QtCore.Qt.DisplayRole:
            item = index.internalPointer()
            return item.data(index.column())
        if role == QtCore.Qt.UserRole:
            item = index.internalPointer()
            return item.data(index.column())
        return None


    def flags(self, index):
        if not index.isValid():
            return QtCore.Qt.NoItemFlags
        return QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsDragEnabled


    def supportedDropActions(self):
        return QtCore.Qt.CopyAction | QtCore.Qt.MoveAction

    def mimeTypes(self):
        return ['application/x-qabstractitemmodeldatalist']
        # return ['text/plain']

    def mimeData(self, indexes):
        mimeData = QtCore.QMimeData()
        encodedData = QtCore.QByteArray()
        stream = QtCore.QDataStream(encodedData, QtCore.QIODevice.WriteOnly)

        for index in indexes:
            if index.isValid():
                text = self.data(index, QtCore.Qt.UserRole)
                pindex = self.getUppermostParentBelowRoot(index)
                # determine the measurement index
                mid = pindex.row()

                if index == pindex:
                    # determine the type of spectrum
                    stype = 'All'
                    idx = 0
                elif pindex == index.parent():
                    # determine the type of spectrum
                    if text == 'FIDs':
                        stype = 'FID'
                        idx = 0 # take the first item
                    elif text == 'IQ-FID':
                        stype = 'IQ'
                        idx = 0 # take the first item
                    elif text == 'Spectrum':
                        stype = 'Spectrum'
                        idx = 0 # take the first item
                else:
                    ptext = self.data(index.parent(), QtCore.Qt.UserRole)
                    if ptext == 'FIDs':
                        stype = 'FID'
                        idx = index.row()
                    elif ptext == 'IQ-FID':
                        stype = 'IQ'
                        idx = index.row()
                    elif ptext == 'Spectrum':
                        stype = 'Spectrum'
                        idx = index.row() 
                    else:
                        stype = 'Unknown'
                        idx = 0                

                stream.writeInt32(mid)  # measurement index
                stream.writeInt32(idx)  # index of the spectrum
                stream.writeQVariant(stype)  # type of the spectrum
                stream.writeQVariant(text)  # text / name

        mimeData.setData('application/x-qabstractitemmodeldatalist', encodedData)
        # mimeData.setText(text)
        return mimeData



    def headerData(self, section, orientation, role):
        if orientation == QtCore.Qt.Horizontal and role == QtCore.Qt.DisplayRole:
            return self.rootItem.data(section)
        return None

    def index(self, row, column, parent):
        if not self.hasIndex(row, column, parent):
            return QtCore.QModelIndex()
        if not parent.isValid():
            parentItem = self.rootItem
        else:
            parentItem = parent.internalPointer()
        childItem = parentItem.child(row)
        if childItem:
            return self.createIndex(row, column, childItem)
        return QtCore.QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QtCore.QModelIndex()
        childItem = index.internalPointer()
        parentItem = childItem.parent()
        if parentItem == self.rootItem:
            return QtCore.QModelIndex()
        return self.createIndex(parentItem.row(), 0, parentItem)

    def rowCount(self, parent):
        if parent.column() > 0:
            return 0
        if not parent.isValid():
            parentItem = self.rootItem
        else:
            parentItem = parent.internalPointer()
        return parentItem.childCount()

    def setupModelData(self, data, parent):
        for key, values in data.items():
            parentItem = TreeItem([key], parent)
            parent.appendChild(parentItem)
            for value in values:
                childItem = TreeItem([value], parentItem)
                parentItem.appendChild(childItem)

    def getItemData(self, index):
        if not index.isValid():
            return None
        item = index.internalPointer()
        return item.data(index.column())

    def getUppermostParentBelowRoot(self, index):
        if not index.isValid():
            return None
        current = index
        parent = self.parent(current)
        while parent.isValid():
            current = parent
            parent = self.parent(current)
        return current

    def insertItem(self, parentIndex, itemData):
        parentItem = self.rootItem if not parentIndex.isValid() else parentIndex.internalPointer()
        position = parentItem.childCount()
        self.beginInsertRows(parentIndex, position, position)
        newItem = TreeItem(itemData, parentItem)
        parentItem.appendChild(newItem)
        self.endInsertRows()

    def insertDict(self, parentIndex, data, name="New Item"):
        parentItem = self.rootItem if not parentIndex.isValid() else parentIndex.internalPointer()
        position = parentItem.childCount()
        self.beginInsertRows(parentIndex, position, position)
        # newItem = TreeItem([list(data.keys())[0]], parentItem)
        newItem = TreeItem([name], parentItem)
        parentItem.appendChild(newItem)
        self.endInsertRows()

        for key, value in data.items():
            childItem = TreeItem([key], newItem)
            newItem.appendChild(childItem)
            if isinstance(value, dict):
                self.insertDict(self.index(newItem.row(), 0, parentIndex), value)
            else:
                for val in value:
                    grandChildItem = TreeItem([val], childItem)
                    childItem.appendChild(grandChildItem)

    def removeRow(self, row, parent=QtCore.QModelIndex()):
        parentItem = self.rootItem if not parent.isValid() else parent.internalPointer()
        self.beginRemoveRows(parent, row, row)
        parentItem.removeChild(row)
        self.endRemoveRows()
        return True

if __name__ == '__main__':
    # monkey-patch the system exception hook so that it doesn't totally crash
    sys._excepthook = sys.excepthook

    def exception_hook(exctype, value, traceback):
        sys._excepthook(exctype, value, traceback)
    sys.excepthook = exception_hook

    # define GUI elements
    #QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_X11InitThreads)
    qApp = QtWidgets.QApplication(sys.argv)
    mainGUI = FIDViewerGUI()

    # parse arguments
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-d", "--debug", action='store_true',
        help="whether to add extra print messages to the terminal")
    parser.add_argument("-c", "--config", help="a file from which to load settings")
    args = parser.parse_args()
    if args.debug:
        log.debug("debugging was been activated")
        mainGUI.debugging = True
    if args.config and os.path.isfile(args.config):
        # mainGUI.settingsLoad(filename=args.config)
        pass

    # start GUI
    mainGUI.show()
    
    qApp.exec_()
    qApp.deleteLater()
    sys.exit()
