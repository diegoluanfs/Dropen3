"""Check that the active interpreter imports the reconciled runtime files."""
from pathlib import Path
import hashlib
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from dropen3.ui import binary_viewer
from dropen3.workflows.media import MediaMixin
import dropen3.workflows.media as media

files = {'dropen3/ui/binary_viewer.py': '51d0bd84d1706b288d8dd49d68279ccf8b5a46c853369901f0f9f48a308254a9', 'dropen3/workflows/media.py': '699861c583aa23aa01625383a57c89d1788e91926bab1327da71d1b49319b916'}
errors = []
for relative, expected_hash in files.items():
    module = binary_viewer if 'binary_viewer' in relative else media
    actual_path = Path(module.__file__).resolve()
    expected_path = (root / relative).resolve()
    actual_hash = hashlib.sha256(actual_path.read_bytes()).hexdigest()
    print(f'{relative}\n  Imported from: {actual_path}\n  SHA256: {actual_hash}')
    if actual_path != expected_path:
        errors.append(f'{relative}: wrong import path')
    if actual_hash != expected_hash:
        errors.append(f'{relative}: file differs from the reconciled patch')
if not callable(getattr(binary_viewer, 'on_binary_visibility_changed', None)):
    errors.append('binary_viewer.on_binary_visibility_changed missing')
if not callable(getattr(MediaMixin, '_reset_session_for_new_media', None)):
    errors.append('MediaMixin._reset_session_for_new_media missing')
if errors:
    print('\nERRORS:')
    for message in errors:
        print(' -', message)
    raise SystemExit(1)
print('\nOK: runtime reconciliation is installed and imported successfully.')
