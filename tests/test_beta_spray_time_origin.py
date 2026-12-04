"""Run the actual Complete Spray plot branch with a headless Matplotlib figure."""
import ast
from pathlib import Path
from types import SimpleNamespace

from matplotlib.figure import Figure
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


class Plot:
    def figure(self, **kwargs):
        self.fig = Figure(**kwargs)
        self.ax = self.fig.add_subplot()
        return self.fig

    def __getattr__(self, name):
        return getattr(self.ax, {'xlabel':'set_xlabel','ylabel':'set_ylabel',
                                 'title':'set_title','xlim':'set_xlim',
                                 'ylim':'set_ylim'}.get(name,name)) if name != 'ylim' else self.ylim

    def ylim(self, *args):
        return self.ax.set_ylim(*args) if args else self.ax.get_ylim()


def run_chart(rows):
    tree = ast.parse((ROOT/'dropen3/ui/actions.py').read_text(encoding='utf-8'))
    node, = [n for n in ast.walk(tree) if isinstance(n, ast.If)
             and isinstance(n.test, ast.Compare) and isinstance(n.test.left,ast.Name)
             and n.test.left.id == 'type' and len(n.test.comparators)==1
             and isinstance(n.test.comparators[0], ast.Constant)
             and n.test.comparators[0].value == 'DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY']
    fn = ast.parse('def run(df):\n    pass\n').body[0]
    fn.body = node.body
    df = pd.DataFrame([[i,t,0,0,0,0,0,0,b] for i,(t,b) in enumerate(rows)])
    original = df.copy(deep=True)
    plot = Plot()
    plot.figure(figsize=(6,4))
    warnings = []
    ns = dict(np=np,pd=pd,plt=plot,figure_size=lambda:(6,4),value=lambda *a:10,
              messagebox=SimpleNamespace(showwarning=lambda *args: warnings.append(args)))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])), 'spray_plot_branch', 'exec'),ns)
    ns['run'](df)
    pd.testing.assert_frame_equal(df,original)
    return plot.ax,warnings


@pytest.mark.parametrize('prefix', [[], [(0,0)], [(0,'-'),(.001,'0.000'),(.002,0)], [('bad',9),(.001,'0.000'),(.002,0)]])
def test_first_nonzero_and_peak(prefix):
    ax,warnings = run_chart(prefix+[(.003,1.1),(.004,1.8),(.006,1.3),(.007,0),(.008,.4)])
    assert not warnings
    np.testing.assert_allclose(ax.lines[0].get_xdata(), [0,.001,.003,.004,.005], atol=1e-12)
    np.testing.assert_allclose(ax.lines[0].get_ydata(), [1.1,1.8,1.3,0,.4])
    np.testing.assert_allclose(ax.lines[1].get_xdata(), [.001,.001], atol=1e-12)
    assert ax.get_xlabel() == 'Time (s)'
    assert any('0.0010 s' in text.get_text() for text in ax.texts)
    np.testing.assert_allclose(ax.get_xlim(), [0,.004], atol=1e-12)


@pytest.mark.parametrize('rows', [[(0,0),(.001,'0.000')], [(0,'-'),(.001,'bad')]])
def test_no_valid_nonzero(rows):
    ax,warnings = run_chart(rows)
    assert warnings
    assert not ax.lines


def test_single_nonzero():
    ax,warnings = run_chart([(0,0),(.002,1.2)])
    assert not warnings
    np.testing.assert_allclose(ax.lines[0].get_xdata(), [0])
    np.testing.assert_allclose(ax.lines[0].get_ydata(), [1.2])
