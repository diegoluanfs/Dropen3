"""Check the compatible Dropen3 v1.3 binary-viewer/reset/source-audit layers.

Standard-library only: does not import GUI libraries or open any windows.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    'dropen3/ui/tk_binary_viewer.py': 'c025b4a7b513353074c76112d84edd3ca2ccbc22812520c8e2e2ebbb9f4ebf56',
    'dropen3/ui/media_home.py': 'a1957b6ed91f11c9f59dac0a65d1b6d9a3eb7162917b70df9ff09d45786970b9',
    'docs/interaction_changes.json': '997608878f2549ad83eb5d9259153c669bd161d80d373ec6bc1ff54638a8d748',
}


def get_class_method(tree: ast.Module, klass: str, method: str):
    matches = [n for cl in tree.body if isinstance(cl, ast.ClassDef) and cl.name == klass
               for n in cl.body if isinstance(n, ast.FunctionDef) and n.name == method]
    return matches[0] if len(matches) == 1 else None


def get_function(tree: ast.Module, fn: str):
    matches = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == fn]
    return matches[0] if len(matches) == 1 else None


def main():
    problems=[]
    for relative, expected in FILES.items():
        file=ROOT / relative
        actual=hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else 'MISSING'
        print(f'{relative}: {"OK" if actual==expected else "INCOMPATIBLE VERSION"}')
        if actual!=expected: problems.append(f'{relative}: expected {expected}, got {actual}')

    tk_src=(ROOT/'dropen3/ui/tk_binary_viewer.py').read_text(encoding='utf-8')
    tk_tree=ast.parse(tk_src)
    for method in ('_display_video_index', '_display_video_count', 'set_total_frames', 'set_frame_index'):
        if get_class_method(tk_tree, 'TkBinaryViewer', method) is None:
            problems.append(f'TkBinaryViewer.{method} missing')
    mh_src=(ROOT/'dropen3/ui/media_home.py').read_text(encoding='utf-8')
    mh_tree=ast.parse(mh_src)
    node=get_class_method(mh_tree,'MediaHomeMixin','_reset_media_homes')
    if node is None: problems.append('MediaHomeMixin._reset_media_homes missing')
    else:
        text=ast.get_source_segment(mh_src,node) or ''
        if 'flag.set(False)' not in text or 'close_all_binary_previews(self)' not in text:
            problems.append('_reset_media_homes does not disable binary before closing')
    bv_tree=ast.parse((ROOT/'dropen3/ui/binary_viewer.py').read_text(encoding='utf-8'))
    if get_function(bv_tree,'on_binary_visibility_changed') is None:
        problems.append('on_binary_visibility_changed missing: apply previous runtime reconciliation')
    media_tree=ast.parse((ROOT/'dropen3/workflows/media.py').read_text(encoding='utf-8'))
    if get_class_method(media_tree,'MediaMixin','_reset_session_for_new_media') is None:
        problems.append('MediaMixin._reset_session_for_new_media missing: apply previous runtime reconciliation')

    st_src=(ROOT/'dropen3/ui/settings.py').read_text(encoding='utf-8')
    st_tree=ast.parse(st_src)
    method=get_class_method(st_tree,'SettingsMixin','mostrar_ajustes_histerese')
    if method is None: problems.append('SettingsMixin.mostrar_ajustes_histerese missing')
    else:
        lines=st_src.splitlines(keepends=True)
        method_text=''.join(lines[method.lineno-1:method.end_lineno]).rstrip('\r\n')
        actual=hashlib.sha256(method_text.encode('utf-8')).hexdigest()
        data=json.loads((ROOT/'docs/interaction_changes.json').read_text(encoding='utf-8'))
        expected=data['changes']['mostrar_ajustes_histerese']['target_source_sha256']
        print(f'Hysteresis integrity fingerprint: {"OK" if actual==expected else "MISMATCH"}')
        if actual!=expected: problems.append(f'mostrar_ajustes_histerese: expected {expected}, got {actual}')

    if problems:
        print('\nISSUES:')
        for problem in problems: print(' - '+problem)
        return 1
    print('\nOK: binary preview, Reset and integrity manifest are compatible.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
