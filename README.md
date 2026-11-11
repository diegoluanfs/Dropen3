# Dropen3 — mechanical modular refactor

This is a **structural extraction** of the supplied `Dropen3_new.py` monolith, **not** a claim of scientific validation. It intentionally keeps original mathematical formulas, defaults, callback bodies, processing sequences, and existing errors. No scientific algorithm has been rewritten or improved.

## Run

From this directory with an environment containing its GUI/scientific dependencies:

```bash
python -m pip install -r requirements.txt
python Dropen3_new.py
# alternatively: python -m dropen3
```

Do not install on a research workstation without first reviewing dependency versions, dataset permissions, and the intended environment. The dependencies are listed but **not locked**; reproducing scientific results requires a reviewed runtime/codec/version manifest. The runtime's ability to launch the native CustomTkinter GUI has not been established by the structural extraction alone.

## Structure

- `legacy/Dropen3_new.py`: **byte-identical original reference; do not modify**.
- `Dropen3_new.py`: compatibility launcher for the modular app.
- `dropen3/application.py`: concrete app class and original initializer.
- `dropen3/compat.py`: legacy imports and global CustomTkinter appearance setup.
- `dropen3/science/legacy_methods.py`: unchanged standalone numeric and geometry functions.
- `dropen3/ui/tooltip.py`: unchanged tooltip class.
- `dropen3/ui/{layout,settings,viewport,actions}.py`: GUI mixins.
- `dropen3/workflows/{segmentation,static,hysteresis,impact,media}.py`: analysis and media mixins.
- `docs/migration_map.json`: exact method-to-file original-line traceability and AST fingerprints.
- `tests/`: source AST integrity and representative headless differential checks.

## Scope and behavior caveats

- Every original `Dropen3App` method exists in the new app's inheritance tree; original `__init__` remains on the concrete `Dropen3App` class. `super()` therefore continues to resolve to the underlying CTk base class after mixins.
- Every original method body is copied without intentional edits; the tests compare canonical Python AST for every method and scientific helper.
- Class and method `__module__`, `__qualname__`, definition location, and `Dropen3App.__dict__` introspection necessarily change when methods move to mixins. Runtime monkey-patching of functions via the legacy launcher namespace may no longer affect the extracted method's module globals. These compatibility differences require an explicit decision if external consumers depend on them.
- Original commented code, module-level historical prose and intermediate comments are retained in the immutable original; active method/function bodies are preserved in modules.
- `plot_graph` remains large and mixes responsibilities. It is moved verbatim for safety, not rewritten into smaller algorithms. Further decomposition must be tested independently.
- Some original callbacks appear to reference missing handlers, including `processar_frame_histerese_polinomial`, `processar_proximo_frame_histerese`, and `processar_proximo_frame_drop` (guarded). **No replacement handlers have been invented.**
- Some original application-controlled strings and identifiers are in Portuguese. They were not translated, to avoid changing UI/output contracts without review.
- The referenced scientific manuscript and repository HEAD were not used to approve method-specific changes in this derivative. No original-versus-new GUI equivalence, Windows/Linux compatibility, or full scientific validation is claimed.

## Verification

```bash
python -m compileall -q dropen3 Dropen3_new.py
python -m pytest -q
```

Source-level AST integrity can run without GUI imports. Runtime comparison uses a minimal CustomTkinter stub only for import-time inspection when CustomTkinter is not installed; that is **not** a GUI validation. A passing AST check confirms preservation of Python syntax trees for copied bodies, not identity of all runtime behavior.

## Next evidence gate

Before merging/replacing the existing application, compare representative original and modular workflows using approved datasets, record exact NumPy/OpenCV/SciPy/Matplotlib/codec versions, validate native Windows and Linux interactions, and obtain a researcher decision for any changes affecting scientific results.

## Note for Windows / Python 3.12 (v1.1)

The v1.1 compatibility patch corrects two test harness problems in the original v1 release. The migration manifest now contains portable source fingerprints. No `legacy/Dropen3_new.py` or extracted application method was modified. Extract the patch-only ZIP **at the project root** (the folder containing `tests`, `docs`, and `dropen3`), overwriting the included test and documentation files only. Then run:

```powershell
py -m pytest -q
py Dropen3_new.py
```

If the GUI fails, collect the complete exception and installed dependency versions; passing the source checks is not equivalent to validating native GUI operation.
