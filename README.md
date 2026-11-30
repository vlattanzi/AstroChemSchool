# AstroChemSchool
# QtFit: quick start

Download the file for your system from the **Releases** page of this repository. Nothing else needs to be installed.

| System | File |
|---|---|
| Windows 10/11 | `QtFit-windows-x64.zip` |
| macOS, Apple Silicon (M1/M2/M3/M4) | `QtFit-macos-arm64.zip` |
| macOS, Intel | `QtFit-macos-intel.zip` |
| Linux (x86-64) | `QtFit-linux-x64.tar.gz` |

Not sure which Mac you have? Apple menu > About This Mac. "Chip: Apple M..." means Apple Silicon; "Processor: Intel..." means Intel.

## Windows
1. Right-click the zip > **Extract All**.
2. Open the `QtFit` folder and double-click `QtFit.exe`.
3. If Windows shows a blue "protected your PC" window, click **More info** > **Run anyway**.

## macOS
1. Double-click the zip to unpack it, and move `QtFit.app` to your Applications (or Desktop) folder.
2. The first time, **right-click** the app > **Open** > **Open**.
3. If macOS still refuses ("damaged" or "cannot be verified"), open Terminal and run:
   `xattr -dr com.apple.quarantine /Applications/QtFit.app`
   (adjust the path if you put the app elsewhere), then open it again.

## Linux
```
tar -xzf QtFit-linux-x64.tar.gz
./QtFit/QtFit
```
If it does not start, run `chmod +x QtFit/QtFit` first.

## Tips
- Start-up can take 10-20 seconds the first time.
- Use an external mouse rather than the laptop trackpad.
- If something fails, the log is in `~/.log/pyLabSpec/qtfit.log`. Send it to me.
