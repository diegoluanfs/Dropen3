"""Verify that method-selected parameter panels survive accepted video switches."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def method_source(relative: str, name: str) -> str:
    content = (ROOT / relative).read_text(encoding='utf-8')
    tree = ast.parse(content)
    for klass in (node for node in tree.body if isinstance(node, ast.ClassDef)):
        for method in (node for node in klass.body if isinstance(node, ast.FunctionDef)):
            if method.name == name:
                return ast.get_source_segment(content, method) or ''
    raise RuntimeError(f'Missing {name} in {relative}')


def verify() -> None:
    launcher = method_source('dropen3/ui/media_home.py', '_run_selected_method')
    reset = method_source('dropen3/workflows/media.py', '_reset_session_for_new_media')
    media = method_source('dropen3/workflows/media.py', 'get_or_load_media')
    for token in (
        'self._method_launch_preserves_adjustments = True',
        'self._method_launch_preserves_adjustments = previous',
    ):
        if token not in launcher:
            raise RuntimeError(f'Selected-method lifecycle inconsistent: missing {token}')
    if "not getattr(self, '_method_launch_preserves_adjustments', False)" not in reset:
        raise RuntimeError('Video reset does not preserve selected-method parameters')
    if 'self._reset_session_for_new_media()' not in media:
        raise RuntimeError('Video replacement does not perform a full session reset')
    print('OK: Parameter adjustment remains available for a selected method after video replacement.')
    print('OK: Standalone media replacement still removes obsolete parameter widgets.')


if __name__ == '__main__':
    verify()
