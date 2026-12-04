#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'Requires Linux x86_64.' >&2; exit 1; }
: "${APPIMAGETOOL:?Set APPIMAGETOOL to the absolute path of a trusted appimagetool-x86_64.AppImage}"
[[ "$APPIMAGETOOL" = /* && -x "$APPIMAGETOOL" ]] || { echo 'APPIMAGETOOL must be an absolute executable path.' >&2; exit 1; }
PYTHON=${PYTHON:-"$ROOT/.venv/bin/python"}
[[ -x "$PYTHON" ]] || { echo 'Create the Python 3.12 development environment first.' >&2; exit 1; }
"$PYTHON" -c 'import sys, struct; assert sys.version_info[:2] == (3,12) and struct.calcsize("P")==8'
"$PYTHON" -m pip check
# A real display or Xvfb is required; avoid a silently skipped GUI build check.
"$PYTHON" -c 'import tkinter as tk; root=tk.Tk(); root.destroy()'
"$PYTHON" -X faulthandler -m pytest -q -rs
"$PYTHON" -m PyInstaller --version
OUT="$ROOT/dist/standalone/Dropen3-Linux-x86_64.AppImage"
[[ ! -e "$OUT" && ! -e "$OUT.sha256" ]] || { echo 'Output exists; move it before rebuilding.' >&2; exit 1; }
mkdir -p "$ROOT/build" "$(dirname "$OUT")"
WORK=$(mktemp -d "$ROOT/build/linux-standalone-XXXXXXXX")
APPDIR="$WORK/Dropen3.AppDir"
mkdir -p "$APPDIR/usr/bin" "$WORK/spec"
"$PYTHON" -m PyInstaller --noconfirm --clean --onedir --name Dropen3App --paths "$ROOT" \
  --distpath "$WORK/frozen" --workpath "$WORK/pyinstaller" --specpath "$WORK/spec" \
  --add-data "$ROOT/dropen3/assets:dropen3/assets" \
  --collect-all customtkinter --collect-all cv2 \
  --hidden-import PIL._tkinter_finder --hidden-import matplotlib.backends.backend_tkagg \
  "$ROOT/packaging/windows/app_entry.py"
mv "$WORK/frozen/Dropen3App" "$APPDIR/usr/bin/"
install -m 755 "$ROOT/packaging/linux/AppRun" "$APPDIR/AppRun"
install -m 644 "$ROOT/packaging/linux/dropen3.desktop" "$APPDIR/dropen3.desktop"
install -m 644 "$ROOT/dropen3/assets/logo.png" "$APPDIR/dropen3.png"
cp "$APPDIR/dropen3.png" "$APPDIR/.DirIcon"
ln -s Dropen3App/Dropen3App "$APPDIR/usr/bin/dropen3"
# Use app_entry.py's existing smoke check for Tk and PNG decoding.
timeout 120 "$APPDIR/AppRun" --preflight-probe
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" --no-appstream "$APPDIR" "$WORK/Dropen3.AppImage"
chmod +x "$WORK/Dropen3.AppImage"
timeout 180 env APPIMAGE_EXTRACT_AND_RUN=1 "$WORK/Dropen3.AppImage" --preflight-probe
mv -n "$WORK/Dropen3.AppImage" "$OUT"
[[ ! -e "$WORK/Dropen3.AppImage" ]] || { echo 'Output collision.' >&2; exit 1; }
(cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
printf 'Single-file release: %s\n' "$OUT"
ldd --version | head -n 1 || true
printf 'Validate on clean Linux systems before distribution.\n'
