# Dropen3 v1.3 — Windows bootstrapper candidate

## Scope and architecture

The incremental patch adds a lightweight Windows x64 C#/.NET Framework 4.5+ WinForms launcher, separate from the PyInstaller scientific process. It does not change the v1.2 application modules, the immutable monolith, or scientific calculation methods. It targets native AMD64 Windows; other architectures are unverified and excluded. On a typical working installation, no setup window, network access, dependency installation, or exhaustive hash scan occurs. Actual timing is unmeasured. The launcher waits silently for the app process and offers diagnostics on abnormal exit (one retry). The full diagnostic is also available explicitly, including at first use; it is not forced at every first start. Exit code zero from the application is not scientific validation.

The fast check authenticates the build manifest against the launcher-embedded digest, checks the presence and size of a small number of critical bundled files, and checks for required Visual C++ runtime DLLs in the app-local or system directory. DLL presence is not proof of ABI compatibility. Full checks hash every packaged file and run a bounded application smoke check (GUI initialization, imports, PNG round-trip). No video codec or scientific dataset validation is implied. Missing or modified packaged files are repairable only from the exact matching archive, with verified archive and member hashes. Repairs are staged before replacing files, with rollback attempts and retained staging on failure; unexpected files are not removed. Archive and manifest hashes establish consistency with the particular launcher build, **not** publisher identity by themselves. A signed release and trusted delivery mechanism remain production requirements.

After informed consent, the launcher can install the pinned, signed x64 Microsoft Visual C++ Redistributable supplied in the distribution. It verifies SHA-256 and Windows Authenticode before execution; UAC may require a machine administrator. It does not request automatic restart. If the installer requests a restart, setup stops. It never installs system Python, invokes pip on the researcher's PC, updates scientific packages, or fetches an unpinned application release. If an installer or recovery archive is unavailable, setup reports the blocker. The recovery archive can be included alongside the launcher or provided separately. The .NET Framework prerequisite itself cannot be repaired by this managed launcher. A writable, local, non-linked extraction folder is recommended; a hostile local user, unauthorized modifications, and uncontrolled concurrent direct execution of the inner app are outside the launcher security boundary.

## Developer build (Windows, Python 3.12 x64)

From the repository root, in the existing validated environment:

```powershell
py -3.12 -m pip install pyinstaller
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\build_windows.ps1 -IncludeRepairArchive
```

The process-scoped PowerShell flag is only for running this reviewed local build recipe; it does not change system execution policy. The build checks `pip check`, runs the entire test suite, downloads the Microsoft redistributable from the official permalink (or accepts `-VCRedistPath`), verifies its signature, freezes the app, runs the frozen smoke probe, creates a manifest + matching repair archive, and compiles the WinForms launcher using Windows' .NET Framework C# compiler. It stops on errors. No existing release outputs are overwritten. To avoid doubling the portable archive, omit `-IncludeRepairArchive` and provide the exact separate repair ZIP on request. Keep both artifacts for the same build. Build-time dependency versions should be captured separately for scientific reproducibility; this recipe does not create an independently approved scientific dependency lock.

Expected outputs (only after successful Windows build):

- `dist/Dropen3-v1.3/Dropen3.exe`
- `dist/Dropen3-v1.3-Windows-x64.zip`
- `dist/Dropen3-v1.3-Windows-x64-repair.zip`

## Native Windows acceptance protocol (not executed here)

1. Build on Windows x64. Confirm tests, compiler and frozen probe exit successfully.
2. Open `dist/Dropen3-v1.3/Dropen3.exe` twice sequentially. Confirm healthy startup does not show installer or use network. Measure first window timing vs direct app startup. Confirm normal closure and a second simultaneous launcher is rejected.
3. Run `Dropen3.exe --diagnose`; confirm SHA-256 scan and smoke check, then Open Dropen3. Confirm application log and bootstrap log in `%LOCALAPPDATA%\Dropen3\logs`.
4. In a **disposable copy** of the entire distribution, temporarily move `app/_internal/base_library.zip` outside the app folder, launch, reject repair, and verify nothing is restored. Reopen, consent to repair, choose matching repair archive if one is not included, and confirm exact hash restoration. Test a wrong archive and confirm refusal. Do not damage your main release or research data.
5. Test the installer path on a clean Windows x64 VM only, where a required C++ runtime is genuinely unavailable. Verify explicit confirmation, UAC cancellation, error or reboot handling, successful rerun and offline behavior. Do not uninstall machine runtimes on a research workstation just for testing. A bundled compatible runtime may make installation unnecessary.
6. Validate high-resolution video, pixel zoom, A/D navigation, and export on a native Windows machine. Do not distribute a production release before acceptance.

## Evidence and limitations

- Linux/Python 3.13.5: `python -m pytest -q` — 52 passed (45 prior cases plus 7 manifest/archive checks). Original scientific modules and source reference not edited. The Python test suite does not execute WinForms, Authenticode, UAC, Windows repair or packaging.
- Windows C# compilation, PowerShell execution, PyInstaller Windows build, end-user installation, and measured startup overhead: NOT VERIFIED here. No Windows executable has been generated by this patch.
- No automatic installers beyond the Microsoft Visual C++ x64 redistributable are implemented; missing OS/framework/media support or a smoke-check failure without demonstrable file damage produces diagnostics rather than speculative machine changes.
