"""Source-based checks requiring no GUI import or installed scientific runtime."""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'docs' / 'migration_map.json').read_text(encoding='utf-8'))
ORIGINAL = ROOT / MANIFEST['source']
APPEARANCE_CHANGES = json.loads((ROOT / "docs/appearance_changes.json").read_text(encoding="utf-8"))
INTERACTION = json.loads((ROOT / 'docs' / 'interaction_changes.json').read_text(encoding='utf-8'))
# Explicit work-item boundary, not a general bypass of reference comparisons.
ALLOWED_INTERACTION_METHODS = {
    'show_home_view', 'edge_detection', 'reset_all', 'reset_analysis',
    'setup_ui', 'apply_zoom', 'reset_zoom', 'atualizar_pan_zoom', 'on_mouse_wheel',
    'on_click_press', 'on_click_release', 'on_mouse_drag', 'toggle_zoom_hover', 'update_zoom_view',
    'display_frame', 'on_mouse_move', 'hide_zoom_window', 'pause_analysis', 'pause_analysis', 'pause_analysis', 'pause_analysis', 'pause_analysis',
    'on_slider_move', 'load_media', 'get_or_load_media', 'start_analysis', 'restart_video', 'show_frame', 'toggle_video', 'run_video_loop',
    'stop_video', 'prev_frame', 'next_frame', 'run_analise_impacto_tres',
    'run_drop_impact_analysis', 'run_spray_and_impact_analysis', 'selecionar_chao_manual',
    'run_histerese_wls', 'run_histerese_wls_primeiro_frame',
    'run_analise_normal', 'run_analise_avancada', 'select_three_points',
    'calcular_angulo_quadratico', 'configurar_parametros_velocidade', 'fitting', 'plot_graph', 'processar_proximo_frame_wls', 'run_manual_analysis', 'save_data_table', 'show_analyze_options',
    'update_min_pontos_fit', 'mostrar_ajustes_morfologia', 'mostrar_ajustes_histerese', 'mostrar_ajustes_static', 'mostrar_ajustes_static_pol', 'mostrar_ajustes_static_manual', 'create_main_menu', 'show_sub_menu',
    'gerar_imagens_do_video_com_mascara', 'gerar_imagens_do_video_test', 'mostrar_resultados_adimensionais', 'processar_frame_impacto_quatro', 'processar_frame_impacto_tres', 'processar_frame_simultaneo', 'processar_proximo_frame_wls_novo', 'show_important_info', 'mostrar_ajustes_impact',
}



def _classes(tree):
    return [n for n in tree.body if isinstance(n, ast.ClassDef)]


def _methods(tree):
    return {n.name: n for klass in _classes(tree) for n in klass.body if isinstance(n, ast.FunctionDef)}


def _ast_digest(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()


def _source_digest(source: str, node: ast.AST) -> str:
    """Version-independent fingerprint of a verbatim extracted method.

    The original and target are both parsed in the active interpreter; the
    literal method text also must match the manifest irrespective of Python
    AST schema changes across Python minor versions.
    """
    lines = source.splitlines(keepends=True)
    segment = ''.join(lines[node.lineno - 1:node.end_lineno]).rstrip('\r\n')
    return hashlib.sha256(segment.encode('utf-8')).hexdigest()


def test_immutable_reference_hash_and_line_count():
    assert hashlib.sha256(ORIGINAL.read_bytes()).hexdigest() == MANIFEST['sha256']
    assert len(ORIGINAL.read_text(encoding='utf-8').splitlines()) == MANIFEST['source_physical_lines']


def test_original_methods_preserved_or_traced_to_explicit_interaction_changes():
    assert INTERACTION["baseline_source_sha256"] == MANIFEST["sha256"]
    assert set(INTERACTION["changes"]) == ALLOWED_INTERACTION_METHODS
    original_source = ORIGINAL.read_text(encoding='utf-8')
    ref = ast.parse(original_source)
    app = next(n for n in _classes(ref) if n.name == 'Dropen3App')
    originals = {n.name: n for n in app.body if isinstance(n, ast.FunctionDef)}
    entries = MANIFEST['methods']
    assert len(entries) == len(originals) == MANIFEST['declared_methods']
    assert {entry['original'].removeprefix('Dropen3App.') for entry in entries} == set(originals)

    destinations = set()
    for entry in entries:
        name = entry['original'].removeprefix('Dropen3App.')
        node = originals[name]
        assert [node.lineno, node.end_lineno] == entry['original_lines']
        # Portable invariant: source must match the recorded original text.
        assert _source_digest(original_source, node) == entry['method_source_sha256'], name
        # AST fingerprints are additionally checked only against the parser
        # minor version that originally produced those fingerprints.
        python_minor = f'{sys.version_info.major}.{sys.version_info.minor}'
        if MANIFEST['ast_fingerprint_python_major_minor'] == python_minor:
            assert _ast_digest(node) == entry['method_ast_sha256'], name
        path = ROOT / (entry['target'].rsplit('.', 2)[0].replace('.', '/') + '.py')
        method = entry['target'].rsplit('.', 1)[-1]
        assert path.is_file(), f'Missing migrated source: {path}'
        target_source = path.read_text(encoding='utf-8')
        migrated = _methods(ast.parse(target_source))
        assert method in migrated, f'Missing method {method} from {path}'
        if method in ALLOWED_INTERACTION_METHODS:
            record = INTERACTION['changes'][method]
            assert record['target'] == entry['target']
            assert record['original_source_sha256'] == entry['method_source_sha256']
            assert _source_digest(target_source, migrated[method]) == record['target_source_sha256'], method
            assert _ast_digest(migrated[method]) != _ast_digest(node), method
            assert ast.dump(migrated[method].args, include_attributes=False) == ast.dump(node.args, include_attributes=False), method
        else:
            assert _source_digest(target_source, migrated[method]) == entry['method_source_sha256'], f'Verbatim source changed: {method}'
            assert _ast_digest(migrated[method]) == _ast_digest(node), f'Method AST changed: {method}'
        assert entry['target'] not in destinations
        destinations.add(entry['target'])


def test_all_standalone_helpers_and_tooltip_preserve_ast():
    original_tree = ast.parse(ORIGINAL.read_text(encoding='utf-8'))
    extracted_tree = ast.parse((ROOT / 'dropen3/science/legacy_methods.py').read_text(encoding='utf-8'))
    orig_funcs = {n.name: n for n in original_tree.body if isinstance(n, ast.FunctionDef)}
    new_funcs = {n.name: n for n in extracted_tree.body if isinstance(n, ast.FunctionDef)}
    assert orig_funcs.keys() == new_funcs.keys() == {record['name'] for record in MANIFEST['functions']}
    for name, node in orig_funcs.items():
        assert _ast_digest(node) == _ast_digest(new_funcs[name])
    orig_tooltip = next(n for n in _classes(original_tree) if n.name == 'Tooltip')
    tooltip_tree = ast.parse((ROOT / 'dropen3/ui/tooltip.py').read_text(encoding='utf-8'))
    migrated_tooltip = next(n for n in _classes(tooltip_tree) if n.name == 'Tooltip')
    before = {n.name: n for n in orig_tooltip.body if isinstance(n, ast.FunctionDef)}
    after = {n.name: n for n in migrated_tooltip.body if isinstance(n, ast.FunctionDef)}
    assert before.keys() == after.keys()
    for name in before.keys() - {"show_tip"}:
        assert _ast_digest(before[name]) == _ast_digest(after[name]), name
    # show_tip is presentation-only, its exact changed source is still audited.
    assert _source_digest((ROOT / "dropen3/ui/tooltip.py").read_text(encoding="utf-8"), after["show_tip"]) == APPEARANCE_CHANGES["tooltip_show_tip_sha256"]


def test_original_imports_and_toplevel_theme_setup_preserved():
    original_tree = ast.parse(ORIGINAL.read_text(encoding='utf-8'))
    extracted_tree = ast.parse((ROOT / 'dropen3/compat.py').read_text(encoding='utf-8'))
    selected = lambda tr: [n for n in tr.body if isinstance(n, (ast.Import, ast.ImportFrom)) or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call))]
    assert [ast.dump(n, include_attributes=False) for n in selected(original_tree)] == [ast.dump(n, include_attributes=False) for n in selected(extracted_tree)]


def test_init_remains_in_concrete_class():
    tree = ast.parse((ROOT/'dropen3/application.py').read_text(encoding='utf-8'))
    app = next(n for n in _classes(tree) if n.name == 'Dropen3App')
    assert any(isinstance(n, ast.FunctionDef) and n.name == '__init__' for n in app.body)
    assert len(app.bases) == MANIFEST['extracted_mixins'] + 1
