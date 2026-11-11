# Dropen3 structural extraction — validation report

## Source identity

- Input: `Dropen3_new.py` supplied by the user.
- Immutable copy: `legacy/Dropen3_new.py`.
- SHA-256: `17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659`.
- Physical lines: 7,674.
- Scope: structural extraction only; no intentional numerical/algorithmic correction or interface translation.

## Checks actually executed

Environment: Linux 6.18.57 (x86_64), Python 3.13.5. Libraries available: numpy 2.3.5, opencv-python 4.13.0.92, scipy 1.17.0, pandas 2.2.3, Pillow 12.3.0, matplotlib 3.10.8, pytest 9.0.2. `customtkinter` was not installed.

- `python -m compileall -q dropen3 Dropen3_new.py` — **PASS**.
- `python -m pytest -q` — **16 passed** (source integrity and representative synthetic differential checks).
- All **79** original `Dropen3App` Python method ASTs were matched to one migrated implementation, including exact signature/defaults, statement bodies and operation ordering. Every migrated method has a source line range and AST fingerprint in `migration_map.json` — **PASS**.
- All **11** original global-function ASTs and original `Tooltip` class AST matched — **PASS**.
- Import statements and top-level appearance settings matched in original order — **PASS**.
- Original reference source SHA-256 and physical line count matched — **PASS**.
- A headless import test using a minimal fake `customtkinter` module confirmed the migrated class resolves all original method names and signatures — **PASS**, but not a native UI validation.
- Representative synthetic differential tests covered original-versus-extracted WLS, polynomial, base/side selection, contact-angle, contour geometry and image drawing functions — **PASS** on the tested inputs only.

## Unverified

- GUI start, Windows/Linux native interaction, accessibility, visual appearance, data/UI lifecycle — **NOT VERIFIED**. Real `customtkinter` is unavailable in the test environment.
- Full differential equivalence of image/video workflows, frame-time semantics, import/export, and empirical scientific measurements — **NOT VERIFIED**.
- Scientific manuscript reconciliation and independently approved tolerances — **NOT VERIFIED** (manuscript not analyzed as part of this execution).
- Third-party dependencies resolved on target collaborator machines, Python compatibility range, codecs and packaging installations — **NOT VERIFIED**.
- Semantic correctness of existing algorithms — **NOT VERIFIED** and intentionally unchanged.
- English-only compliance — **NOT COMPLETE**: original Portuguese symbols, comments and strings were retained for behavioral fidelity.

## Source-observed risks carried forward

- Original callback dispatch references `processar_frame_histerese_polinomial` and `processar_proximo_frame_histerese` without matching method definitions in this file. It also references `processar_proximo_frame_drop`, with a protective `hasattr` check. These are observations, not proof that a user-visible workflow fails; no speculative replacements were created.
- The `current_mode` default is commented out in the original `Dropen3App.__init__`, while later code accesses the attribute; user navigation and dynamic selection should be tested.
- Original `plot_graph` spans 1,394 physical lines and remains intentionally unchanged inside `ui/actions.py`.
- Methods now belong to mixin classes. Even with identical statement ASTs, Python method `__module__`, `__qualname__`, direct `__dict__` placement, stack frames and module-level monkeypatch behavior can differ; consumers relying on these require a compatibility review.
- Extracted modules import the original scientific helpers and GUI bindings with wildcard imports to preserve global-name resolution mechanically. Explicit dependencies are a future refactor after contract tests.

## Current execution gates

- Static migration/structural fingerprint verification: **PASS**.
- Limited synthetic scientific differential verification: **PASS on tested functions and fixtures only**.
- Full behavior equivalence: **NOT VERIFIED**.
- Scientific validation: **NOT VERIFIED**.
- Manuscript/repository Phase 0 audit gate from MASTER PROMPT v3.2: **NOT COMPLETED**.
- Production release readiness: **BLOCKED** pending native GUI and scientific workflow validation.

This report must not be represented as approval from a scientific reviewer or as permission to change the original repository, merge or publish.

## v1.1 — Windows/Python 3.12 compatibility correction

Two incorrect assumptions in the original test implementation were fixed; the monolith and extracted application code were **not** changed:

1. The MRO assertion formerly required `CustomTkinter.CTk` to be the penultimate class in the full Python MRO. This is false for an installed CustomTkinter with internal Tk/scaling/appearance parent classes. Tests now assert CTk is the final **direct base** of `Dropen3App`, occurs once in MRO, and that extracted mixins do not override `__init__`.
2. The prior manifest recorded `ast.dump` SHA-256 digests using Python 3.13. AST serialization is parser-version-dependent; the source digest of the unchanged `__init__` differed in the user's Python 3.12. The manifest now additionally records a portable method-source SHA-256, and tests always check it against both legacy and extracted method text, plus current-runtime AST equivalence. The original AST digests remain a supplemental check when the interpreter minor version matches the manifest provenance.

The user-reported failure before this patch was **14 passed, 2 failed** on Windows Python 3.12, with all 2 failures in these assertions. Successful execution on that Windows installation is **not yet verified**; rerun `py -m pytest -q` and then the native GUI when available. This update does not change scientific formulas or claim scientific validity.
