"""Representative scientific reference/new comparisons; not full method validation."""
from __future__ import annotations

import importlib.util
import math
import sys
import types
from pathlib import Path

import pytest

np = pytest.importorskip('numpy')
cv2 = pytest.importorskip('cv2')
pytest.importorskip('scipy')
pytest.importorskip('matplotlib')
pytest.importorskip('pandas')
pytest.importorskip('PIL')

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def modules():
    """No GUI is instantiated; stub missing CTk import-time functions only."""
    installed = importlib.util.find_spec('customtkinter')
    old = sys.modules.get('customtkinter')
    if installed is None:
        cached = sys.modules.get('dropen3.compat')
        fake = cached.ctk if cached is not None else types.ModuleType('customtkinter')
        if cached is None:
            fake.CTk = type('CTk', (object,), {})
            fake.set_appearance_mode = lambda *_: None
            fake.set_default_color_theme = lambda *_: None
        sys.modules['customtkinter'] = fake
    try:
        from dropen3 import application
        from dropen3.science import legacy_methods
        spec = importlib.util.spec_from_file_location('dropen3_test_immutable_legacy', ROOT / 'legacy/Dropen3_new.py')
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        yield reference, legacy_methods, application
    finally:
        if installed is None:
            if old is None:
                sys.modules.pop('customtkinter', None)
            else:
                sys.modules['customtkinter'] = old


def assert_same(a, b):
    if isinstance(a, (tuple, list)):
        assert type(a) is type(b)
        assert len(a) == len(b)
        for x, y in zip(a, b):
            assert_same(x, y)
    elif isinstance(a, np.ndarray):
        np.testing.assert_array_equal(a, b, strict=True)
    elif a is None:
        assert b is None
    elif isinstance(a, (float, np.floating)) and math.isnan(a):
        assert math.isnan(b)
    else:
        assert a == b


def synthetic_contour():
    x = np.arange(101, dtype=np.float64)
    y = np.round(195 - 0.04 * (x - 50) ** 2).astype(np.int32)
    return np.column_stack((x.astype(np.int32), y)).reshape(-1, 1, 2)


@pytest.mark.parametrize('method, args', [
    ('pontos_proximos_base', (synthetic_contour().reshape(-1,2), 185, 40)),
    ('separar_lados', (synthetic_contour().reshape(-1,2),)),
    ('calcular_angulo_dropy', (np.array([[0,100],[5,110],[10,130],[15,115],[20,100]]),'esq')),
    ('angulo_interno_base', (synthetic_contour(), 185)),
    ('angulo_interno_base_wls', (synthetic_contour(), 185)),
    ('angulo_interno_base_polinomial', (synthetic_contour(), 185)),
    ('calcular_angulo_wls', (np.array([[0,100],[5,104],[10,115],[15,125],[20,126],[25,122]]),'esq')),
])
def test_methods_match_original_on_synthetic_inputs(modules, method, args):
    original, extracted, _ = modules
    with np.errstate(all='ignore'):
        expected = getattr(original,method)(*args)
        actual = getattr(extracted,method)(*args)
    assert_same(expected, actual)


@pytest.mark.parametrize('name,args', [
    ('calcular_diametro',(synthetic_contour(),)),
    ('desenhar_tangentes',((20,160),(80,160),np.array([[15,145],[17,150],[20,160]]),np.array([[80,160],[82,153],[85,145]]))),
    ('desenhar_arco_angulo',((30,160),45,'esq')),
])
def test_drawing_and_return_values_match_reference(modules, name, args):
    original, extracted, _ = modules
    source = np.zeros((220,220,3),dtype=np.uint8)
    left=source.copy(); right=source.copy()
    expected=getattr(original,name)(left,*args)
    actual=getattr(extracted,name)(right,*args)
    assert_same(expected,actual)
    np.testing.assert_array_equal(left,right)


def test_public_methods_resolve_and_have_same_signatures(modules):
    import inspect
    original, _, app = modules
    source = vars(original.Dropen3App)
    target = app.Dropen3App
    original_methods = {n: obj for n, obj in source.items() if inspect.isfunction(obj)}
    assert len(original_methods) == 79
    for name, method in original_methods.items():
        replacement = getattr(target,name)
        assert inspect.signature(method) == inspect.signature(replacement), name
    # Direct inheritance is stable; the *last-but-one MRO entry* is not.
    # CustomTkinter.CTk has its own internal base classes, so locating it at
    # target.__mro__[-2] is an invalid assumption under real CustomTkinter.
    ctk_class = __import__('customtkinter').CTk
    assert target.__bases__[-1] is ctk_class
    assert target.__mro__.count(ctk_class) == 1
    # A nested presentation-only mixin (MediaHomeMixin) can add an MRO entry.
    assert target.__mro__.index(ctk_class) == len(target.__bases__) + 1
    assert all('__init__' not in mixin.__dict__ for mixin in target.__bases__[:-1])
