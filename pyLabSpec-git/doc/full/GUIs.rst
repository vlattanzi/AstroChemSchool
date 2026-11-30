GUIs package
============

About 
-------------
This package provides a number of interfaces used to control experiments within
the CAS laboratories, as well as a number of interfaces used for plotting,
analyzing, or processing laboratory data.

The GUIs (Graphical User Interfaces) primarily leverage the Qt framework, which
is free (for non-commercial use) and available on many platforms (i.e. Windows,
macOS, Linux, etc..).

It might be useful to provide a basic overview for how a Qt program may be used
to launch a main window and then possibly a number of threads, as well as some
signals and slots for their communication:

.. graphviz::
    :name: sphinx.ext.graphviz
    :caption: Qt Threads and Signals/Slots
    :alt: How Qt threads and signals/slots might work
    :align: center

    digraph basicui {
        label="Main UI Thread vs Signals/Slots vs Subthreads"
        
        subgraph InOut{
            node[shape=star, style=filled]
            mainui [label="Main\nUI", fillcolor=green]
        }
        subgraph functions{
            node[shape=box, color=green]
            function1 [label="namedFunction1()"]
            function2 [label="namedFunction2()"]
            function3 [label="namedFunctionThatIsASlot()"]
        }
        subgraph threads{
            node[shape=Mrecord, style=filled, fillcolor=lightblue]
            mainthread [label="main\nthread"]
            subthread1 [label="subthread 1\n(repeating timer)"]
            subthread2 [label="subthread 2\n(single-shot)"]
        }

        mainui -> mainthread

        mainthread -> mainthread [label="loop over all\ninputs/actions/updates"]
        mainthread -> subthread1
        mainthread -> subthread2 [label="e.g. user invokes a secondary task"]

        subthread1 -> function1 [label="every 50ms"]
        function1 -> mainthread [style=dashed, label="signal1.emit()"]
        mainthread -> function3 [style=dashed, label="invoked from signal1"]

        subthread2 -> function2
    }


GUIs.DateAxisItem module
------------------------

.. automodule:: GUIs.DateAxisItem
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.Dialogs module
-------------------

.. automodule:: GUIs.Dialogs
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.Widgets module
-------------------

.. automodule:: GUIs.Widgets
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.casac_gui module
---------------------

The CASAC GUI is used to control the CASAC experiment.

A basic scan functions as follows:

.. graphviz::
    :name: sphinx.ext.graphviz
    :caption: A Basic CASAC (or CASJet) Scan
    :alt: Flow diagram of a basic scan (CASAC and Jet GUIs)
    :align: center

    digraph basicscan {
        label="Basic Scan (CASAC)"

        subgraph cluster_legend{
            label="LEGEND"
            rankdir=TB
            threads [shape=Mrecord, style=filled, fillcolor=lightblue]
            decision [shape=diamond, label="logical\ndecision"]
            function [shape=box, label="namedFunction()", color=green]
            process [label="general process"]
        }
        
        subgraph InOut{
            node[shape=star, style=filled]
            start [fillcolor=green]
            end [fillcolor=red]
        }
        subgraph cluster_startscan{
            label="self.scanStart()"
            color=green
            rankdir=TB
            checkinstruments [shape=box, label="self.checkInstruments()", color=green]
            setinputs [label="set up input parameters"]
        }
        subgraph cluster_scanloop{
            label="self.scanRunFreqLoop()"
            color=green
            rankdir=TB
            scanloop [label="begin loop up/down\nfrequency list"]
            if_stop [shape=diamond, label="if scan is\nstopped"]
            setfreq [label="set current frequency"]
            freqdelay [label="pause for step delay"]
            readlockin [label="read from lockin"]
            updatedata [shape=box, label="self.scanUpdateData()", color=green]
        }
        subgraph logic{
            node[shape=diamond]
        }
        subgraph functions{
            node[shape=box, color=green]
            updateplot [label="self.timerScanUpdatePlot()"]
        }
        subgraph threads{
            node[shape=Mrecord, style=filled, fillcolor=lightblue]
            threadscanloop [label="{<f0> thread | <f1> name: self.scanThread\ncallback: self.scanRunFreqLoop()\ncontinuous: no}"]
            threadupdateplot [label="{<f0> thread | <f1> name: self.timerScanUpdatePlot\ncallback: self.scanPlotUpdate()\ncontinuous: yes}"]
        }
        
        start -> checkinstruments
        start -> threadupdateplot
        
        checkinstruments -> setinputs
        setinputs -> threadscanloop
        threadscanloop -> scanloop
        
        scanloop -> if_stop
        if_stop -> setfreq [label="no"]
        if_stop -> end [label="yes"]
        setfreq -> freqdelay
        freqdelay -> readlockin
        readlockin -> updatedata
        updatedata -> scanloop
        
        setinputs -> threadupdateplot [label="update timer rate"]
        threadupdateplot -> updateplot [label="every 50-500ms\n(based on length of scan)"]
    }

Alternatively, a series of scans can be programmed into the GUI, and this is referred to as a batch scan:

.. graphviz::
    :name: sphinx.ext.graphviz
    :caption: A Batch Scan for CASAC (or CASJet)
    :alt: Flow diagram of a batch scan (CASAC and Jet GUIs)
    :align: center

    digraph basicscan {
        label="Batch Scans (CASAC)"

        subgraph cluster_legend{
            label="LEGEND"
            rankdir=TB
            threads [shape=Mrecord, style=filled, fillcolor=lightblue]
            decision [shape=diamond, label="logical\ndecision"]
            function [shape=box, label="namedFunction()", color=green]
            process [label="general process"]
        }
        
        subgraph InOut{
            node[shape=star, style=filled]
            start [fillcolor=green]
            end [fillcolor=red]
        }
        subgraph cluster_startbatch{
            label="self.batchStart()"
            color=green
            rankdir=TB
            checkinstruments [shape=box, label="self.checkInstruments()", color=green]
            checkinputs [label="loop all scans and\ncheck their inputs"]
        }
        subgraph cluster_batchloop{
            label="self.batchRunLoop()"
            color=green
            rankdir=TB
            batchloop [label="begin loop through\neach batch entry"]
            if_batchfinished [shape=diamond, label="if batch scans\nare finished"]
            setinputs [label="set inputs for\nnext scan"]
        }
        subgraph cluster_scanloop{
            label="self.scanRunFreqLoop()"
            color=green
            rankdir=TB
            scanloop [label="begin loop up/down\nfrequency list"]
            if_stop [shape=diamond, label="if scan is\nstopped"]
            setfreq [label="set current frequency"]
            freqdelay [label="pause for step delay"]
            readlockin [label="read from lockin"]
            updatedata [shape=box, label="self.scanUpdateData()", color=green]
            if_iterlimit [shape=diamond, label="if iteration\nlimit reached"]
        }
        subgraph logic{
            node[shape=diamond]
        }
        subgraph functions{
            node[shape=box, color=green]
            updateplot [label="self.timerScanUpdatePlot()"]
        }
        subgraph threads{
            node[shape=Mrecord, style=filled, fillcolor=lightblue]
            threadbatchloop [label="{<f0> thread | <f1> name: self.batchLoopThread\ncallback: self.batchRunLoop()\ncontinuous: no}"]
            threadupdateplot [label="{<f0> thread | <f1> name: self.timerScanUpdatePlot\ncallback: self.scanPlotUpdate()\ncontinuous: yes}"]
        }
        
        start -> checkinstruments
        start -> threadupdateplot
        
        checkinstruments -> checkinputs
        checkinputs -> threadbatchloop
        threadbatchloop -> batchloop
        batchloop -> if_batchfinished
        if_batchfinished -> setinputs [label="no"]
        if_batchfinished -> end [label="yes"]
        setinputs -> scanloop
        
        scanloop -> if_stop
        if_stop -> setfreq [label="no"]
        if_stop -> batchloop [label="yes"]
        setfreq -> freqdelay
        freqdelay -> readlockin
        readlockin -> updatedata
        updatedata -> if_iterlimit

        if_iterlimit -> scanloop [label="no"]
        if_iterlimit -> batchloop [label="yes"]
        
        threadupdateplot -> updateplot [label="every 50-500ms\n(based on length of scan)"]
    }


.. automodule:: GUIs.casac_gui
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.casac_sensorviewer module
------------------------------

.. automodule:: GUIs.casac_sensorviewer
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.dmm module
---------------

.. automodule:: GUIs.dmm
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.jet_gui module
-------------------

.. automodule:: GUIs.jet_gui
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.profitter module
---------------------

.. automodule:: GUIs.profitter
    :members:
    :undoc-members:
    :show-inheritance:

GUIs.qtfit module
-----------------

.. automodule:: GUIs.qtfit
    :members:
    :undoc-members:
    :show-inheritance:


Module contents
---------------

.. automodule:: GUIs
    :members:
    :undoc-members:
    :show-inheritance:
