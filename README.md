# AstroChemSchool
# QtFit: quick start

QtFit is our line-analysis software for the lab tutorial. **Nothing needs to be installed**: just download the version for your computer and run it. **SPFIT** and **SPCAT** are included.

## 1. Download

Go to the [**Releases page**](https://github.com/vlattanzi/AstroChemSchool/releases), open the latest release, and download the file for your system under **Assets**:

| System | File |
|---|---|
| Windows 10/11 | `QtFit-windows-x64.zip` |
| macOS, Apple Silicon (M1/M2/M3/M4) | `QtFit-macos-arm64.zip` |
| macOS, Intel | `QtFit-macos-intel.zip` |
| Linux (x86-64) | `QtFit-linux-x64.tar.gz` |

Not sure which Mac you have? Apple menu > **About This Mac**. "Chip: Apple M..." means Apple Silicon; "Processor: Intel..." means Intel.

## 2. Start it

### Windows
1. Right-click the zip > **Extract All**.
2. Open the `QtFit` folder and double-click `QtFit.exe`.
3. If Windows shows a blue "protected your PC" window, click **More info** > **Run anyway**.

### macOS
1. Double-click the zip to unpack it. You get `QtFit.app`; move it to Applications or the Desktop.
2. The first time, **right-click** the app > **Open** > **Open**.
3. If macOS still refuses ("damaged" or "cannot be verified"), open **Terminal** and run
   `xattr -dr com.apple.quarantine ~/Downloads/QtFit.app`
   (change the path if the app is somewhere else), then open the app again.

### Linux
```
tar -xzf QtFit-linux-x64.tar.gz
./QtFit/QtFit
```
If it does not start, run `chmod +x QtFit/QtFit` first.

## Tips
- **The first start can take 10-30 seconds** (the program builds a font cache). Later starts are faster.
- Use an external mouse rather than the laptop trackpad.
- If something does not work, start the program from a terminal (macOS: `~/Downloads/QtFit.app/Contents/MacOS/QtFit`; Linux: `./QtFit/QtFit`) and send me the text that appears, together with your operating system.
