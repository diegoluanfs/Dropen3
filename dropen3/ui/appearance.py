"""Central, data-only typography and chart appearance settings for Dropen3.

Values live in dropen3/assets/appearance.json. A future Preferences dialog can
write an override JSON and set DROPEN3_APPEARANCE_FILE to that path at startup.
No scientific settings or measurements are read from this configuration.
"""
from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parents[1] / "assets" / "appearance.json"


@lru_cache(maxsize=1)
def appearance():
    """Load checked appearance settings once per process, before creating widgets."""
    path = Path(os.environ.get("DROPEN3_APPEARANCE_FILE") or CONFIG_PATH)
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if data.get("schema_version") != 1:
        raise ValueError(f"Unsupported Dropen3 appearance schema in {path}")
    required = {
        "interface": ("family", "brand", "dialog_title", "panel_title", "section_title", "body", "small", "caption", "tooltip", "button", "entry", "table", "table_row_height"),
        "charts": ("family", "figure_width", "figure_height", "stack_panel_height", "title", "axis_label", "tick_label", "legend", "annotation", "frame_annotation", "axis_label_padding", "export_dpi"),
        "video": ("guidance_scale", "guidance_line_height", "toolbar_scale", "frame_counter_scale"),
    }
    for section, keys in required.items():
        values = data.get(section)
        if not isinstance(values, dict):
            raise ValueError(f"Missing section {section!r} in {path}")
        for key in keys:
            value = values.get(key)
            if key == "family":
                valid = isinstance(value, str) and bool(value.strip())
            else:
                valid = isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value < 10000
            if not valid:
                raise ValueError(f"Invalid {section}.{key} in {path}: {value!r}")
    return data


def value(section: str, role: str):
    return appearance()[section][role]


def font(role="body", *, bold=False, italic=False):
    """Tk and CustomTkinter-compatible font tuple based on a named UI role."""
    family = value("interface", "family")
    size = int(value("interface", role))
    flags = " ".join(flag for flag, enabled in (("bold", bold), ("italic", italic)) if enabled)
    return (family, size, flags) if flags else (family, size)


def figure_size(panels=1):
    """Single- and multiple-panel charts have a consistent physical size."""
    charts = appearance()["charts"]
    return (float(charts["figure_width"]), float(charts["figure_height"] if panels == 1 else charts["stack_panel_height"] * panels))


def ui_label(*args, role="body", **kwargs):
    import customtkinter as ctk
    kwargs.setdefault("font", font(role))
    return ctk.CTkLabel(*args, **kwargs)


def ui_button(*args, **kwargs):
    import customtkinter as ctk
    kwargs.setdefault("font", font("button"))
    return ctk.CTkButton(*args, **kwargs)


def ui_entry(*args, **kwargs):
    import customtkinter as ctk
    kwargs.setdefault("font", font("entry"))
    return ctk.CTkEntry(*args, **kwargs)


def ui_checkbox(*args, **kwargs):
    import customtkinter as ctk
    kwargs.setdefault("font", font("body"))
    return ctk.CTkCheckBox(*args, **kwargs)


def ui_segmented(*args, **kwargs):
    import customtkinter as ctk
    kwargs.setdefault("font", font("body"))
    return ctk.CTkSegmentedButton(*args, **kwargs)


def tk_label(*args, role="body", **kwargs):
    import tkinter as tk
    kwargs.setdefault("font", font(role))
    return tk.Label(*args, **kwargs)


def tk_entry(*args, **kwargs):
    import tkinter as tk
    kwargs.setdefault("font", font("entry"))
    return tk.Entry(*args, **kwargs)


def tk_button(*args, **kwargs):
    import tkinter as tk
    kwargs.setdefault("font", font("button"))
    return tk.Button(*args, **kwargs)


def reload_appearance():
    """Reload configuration for future Preferences screens.

    Widgets already on screen require reconstruction or explicit reconfiguration.
    """
    appearance.cache_clear()
    return appearance()
