import ast
import hashlib
import importlib.util
from pathlib import Path
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('standalone_payload', ROOT/'packaging/windows/create_standalone_payload.py')
payload = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(payload)


def sample_release(root):
    for name in payload.CORE + ('app/Dropen3App.exe', 'app/_internal/science.dll'):
        p = root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(('example '+name).encode())


def test_embedded_payload_contains_offline_repair_and_core_hashes(tmp_path):
    root = tmp_path/'release'
    sample_release(root)
    archive, info = tmp_path/'payload.zip', tmp_path/'Info.cs'
    payload.create_payload(root, archive, info)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name in payload.CORE + ('app/Dropen3App.exe', 'app/_internal/science.dll'):
            assert z.read(name) == (root/name).read_bytes()
    assert hashlib.sha256(archive.read_bytes()).hexdigest() in info.read_text()
    for name in payload.CORE:
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() in info.read_text()
    with pytest.raises(FileExistsError):
        payload.create_payload(root, archive, info)


def test_incomplete_release_rejected(tmp_path):
    root = tmp_path/'release'
    sample_release(root)
    (root/'repair.zip').unlink()
    with pytest.raises(ValueError, match='Incomplete'):
        payload.create_payload(root, tmp_path/'out.zip', tmp_path/'Info.cs')
    assert not (tmp_path/'out.zip').exists()


def test_linked_release_path_rejected(tmp_path):
    root = tmp_path/'release'
    sample_release(root)
    try:
        (root/'linked').symlink_to(root/'Dropen3.exe')
    except OSError:
        pytest.skip('Symlink permission unavailable')
    with pytest.raises(ValueError, match='Linked'):
        payload.create_payload(root, tmp_path/'out.zip', tmp_path/'Info.cs')


@pytest.mark.parametrize('code', ['DROP_BETA_MAX_FIT_BEFORE_AFTER','DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY'])
def test_complete_beta_plot_uses_seconds_and_preserves_time_values(code):
    import matplotlib
    from matplotlib.figure import Figure
    import numpy as np
    import pandas as pd
    tree = ast.parse((ROOT/'dropen3/ui/actions.py').read_text(encoding='utf8'))
    branch, = [n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
               and isinstance(n.test.left, ast.Name) and n.test.left.id == 'type'
               and len(n.test.comparators)==1 and isinstance(n.test.comparators[0], ast.Constant)
               and n.test.comparators[0].value == code]
    # Run the exact chart branch, inside a function so its early return is valid.
    fn = ast.parse('def run():\n    pass\n').body[0]
    fn.body = branch.body
    mod = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    fig = Figure()
    ax = fig.subplots()
    class Plot:
        def figure(self, **kwargs): return fig
        def xlim(self, *args): return ax.set_xlim(*args)
        def ylim(self, *args): return ax.set_ylim(*args) if args else ax.get_ylim()
        def xlabel(self, *args): return ax.set_xlabel(*args)
        def ylabel(self, *args): return ax.set_ylabel(*args)
        def title(self, *args): return ax.set_title(*args)
        def __getattr__(self, name): return getattr(ax, name)
    df = pd.DataFrame(np.zeros((5,9)))
    df[0] = df[1] = [1,1.001,1.002,1.003,1.004]
    df[3] = df[8] = [1,2,3,2,1]
    ns = dict(plt=Plot(), np=np, pd=pd, df=df, value=lambda *a: 10, figure_size=lambda: (6,4))
    exec(compile(mod,'<actual chart branch>','exec'),ns)
    ns['run']()
    assert ax.get_xlabel() == 'Time (s)'
    np.testing.assert_allclose(ax.lines[0].get_xdata(), [0,.001,.002,.003,.004])
