Building a PyQt-based EXE on Windows
====================================

Setting up the Environment
--------------------------

- download/install "microsoft c++ redist 2015 x86" (13MB)

- download/install "python 3.7.0 windows x86 exe" (25MB)
	- install for all users
	- add to path and include extra env vars
	- install to C:\Python37
	- skip debugging business

- upgrade pip:

    `> python -m pip install --upgrade pip`

- install package dependencies:

    `> pip install scipy numpy astropy`

    `> pip install PyQt5 PyQtWebEngine pyqtgraph`

    `> pip install matplotlib requests pyyaml`

- for vamdclib, launch qtfit and then try the vamdc list, clone it via the message, and then:

    `> (from vamdclib) pip install .`

- install pyinstaller:

    `> pip install pyinstaller`

- check qtfit, to make sure it runs correctly:

    `> (from GUIs) python qtfit.py`


Building the Program Directory
------------------------------

- build it using predefined *.spec file

    `> pyinstaller qtfit.spec`

    - preferred
    - yields both qtfit.exe and profitter.exe
    - does not require copying over additional data files
    - may require editing..

- build for each executable

    `> (from root pyLabSpec) pyinstaller pyLabSpec\Scripts\qtfit.py`

    `> (from root pyLabSpec) pyinstaller pyLabSpec\Scripts\profitter.py`

    - some modules require `--hidden-import` specifications
    - additional resource files must be manually copied
    - this was used to generate the *.spec file

- test it:

    `> dist\qtfit\qtfit.exe`

- troubleshooting
	- if you see an error like `"no module named 'numpy.random.common'"`, add an argument to the pyinstaller above as `"--hidden-import numpy.random.common"`
	- if your code expects an additional resource file relative to `__file__`, then consider instead (or in additional) a path relative to `os.path.realpath(sys.argv[0]))`, which is the base directory of the subdirectory built in "dist"
	- if you see an error stating something like `'could not find or load the Qt platform plugin ”windows"'`, then copy PyQt5's "platforms" directory (e.g. `C:\Python35\Lib\site-packages\PyQt5\plugins\platforms`) to the new subdirectory built under "dist"

- tips
    - both qtfit and profitter can be built separately, and the "extra" files from profitter can be copied to the same directory as qtfit


Create the Installer (optional)
-------------------------------

- download the Nullsoft Scriptable Install System (NSIS)

- create a new directory `"nsis"` (or move into the `dist` from above) and this will be the working directory to build the installer

- if using a new directory, copy/move the built subdirectory from `dist` (hereon referred to as the `qtfit` subdirectory)

- copy the LICENSE file to the `qtfit` subdirectory, if not already present

- copy the NSIS script from `.../pyLabSpec/Scripts/pyinstaller_to_nsis.nsi`

- check/fix the path of the files to so it sees the `qtfit` subdirectory

- compile the NSIS script

    `> makensis.exe pyinstaller_to_nsis.nsi`




