# Modular extraction architecture

```text
Dropen3_new.py         (compatibility launcher)
  └── dropen3.application.Dropen3App (original initializer)
       ├── LayoutMixin       dropen3/ui/layout.py
       ├── SettingsMixin     dropen3/ui/settings.py
       ├── ViewportMixin     dropen3/ui/viewport.py
       ├── SegmentationMixin dropen3/workflows/segmentation.py
       ├── StaticMixin       dropen3/workflows/static.py
       ├── HysteresisMixin   dropen3/workflows/hysteresis.py
       ├── ImpactMixin       dropen3/workflows/impact.py
       ├── MediaMixin        dropen3/workflows/media.py
       ├── ActionsMixin      dropen3/ui/actions.py
       └── customtkinter.CTk

Independent supporting modules:
    dropen3/science/legacy_methods.py  (original global helpers)
    dropen3/ui/tooltip.py              (original Tooltip class)
    dropen3/compat.py                  (original imports + appearance defaults)

Historical source:
    legacy/Dropen3_new.py             (immutable SHA-256 baseline)
```

The extracted mixins form a transitional architecture: domain methods still reach GUI state through `self`. They have not yet been converted into truly headless services. This intentional intermediate stage avoids broad behavioral changes while creating clear boundaries for later controlled extractions and test seams.

For per-method original line provenance, consult `migration_map.json`.
