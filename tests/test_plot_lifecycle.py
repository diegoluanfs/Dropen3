"""Real Matplotlib lifecycle regressions; no Tk window is required."""
import ast
from pathlib import Path
from types import SimpleNamespace
import warnings

import matplotlib
import numpy as np
import pandas as pd
import pytest
from scipy.signal import savgol_filter
from scipy.stats import linregress
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'dropen3/ui/actions.py'


def plot_method():
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name=='plot_graph')


def chart_codes():
    n = next(n for n in ast.walk(plot_method()) if isinstance(n,ast.If) and ast.unparse(n.test)=="type == 'WCA_EVO'")
    codes = []
    while True:
        codes.append(n.test.comparators[0].value)
        if len(n.orelse)==1 and isinstance(n.orelse[0],ast.If): n=n.orelse[0]
        else: break
    return codes


CODES = chart_codes()+['SECONDARY_TRACKS','SECONDARY_MAX_DIAMETER']
VALID = [[i*.01,i*.01,3+i/10,3+min(i,20-i)/2,30+i,5+i/10,70+i,80+i,1+min(i,20-i)/5,4+i/10] for i in range(20)]
SECONDARY = [[i,i*.01,i%3,2,.3,4,5] for i in range(8)]


class Tree:
    def __init__(self, rows): self.rows = rows
    def get_children(self): return range(len(self.rows))
    def item(self, i): return {'values': self.rows[i]}


@pytest.fixture
def plot(monkeypatch):
    import matplotlib.pyplot as plt
    from matplotlib.backend_bases import FigureManagerBase
    from dropen3.ui.analysis_plots import plot_secondary_droplets
    from dropen3.ui.plot_lifecycle import figure_has_measurements
    previous_backend = matplotlib.get_backend()
    if str(previous_backend).lower() != 'agg': plt.switch_backend('Agg')
    previous_figures = set(plt.get_fignums())
    messages, shown = [], []
    monkeypatch.setattr(FigureManagerBase, 'show', lambda manager: shown.append(manager.canvas.figure))
    def unexpected_show(*a, **kw): pytest.fail('Global pyplot.show must not be used')
    monkeypatch.setattr(plt,'show',unexpected_show)
    ns = dict(np=np,pd=pd,plt=plt,figure_size=lambda n=1:(6,4*n),value=lambda *a:10,
              messagebox=SimpleNamespace(showwarning=lambda *x:messages.append(x),showerror=lambda *x:messages.append(x)),
              style_analysis_plots=lambda *a:None,brand_plot_windows=lambda *a,**kw:None,
              savgol_filter=savgol_filter,linregress=linregress,curve_fit=curve_fit,
              plot_secondary_droplets=plot_secondary_droplets)
    exec(compile(ast.Module(body=[plot_method()],type_ignores=[]),str(SOURCE),'exec'),ns)
    prior = plt.figure(); ax=prior.add_subplot(); ax.plot([0,1],[1,2]); ax.set_title('Keep me')
    baseline=set(plt.get_fignums())
    def run(code, rows=VALID, secondary=SECONDARY):
        obj=SimpleNamespace(tree=Tree(rows),tree_secondary=Tree(secondary),min_pontos_fit=3)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            ns['plot_graph'](obj,code)
        assert set(baseline)<=set(plt.get_fignums())
        assert ax.get_title()=='Keep me' and len(ax.lines)==1
        np.testing.assert_array_equal(ax.lines[0].get_ydata(),[1,2])
        assert prior not in shown
        return [plt.figure(n) for n in plt.get_fignums() if n not in baseline]
    yield SimpleNamespace(plt=plt,run=run,messages=messages,shown=shown,prior=prior,
                          ns=ns,has_data=figure_has_measurements)
    for n in set(plt.get_fignums())-previous_figures: plt.close(n)
    if str(previous_backend).lower() != 'agg': plt.switch_backend(previous_backend)


@pytest.mark.parametrize('code',CODES)
def test_valid_plot_one_window(plot,code):
    figs=plot.run(code)
    assert len(figs)==1 and plot.has_data(figs[0])
    assert plot.shown==figs and not plot.messages


@pytest.mark.parametrize('code',CODES)
def test_invalid_plot_no_window(plot,code):
    assert not plot.run(code,[['-']*10]*3,[['-']*7])
    assert not plot.shown and plot.messages


@pytest.mark.parametrize('code',['DROP_DROPLET_DIST','SECONDARY_DIAM_TIME','SECONDARY_HISTOGRAM','SECONDARY_TRACKS','SECONDARY_MAX_DIAMETER'])
def test_empty_secondary_table(plot,code):
    assert not plot.run(code,secondary=[])
    assert plot.messages and not plot.shown


def test_unknown_and_empty_main(plot):
    assert not plot.run('UNKNOWN')
    assert not plot.run('DROP_BETA',[])
    assert len(plot.messages)==2 and not plot.shown


def test_spray_complete_time_origin_and_repeated_requests(plot):
    rows=[[i,t,0,0,0,0,0,0,b] for i,(t,b) in enumerate([(0,0),(.001,0),(.003,1.1),(.004,1.8),(.006,1.3),(.007,0),(.008,.4)])]
    figs=plot.run('DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY',rows)
    assert len(figs)==1
    np.testing.assert_allclose(figs[0].axes[0].lines[0].get_xdata(),[0,.001,.003,.004,.005],atol=1e-12)
    np.testing.assert_allclose(figs[0].axes[0].lines[0].get_ydata(),[1.1,1.8,1.3,0,.4])
    assert figs[0].axes[0].get_xlabel()=='Time (s)'
    again=plot.run('DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY',rows)
    assert len(again)==2 and plot.shown==again


def test_zero_spray_and_histogram_counts(plot):
    assert not plot.run('DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY',[[0,0,0,0,0,0,0,0,0]])
    figs=plot.run('WCA_HIST',[[0,0,0,30],[1,0,0,50],[2,0,0,'bad'],[3,0,0,np.inf]])
    assert len(figs)==1 and sum(p.get_height() for p in figs[0].axes[0].patches)==2
    assert len(figs[0].axes[0].patches)==20


def test_render_and_style_failure_cleanup(plot,monkeypatch):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    def fail(*a,**kw): raise RuntimeError('Injected rendering failure')
    with monkeypatch.context() as m:
        m.setattr(FigureCanvasAgg,'draw',fail)
        assert not plot.run('DROP_BETA')
    plot.ns['style_analysis_plots']=fail
    assert not plot.run('DROP_BETA')
    assert len(plot.messages)==2 and not plot.shown


def test_multiplot_one_figure_three_axes(plot):
    fig,=plot.run('HIS_MULT')
    assert len(fig.axes)==3


def test_session_discards_provisional_and_restores_interactive(plot):
    from dropen3.ui.plot_lifecycle import PlotSession
    plt=plot.plt
    before=set(plt.get_fignums()); state=plt.isinteractive()
    plt.ion()
    try:
        with PlotSession(plt) as session:
            blank=plt.figure(); valid=plt.figure(); valid.add_subplot().plot([0,1],[0,0])
            assert not plt.isinteractive()
            assert session.show()
        assert plt.isinteractive() and set(plt.get_fignums())==before|{valid.number}
        assert blank not in plot.shown and plot.shown==[valid]
    finally:
        plt.interactive(state)


def test_no_data_artists_and_reference_lines(plot):
    f=plot.plt.figure(); ax=f.add_subplot()
    ax.set_title('Not measurements'); ax.grid(); ax.axhline(0); ax.axvline(1)
    ax.plot([0,1],[np.nan,np.inf]); ax.scatter([np.nan],[1]); ax.hist([],bins=3)
    assert not plot.has_data(f)
    ax.scatter([0],[0]); assert plot.has_data(f)


def test_secondary_direct_builder_cleanup(plot,monkeypatch):
    from dropen3.ui.analysis_plots import plot_secondary_droplets
    before=set(plot.plt.get_fignums())
    with pytest.raises(ValueError): plot_secondary_droplets(plot.plt,'UNKNOWN',SECONDARY)
    assert set(plot.plt.get_fignums())==before
    def fail(*a,**kw): raise RuntimeError('Injected plotting failure')
    monkeypatch.setattr(plot.plt,'plot',fail)
    with pytest.raises(RuntimeError): plot_secondary_droplets(plot.plt,'SECONDARY_TRACKS',SECONDARY)
    assert set(plot.plt.get_fignums())==before


def test_wls_builder_failure_after_creation(plot,monkeypatch):
    from dropen3.ui import wls_diagnostics as wls
    before=set(plot.plt.get_fignums())
    record=dict(x_pts=[1,2,3,4,5,6],y_pts=[6,5,4,3,2,1],
                x_pts_bin=[1,2,3,4,5,6],y_pts_bin=[6,5,4,3,2,1],
                peso_wls=[1,.9,.8,.7,.6,.5],dist_px=[0,1,2,3,4,5],
                x_contato=1,y_contato=6,x_contato_bin=1,y_contato_bin=6,lado='esq',frame=1)
    original=plot.plt.figure
    def fail_after_creation(*a,**kw):
        original(*a,**kw)
        raise RuntimeError('Injected WLS figure failure')
    monkeypatch.setattr(plot.plt,'figure',fail_after_creation)
    with pytest.raises(RuntimeError,match='Injected WLS figure failure'):
        wls.make_wls_figure(record,raw_frame=np.zeros((10,10,3),dtype=np.uint8),binary_frame=np.zeros((10,10),dtype=np.uint8))
    assert set(plot.plt.get_fignums())==before


def test_wls_builder_six_panels_one_window(plot):
    from dropen3.ui import wls_diagnostics as wls
    record=dict(x_pts=[1,2,3,4,5,6],y_pts=[6,5,4,3,2,1],
                x_pts_bin=[1,2,3,4,5,6],y_pts_bin=[6,5,4,3,2,1],
                peso_wls=[1,.9,.8,.7,.6,.5],dist_px=[0,1,2,3,4,5],
                x_contato=1,y_contato=6,x_contato_bin=1,y_contato_bin=6,lado='esq',frame=1)
    before=set(plot.plt.get_fignums())
    fig=wls.make_wls_figure(record,raw_frame=np.zeros((10,10,3),dtype=np.uint8),binary_frame=np.zeros((10,10),dtype=np.uint8))
    assert set(plot.plt.get_fignums())==before|{fig.number}
    assert len([ax for ax in fig.axes if ax.get_title()[:2] in ('1.','2.','3.','4.','5.','6.')])==6
    assert not plot.shown
