"""Scientific and plotting contract for full collaborator integration.

The new hysteresis threshold and Hungarian assignment modify scientific output;
these tests prevent silent reversion but do not validate experimental accuracy.
"""
import ast
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


class FakeTree:
    def __init__(self, rows):
        self.rows = list(rows)

    def get_children(self):
        return tuple(range(len(self.rows)))

    def item(self, index):
        return {'values': self.rows[index]}


def render_plot(monkeypatch, plot_type):
    import matplotlib
    matplotlib.use('Agg', force=True)
    import matplotlib.pyplot as plt
    # CTk is an optional GUI dependency for headless scientific-plot tests.
    import importlib.util, sys, types
    if 'customtkinter' not in sys.modules and importlib.util.find_spec('customtkinter') is None:
        fake=types.ModuleType('customtkinter')
        fake.__spec__=importlib.machinery.ModuleSpec('customtkinter', loader=None)
        fake.CTk=type('CTk',(object,),{})
        fake.set_appearance_mode=lambda *args, **kwargs: None
        fake.set_default_color_theme=lambda *_: None
        sys.modules['customtkinter']=fake
    from dropen3.ui.actions import ActionsMixin
    import dropen3.ui.actions as actions
    plt.close('all')
    def assert_nonblocking_show(*, block):
        assert block is False
    monkeypatch.setattr(actions.plt, 'show', assert_nonblocking_show)
    monkeypatch.setattr(actions, 'brand_plot_windows', lambda *args, **kwargs: None)
    main = [(0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0)]
    secondary = [
        (0, 0.0, 10, 3, 0.12, 4, 4),
        (1, 0.1, 10, 4, 0.16, 5, 4),
        (2, 0.2, 10, 5, 0.21, 6, 4),
        (0, 0.0, 15, 2, 0.07, 12, 9),
        (2, 0.2, 15, 3, 0.11, 13, 9),
    ]
    app = SimpleNamespace(tree=FakeTree(main),tree_secondary=FakeTree(secondary),min_pontos_fit=4)
    ActionsMixin.plot_graph(app, plot_type)
    fig=plt.gcf()
    assert fig.axes, plot_type
    return fig, fig.axes[0]


@pytest.mark.parametrize('plot_type', ['DROP_DROPLET_DIST','SECONDARY_HISTOGRAM'])
def test_canonical_collaborator_histogram_one_maximum_per_id(monkeypatch,plot_type):
    import matplotlib.pyplot as plt
    fig,ax=render_plot(monkeypatch,plot_type)
    assert sum(p.get_height() for p in ax.patches)==pytest.approx(2)
    assert 'Maximum' in ax.get_xlabel()
    assert ax.get_ylabel()=='Number of Droplets'
    plt.close(fig)


def test_canonical_collaborator_tracks_group_by_id_and_time(monkeypatch):
    import matplotlib.pyplot as plt
    fig,ax=render_plot(monkeypatch,'SECONDARY_DIAM_TIME')
    assert len(ax.lines)==2
    by_label={line.get_label():line for line in ax.lines}
    np.testing.assert_allclose(by_label['Droplet 10'].get_xdata(), [0,0.1,0.2])
    np.testing.assert_allclose(by_label['Droplet 10'].get_ydata(), [0.12,0.16,0.21])
    np.testing.assert_allclose(by_label['Droplet 15'].get_ydata(),[0.07,0.11])
    plt.close(fig)


def test_full_assignment_rejects_out_of_range_and_creates_ids():
    from dropen3.workflows.spray_tracking import associate_global_droplets
    before={7:{'pos':(0,0)}}
    now=[{'pos':(0,1)},{'pos':(200,200)}]
    current,next_id=associate_global_droplets(before,now,12,max_distance=45)
    assert current[7] is now[0]
    assert current[12] is now[1]
    assert next_id==13
    far,next_id=associate_global_droplets({1:(0,0)},[{'pos':(46,0)}],9,max_distance=45)
    assert far=={9:{'pos':(46,0)}}
    assert next_id==10


def test_threshold_is_selected_as_in_collaborator_source():
    source=(ROOT/'dropen3/ui/actions.py').read_text(encoding='utf8')
    tree=ast.parse(source)
    plot=next(fn for klass in tree.body if isinstance(klass,ast.ClassDef) for fn in klass.body
              if isinstance(fn,ast.FunctionDef) and fn.name=='plot_graph')
    root=next(node for node in ast.walk(plot) if isinstance(node,ast.If) and
              isinstance(node.test,ast.Compare) and ast.unparse(node.test) == "type == 'WCA_EVO'")
    def branches(node):
        while isinstance(node,ast.If):
            yield node
            node=node.orelse[0] if len(node.orelse)==1 and isinstance(node.orelse[0],ast.If) else None
    found={}
    for item in branches(root):
        if isinstance(item.test,ast.Compare) and len(item.test.comparators)==1:
            val=item.test.comparators[0]
            if isinstance(val,ast.Constant) and isinstance(val.value,str):found[val.value]=item
    assert 'HIS_ANG_DIA_FIT_FILTER' in found
    assert 'HIS_ANG_DIA_FIT' in found
    filt=ast.get_source_segment(source,found['HIS_ANG_DIA_FIT_FILTER'])
    ordinary=ast.get_source_segment(source,found['HIS_ANG_DIA_FIT'])
    # Static threshold in filtered fit is distinct from regular WLS fit.
    assert 'limiar_estatico = 0.02' in filt
    assert 'limiar_estatico = 0.10' in ordinary
    for snippet in (filt, ordinary):
        assert 'def conter_na_caixa' in snippet
        assert "fontsize=int(value(\"charts\", 'annotation'))" in snippet
        assert 'clip_on=True' in snippet


def test_original_scientific_reference_is_not_replaced():
    import hashlib
    original=ROOT/'legacy/Dropen3_new.py'
    assert hashlib.sha256(original.read_bytes()).hexdigest() == (
        '17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659')
