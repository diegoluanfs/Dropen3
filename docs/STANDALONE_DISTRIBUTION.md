# Dropen3 single-file distribution

The Beta vs Time (Complete) axis is labelled `Time (s)` without changing data,
fits, reference time or measurements. The Spray variant already uses seconds.

## Windows x64

Run from the repository root on Windows using Python 3.12 x64 and the existing
Windows build prerequisites (including the .NET Framework C# compiler):

```powershell
py -3.12 -m pip install -e .
py -3.12 -m pip install pytest pyinstaller
& .\packaging\windows\build_standalone.ps1
```

Optional `-VCRedistPath` supplies a locally obtained, signed Microsoft installer.
The existing builder verifies its signature, runs all tests, freezes the app and
runs its probe. The wrapper embeds the entire validated release, including
repair.zip, and verifies the embedded archive. Deliver only
`dist/standalone/Dropen3-Windows-x64.exe`; the `.sha256` sidecar is optional.
Intermediate folders remain in `build/` for diagnostics. The user confirms
preparation on first run; the version-specific cache is under
`%LOCALAPPDATA%\Dropen3\versions\<payload SHA256>`. Existing bootstrapper
checks and repairs the app, validates the redistributable and handles UAC when
necessary. Old versions are not deleted. If core files fail validation, the
old cache is renamed and preserved. `--diagnose` opens the original diagnostics.
No network access is needed on the end-user machine for payload extraction or
embedded repair. Windows trust policy, UAC and the installed .NET Framework
still apply. No code-signing certificate is supplied. Hashes detect corruption,
not publisher identity. Disk footprint is larger because the repair archive is
included. Test first run, normal run, broken app file repair, and corrupted
outer core recovery on a clean Windows VM before publication.

## Linux x86_64

Build on the oldest Linux distribution intended to be supported, with Python
3.12 and the development dependencies installed. A newer glibc on the build
machine can limit compatibility. Use a graphical session or Xvfb.

```bash
cd ~/projetos/dropen3
source .venv/bin/activate
python -m pip install -e .
python -m pip install pytest pyinstaller
# Obtain appimagetool-x86_64.AppImage from the official releases and verify it.
# https://github.com/AppImage/appimagetool/releases
chmod +x ~/Downloads/appimagetool-x86_64.AppImage
APPIMAGETOOL="$HOME/Downloads/appimagetool-x86_64.AppImage" bash packaging/linux/build_linux.sh
```

The Linux builder runs tests, freezes the same app and runs the existing
Tk/OpenCV probe before and after creating the AppImage. The appimagetool may
fetch the runtime during build; a verified local runtime can be specified with
APPIMAGETOOL_RUNTIME_FILE. Deliver only
`dist/standalone/Dropen3-Linux-x86_64.AppImage` (optional checksum separately).
The user can run `chmod +x Dropen3-Linux-x86_64.AppImage` and
`./Dropen3-Linux-x86_64.AppImage`. On systems without FUSE, try
`./Dropen3-Linux-x86_64.AppImage --appimage-extract-and-run`.
A compatible Linux graphical stack, glibc and native system libraries are
still required; the AppImage is not a universal Linux binary. This is a
portable distribution, not a system installer. It does not use the Windows
repair launcher. Replace a damaged AppImage with a verified copy. The existing
app_entry writes logs to `~/Dropen3/logs/` on Linux by default.

Both builds refuse to overwrite an existing output. Move the previous file
and checksum to a safe archive first. No automatic Git push or GitHub Release
is performed. Validate both builds on clean systems without Python before
releasing. The original folder-based Windows builder is unchanged.
