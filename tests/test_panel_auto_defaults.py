"""Defaults are suggestions, not a second source of truth for export."""
from fractions import Fraction
from types import SimpleNamespace
from pathlib import Path
import pytest
from dropen3.workflows.panel_defaults import (suggest_defaults, choose_rate, apply_defaults,
    confirm_rate, spray_indices, advanced_settings, compact_video_information)
from dropen3.workflows.panel_frame_selection import (build_selection, FRAME_MODE, TIME_MODE,
    ABSOLUTE, missing_measurements)
from dropen3.workflows.wls_panel_cache import PanelError


def suggest(**kwargs):
    args=dict(minimum=1,total=240,available=range(138,239),reference=138,
        analysis_fps=30,file_fps=30,unit='s',shape=(768,1024))
    args.update(kwargs)
    return suggest_defaults(**args)


def selection(values,minimum=1,total=240):
    return build_selection(**values,minimum=minimum,total=total)


def test_wls_user_example():
    v,source=suggest(); p=selection(v)
    assert source=='analysis' and v['mode']==FRAME_MODE
    assert (p.rows,p.columns)==(2,3)
    assert p.indices==[138,158,178,198,218,238]
    assert p.frames[0].actual==0 and p.frames[-1].actual==Fraction(10,3)
    assert not missing_measurements(p,range(138,239).__contains__)


@pytest.mark.parametrize('minimum,unit',[(0,'ms'),(1,'s')])
def test_sparse_uses_exact_cached_ids(minimum,unit):
    ids=[minimum,minimum+4,minimum+9,minimum+12,minimum+22,minimum+51,minimum+63]
    v,_=suggest(minimum=minimum,available=ids,reference=minimum,unit=unit,analysis_fps=29.97)
    assert v['mode']==TIME_MODE
    p=selection(v,minimum)
    assert len(p.indices)==6 and p.indices[0]==ids[0] and p.indices[-1]==ids[-1]
    assert set(p.indices)<=set(ids)
    assert not missing_measurements(p,set(ids).__contains__)


@pytest.mark.parametrize('count',[1,2,3,4,5,6])
def test_short_video_has_exact_cell_count(count):
    v,_=suggest(minimum=0,total=count,available=None,reference=0,unit='ms')
    p=selection(v,0,count)
    assert p.indices==list(range(count)) and p.rows*p.columns==count


def test_impact_uses_acquisition_not_file_fps():
    v,s=suggest(minimum=0,total=200,available=None,reference=9,unit='ms',analysis_fps=10000,file_fps=30)
    p=selection(v,0,200)
    assert s=='analysis' and p.fps==10000 and p.reference==9
    assert p.indices==[0,39,78,117,156,195] and p.frames[0].actual==Fraction(-9,10)


@pytest.mark.parametrize('analysis,file,expected',[(None,30,('30','file')),('bad',0,('','unknown')),(10000,30,('10000','analysis'))])
def test_fps_provenance(analysis,file,expected):
    assert choose_rate(analysis,file)==expected


def test_bad_reference_and_outside_cached_ids():
    v,_=suggest(available=[0,12,13,240,241],reference=900)
    p=selection(v)
    assert p.reference==12 and set(p.indices)=={12,13,240}


def test_unknown_duration_uses_measured_ids():
    v,_=suggest(total=0,available=[42,44,46],reference=42)
    assert selection(v,total=0).indices==[42,44,46]


def test_large_frame_memory_limit_reduces_default_count():
    v,_=suggest(shape=(5000,5000))
    p=selection(v)
    assert p.rows*p.columns<6
    assert (p.columns*5000+(p.columns-1)*8)*(p.rows*5000+(p.rows-1)*8)<=100_000_000


class Var:
    def __init__(self,value): self.value=value
    def set(self,value): self.value=value
    def get(self): return self.value


def test_user_values_preserved_until_explicit_reset():
    v,_=suggest(); controls={k:Var(val) for k,val in v.items()}; roi=Var(''); flags={'a':Var(False)}
    apply_defaults(controls,v,roi,(768,1024),flags)
    assert roi.get()=='0, 768, 0, 1024' and flags['a'].get()
    edits=dict(initial='140',interval='11',rows='1',columns='2',reference='120',fps='60',unit='ms',origin=ABSOLUTE)
    for k,val in edits.items(): controls[k].set(val)
    roi.set('1, 100, 2, 200'); flags['a'].set(False)
    snapshot={k:var.get() for k,var in controls.items()}
    p=selection(snapshot); assert p.indices==[140,151] and p.fps==60 and p.reference==1
    assert snapshot=={k:var.get() for k,var in controls.items()} and not flags['a'].get()
    assert roi.get()=='1, 100, 2, 200'
    controls['fps'].set('0')
    with pytest.raises(PanelError): selection({k:var.get() for k,var in controls.items()})
    assert controls['fps'].get()=='0'
    newer,_=suggest(available=range(150,231),reference=150)
    apply_defaults(controls,newer,roi,(768,1024),flags)
    assert controls['initial'].get()=='150' and controls['fps'].get()=='30' and flags['a'].get()


def test_explicit_targets_not_replaced_or_reordered():
    v,_=suggest(); v.update(mode=TIME_MODE,targets='2,0,1',rows='1',columns='3',fps='20')
    assert selection(v).indices==[178,138,158]
    assert v['targets']=='2,0,1' and v['fps']=='20'


def test_file_fps_confirmation_does_not_override_user():
    calls=[]
    m=SimpleNamespace(askyesno=lambda *a,**k:calls.append(a) or False)
    assert not confirm_rate('file','30','30.0',m,None)
    assert confirm_rate('file','30','10000',m,None)
    assert confirm_rate('analysis','30','30',m,None)
    assert len(calls)==1


def test_spray_exact_png_ids(tmp_path):
    for name in ('000000000.png','000000010.png','000000020.layers.zip','raw.png','000000031.tmp'):
        (tmp_path/name).write_bytes(b'')
    cache=SimpleNamespace(directory=SimpleNamespace(name=str(tmp_path)))
    assert spray_indices(cache)==[0,10]


def test_advanced_toggle_only_visibility():
    class Widget:
        def __init__(self,*a,**k): self.kw=k; self.packed=False
        def pack(self,**k): self.packed=True
        def pack_forget(self): self.packed=False
        def winfo_manager(self): return 'pack' if self.packed else ''
        def configure(self,**k): self.kw.update(k)
    group,button=advanced_settings(None,SimpleNamespace(CTkFrame=Widget),Widget)
    assert not group.packed
    button.kw['command'](); assert group.packed
    button.kw['command'](); assert not group.packed


def test_compact_info():
    assert compact_video_information(240,30,1)=='240 frames (1–240) | File FPS: 30 | 8 s playback'
