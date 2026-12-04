<p align="center">
  <img src="docs/readme/hero.svg" alt="Dropen3 — scientific image analysis for wetting, contact angles and droplet impact" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/diegoluanfs/Dropen3"><img alt="Source repository" src="https://img.shields.io/badge/GitHub-Source-102b40?logo=github" /></a>
  <img alt="Python 3.12 development environment" src="https://img.shields.io/badge/Python-3.12-386aa3?logo=python&logoColor=white" />
  <img alt="Windows and Linux targets" src="https://img.shields.io/badge/Platforms-Windows%20%7C%20Linux-087e87" />
  <img alt="Scientific research software" src="https://img.shields.io/badge/Status-Research%20software-536c7c" />
</p>

<p align="center">
  <a href="#getting-started">Getting started</a> ·
  <a href="#analysis-methods">Analysis methods</a> ·
  <a href="#measurement-workflow">Workflow</a> ·
  <a href="#authors-and-affiliations">Authors</a> ·
  <a href="#citation-and-scientific-background">Citation</a>
</p>

# Dropen3

**A graphical research application for contact angle measurement, contact angle hysteresis and droplet impact analysis.**

Dropen3 brings image-based wetting characterization and video-based droplet dynamics into a single Python desktop environment. Researchers can define reference geometry, inspect segmentation and contours, review measurements frame by frame, and generate quantitative plots and visual panels without writing a separate analysis script for each experiment.

The project builds on the methodological development of **Dropen** and **DropenVideo**, extending the analysis environment to transient impact, spreading, recoil and secondary droplets. It is intended for research and teaching in surface science, materials science, interfacial phenomena and related experimental fields.

> **Research status:** Dropen3 is under active development. Software regression tests and traceability checks are not a substitute for metrological validation. Validate calibration, segmentation and measurement accuracy against appropriate reference data before reporting quantitative scientific conclusions.

## Contents

- [Capabilities](#capabilities)
- [Analysis methods](#analysis-methods)
- [Measurement workflow](#measurement-workflow)
- [Scientific outputs and visualization](#scientific-outputs-and-visualization)
- [Getting started](#getting-started)
- [Building standalone distributions](#building-standalone-distributions)
- [Software architecture](#software-architecture)
- [Reproducibility and validation](#reproducibility-and-validation)
- [Authors and affiliations](#authors-and-affiliations)
- [Citation and scientific background](#citation-and-scientific-background)
- [Contributing and support](#contributing-and-support)
- [License and availability](#license-and-availability)

## Capabilities

| Research capability | Dropen3 workflow |
| :--- | :--- |
| Static wetting | Apparent contact angles from droplet images; left, right and average values |
| Quasi-static wetting | Advancing/receding behavior and contact-line evolution from video |
| Dynamic wetting | Droplet impact, transient diameter and height, spreading factor and pre-impact conditions |
| Spray characterization | Secondary droplet counts, size distributions and tracked trajectories where available |
| Interactive inspection | Frame navigation, zoom, region selection, baseline definition and contour inspection |
| Scientific visualization | Measurement tables, fitted curves, diagnostic plots and configurable frame panels |
| Reproducible development | Modular scientific workflows, a preserved legacy reference and automated regression checks |

## Analysis methods

<p align="center"><img src="docs/readme/methods.svg" alt="Schematic comparison of static contact angle, hysteresis and droplet impact measurement families" width="100%" /></p>

*Conceptual illustrations; not experimental data or screenshots.*

### 1. Static Angle

Use this mode to measure the apparent contact angle of a sessile droplet in a still image. Define the substrate reference and the relevant image region, inspect the liquid contour and choose the appropriate available fitting procedure. Review the left and right contact angles and their average in the measurement table.

**Typical outputs:** angles versus sample, contact-angle distribution histogram, and method-specific angle comparisons. The histogram summarizes recorded average-angle values rather than performing a new angle fit.

### 2. Hysteresis

Use a video sequence to examine the evolution of contact angles and the contact diameter during advancing and receding stages. The WLS (weighted least squares) workflows support two experimental configurations:

| Method | Intended configuration |
| :--- | :--- |
| Dynamic WLS | Dynamic droplet sequence, using the background-subtraction workflow |
| Pre-deposited Drop (WLS) | A droplet already present in the reference image, using the pre-deposited segmentation workflow |

Review frame-level contour quality and fitted contact angles before interpreting advancing and receding measurements. Available visualizations include diameter and contact diameter versus time, contact angle versus time, angle–diameter relationships, fitted/filtered comparisons, combined plots and the WLS Full Diagnostic Panel.

The contact angle hysteresis is commonly expressed as the difference between advancing and receding angles: $\Delta\theta = \theta_A - \theta_R$. The extraction protocol and choice of representative angles must be reported with the result.

### 3. Drop Impact

Use high-speed video to investigate how a droplet deforms after interacting with a surface. The appropriate diameter definition depends on the selected method and the experimental question.

| Method | Analysis focus |
| :--- | :--- |
| Envelope-Diameter | Droplet envelope width and its evolution during impact |
| Interfacial Baseline | Contact-region geometry relative to the substrate baseline |
| Spray & Secondary Droplets | Primary droplet dynamics together with secondary droplet detection and tracking |

The impact workflows support transient spreading and height measurements and characterization of the incident droplet conditions. Spray-specific outputs include spray cone angle, secondary droplet counts, diameter evolution, histograms, trajectories by ID and maximum diameter per tracked droplet. Output availability depends on the method, valid measurements and tracking quality.

#### Physical quantities

| Symbol | Meaning | Typical unit |
| :--- | :--- | :--- |
| $D_0$ | Initial droplet diameter | m, mm or µm (as calibrated) |
| $D(t)$ | Method-specific transient diameter | Same as $D_0$ |
| $H(t)$ | Transient droplet height | Calibrated length |
| $U_0$ | Pre-impact velocity | m/s |
| $\beta(t)$ | Spreading factor, $D(t)/D_0$ | Dimensionless |
| $\beta_{\max}$ | Maximum spreading factor | Dimensionless |
| $t$ | Time relative to the stated reference | s or ms (as labelled) |

With consistent SI units and appropriate liquid properties (density $\rho$, dynamic viscosity $\mu$, surface tension $\sigma$), the conventional impact dimensionless groups are:

$$\mathrm{Re}=\frac{\rho U_0D_0}{\mu},\qquad \mathrm{We}=\frac{\rho U_0^2D_0}{\sigma},\qquad \mathrm{Oh}=\frac{\mu}{\sqrt{\rho\sigma D_0}}.$$

These definitions describe the scientific context of the impact workflow; the application measurements must be checked for the specific acquisition conditions. Do not mix envelope diameter and interfacial contact diameter in a comparison without stating the measurement definition.

## Measurement workflow

<p align="center"><img src="docs/readme/workflow.svg" alt="Five-stage workflow: import, calibrate, process, inspect and export" width="100%" /></p>

1. **Import:** select the analysis family and method, then load the corresponding image (Static Angle) or video (Hysteresis and Drop Impact).
2. **Calibrate:** supply the spatial scale and acquisition frame rate when required. Recording FPS is not necessarily the same as playback FPS, particularly for high-speed footage.
3. **Define references:** follow the method-specific prompts to select the background or reference frame, baseline, region of interest and any required points. Set processing parameters appropriate to the image quality.
4. **Process and inspect:** navigate between frames, inspect contour overlays and binary images, and verify the numerical Data Table. Adjust the selection or repeat processing if the contour is incorrect.
5. **Analyze and export:** open the Analyze menu for the selected method, review its charts and create numerical or visual exports supported by that workflow.

### Working with the interface

- The main viewer provides frame navigation and playback for videos, zoom and inspection controls.
- Guided selection windows identify the current operation and allow the researcher to move between stages.
- Use the frame slider or supported keyboard navigation to inspect particular frames, rather than treating playback time as physical event time.
- Save or copy individual frames where supported; use the Analyze menu for plots and multi-frame panels.
- Keep the original acquisition files unchanged and preserve their acquisition metadata.

## Scientific outputs and visualization

### Plots and Data Table

The Data Table is the numerical record produced by the current analysis. Use the corresponding Analyze options to review measured angles, diameters, heights, fitted curves and secondary-droplet statistics. The shared plot lifecycle is designed to prevent duplicate or empty figures and preserve previously opened valid plots during comparison.

<p align="center"><img src="docs/readme/beta-example.png" alt="Synthetic example of spreading factor versus time with spreading and retracting phases" width="95%" /></p>

*Illustrative synthetic curve, not measured data, a screenshot or a validation benchmark.*

For **Beta vs Time (Complete)** in Interfacial Baseline and Spray & Secondary Droplets, the horizontal axis is expressed in seconds. The Spray plot uses the first nonzero beta measurement as its displayed time origin, removing the leading zero segment while preserving subsequent measurements and temporal spacing. The underlying Data Table is not rewritten by this plotting operation. Distinguish that plot-specific origin from the absolute video time or the physical instant of first surface contact.

### Frame panels

For supported video workflows, the Analyze menu offers:

| Export | Content |
| :--- | :--- |
| Generate Frames from Video | Original video frames without scientific overlays |
| Generate Masked Frames Panel | Frames with method-specific contours and measurement overlays |
| Generate Binary Frames Panel | Binary images retained from the analysis pipeline, including available secondary-droplet masks |

Panels can be configured using frame intervals or target times, grid layout, time origin, labels and other available options. The panel workflow distinguishes requested and actual sampled times when necessary. Depending on the export and available data, PNG, TIFF, JPEG and PDF outputs can be generated. Run the corresponding analysis first for measured overlays or cached masks; unprocessed frames may not be eligible.

## Getting started

### Option A — standalone application

Check the [GitHub Releases page](https://github.com/diegoluanfs/Dropen3/releases) for an approved release. Single-file build support targets the following artifacts; the presence of build scripts does **not** imply that signed, validated binaries have already been published.

| Platform | Expected release artifact | Launch |
| :--- | :--- | :--- |
| Windows x64 | `Dropen3-Windows-x64.exe` | Open the executable |
| Linux x86_64 | `Dropen3-Linux-x86_64.AppImage` | Make executable and run |

The standalone packages are intended to bundle the Python application and its runtime dependencies. Windows prepares a version-specific local cache and uses the existing diagnostic and repair infrastructure. Linux requires a compatible native graphical environment and system libraries. If no validated release is available, follow the source installation instructions below.

On Linux:

```bash
chmod +x Dropen3-Linux-x86_64.AppImage
./Dropen3-Linux-x86_64.AppImage
```

If FUSE is unavailable and the runtime supports the option:

```bash
./Dropen3-Linux-x86_64.AppImage --appimage-extract-and-run
```

Verify the release checksum if supplied. A SHA-256 checksum detects changes to the file; it does not independently establish publisher identity.

### Option B — run from source

The recommended development environment is **Python 3.12**, Git and a working desktop display with Tk support. The project uses OpenCV, NumPy, SciPy, pandas, Matplotlib, Pillow and CustomTkinter. Dependencies are declared in `pyproject.toml`; a fully locked environment is not implied.

#### Windows (PowerShell)

```powershell
git clone https://github.com/diegoluanfs/Dropen3.git
cd Dropen3
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m dropen3
```

#### Linux (Bash)

Install a distribution-appropriate Python 3.12 environment with `venv`, Tk and the native libraries required by your OpenCV/Matplotlib graphical backends. For example, Tk is often provided by a `python3-tk` or version-specific package. Package names differ by distribution.

```bash
git clone https://github.com/diegoluanfs/Dropen3.git
cd Dropen3
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m dropen3
```

The compatibility entry point `python Dropen3_new.py` is also retained. Do not install headless OpenCV in place of the GUI-capable dependency when native selection windows are required.

### Updating an existing checkout

Save any local changes first, then run from the repository directory:

```bash
git switch main
git pull --ff-only origin main
```

Reinstall with `python -m pip install -e .` in the same environment if dependencies change. Record the current revision with `git rev-parse HEAD` before using a build for scientific work.

## Building standalone distributions

The build procedures are intended for developers, not ordinary users. See [standalone distribution documentation](docs/STANDALONE_DISTRIBUTION.md) for prerequisites, integrity checks and compatibility notes. Each platform must be built and tested on a compatible host; a Windows executable cannot also serve as a Linux binary.

<details>
<summary><strong>Windows x64 — single executable</strong></summary>

From the repository root in a Windows development environment, with the required C# compiler and Windows build prerequisites:

```powershell
py -3.12 -m pip install -e .
py -3.12 -m pip install pytest pyinstaller
& .\packaging\windows\build_standalone.ps1
```

Expected artifact: `dist/standalone/Dropen3-Windows-x64.exe`.

The existing folder-based builder is retained. The standalone launcher embeds the validated payload and repair archive, extracts a version-specific cache under `%LOCALAPPDATA%\Dropen3\versions\`, and delegates to the existing Bootstrapper. Test first launch, repeat launch, diagnosis and offline repair on a clean Windows system before publication. The executable's `--diagnose` option opens the diagnostic workflow. Code signing is a separate release requirement.

</details>

<details>
<summary><strong>Linux x86_64 — AppImage</strong></summary>

Build on the oldest Linux distribution intended to be supported, using a graphical session or Xvfb. Obtain and verify `appimagetool-x86_64.AppImage` from the [official appimagetool releases](https://github.com/AppImage/appimagetool/releases).

```bash
source .venv/bin/activate
python -m pip install -e .
python -m pip install pytest pyinstaller
chmod +x "$HOME/Downloads/appimagetool-x86_64.AppImage"
APPIMAGETOOL="$HOME/Downloads/appimagetool-x86_64.AppImage" \
  bash packaging/linux/build_linux.sh
```

Expected artifact: `dist/standalone/Dropen3-Linux-x86_64.AppImage`. Compatibility depends on glibc, native libraries and the target graphical environment. Validate the artifact on clean supported systems before release.

</details>

Both build procedures are designed to run regression checks and produce an optional SHA-256 sidecar. They do not automatically publish a GitHub release. Archive previous build outputs before rebuilding if the builder refuses to overwrite an existing artifact.

## Software architecture

Dropen3 separates the desktop application, scientific processing, visualization and deployment. The modular implementation retains an immutable legacy reference and records deliberate changes to previously extracted methods.

```text
Dropen3/
├── dropen3/
│   ├── application.py        # Application entry and GUI composition
│   ├── compat.py             # Shared scientific / GUI imports
│   ├── assets/               # Application identity and appearance
│   ├── science/              # Numerical and geometric helpers
│   ├── ui/                   # Interface, selection tools, charts and panels
│   └── workflows/            # Static, hysteresis, impact and media analysis
├── legacy/                   # Preserved original implementation
├── packaging/
│   ├── windows/              # Windows bootstrapper and build scripts
│   └── linux/                # Linux standalone build support
├── docs/                     # Technical documentation and integrity records
├── tests/                    # Regression and structural integrity checks
├── Dropen3_new.py             # Compatibility launcher
└── pyproject.toml             # Package and dependency declaration
```

| Layer | Technology |
| :--- | :--- |
| Desktop interface | Tkinter / CustomTkinter |
| Image and video processing | OpenCV / Pillow |
| Numerical processing | NumPy / SciPy |
| Tabular measurements | pandas |
| Scientific plots | Matplotlib |
| Packaging | PyInstaller, Windows C# launcher, Linux AppImage |

For implementation details, consult [the docs directory](docs/), [the workflow modules](dropen3/workflows/) and [the test suite](tests/). The legacy reference and migration/interaction manifests are part of the traceability strategy; updates to scientific code require explicit review.

## Reproducibility and validation

A passing test suite verifies specified software behavior. It does not prove measurement accuracy, equivalence to other instruments or absence of experimental bias. Before publication of a dataset, document:

- Software release or commit SHA and operating system; Python and numerical/codec dependency versions.
- Acquisition configuration, recording FPS, spatial calibration and calibration uncertainty.
- Selected analysis method, segmentation thresholds, region of interest, baseline and reference frame.
- Definitions of diameter, angle and time origin, filtering and fitted ranges.
- Raw images/videos, numerical results, discarded frames and any manual interventions.
- Reference measurements, uncertainty estimates and repeated independent experiments appropriate to the scientific question.

Perspective, resolution, motion blur, reflections, asymmetric droplets, fragmentation and finite frame rate can affect measurement validity. In particular, Weber number is sensitive to velocity uncertainty because velocity is squared. Inspect contour and tracking quality rather than relying solely on a generated curve.

### Automated checks

Within the configured development environment:

```bash
python -m pip install pytest
python -m compileall -q dropen3
python -X faulthandler -m pytest -q -rs
```

The suite covers structural integrity, representative analysis behavior, plotting, GUI interactions and packaging. Some tests may be skipped due to platform or filesystem constraints. Native GUI tests require a display (or an appropriate virtual display on Linux). See [tests](tests/) for exact coverage; use the actual test output from the release commit rather than a fixed pass-count badge.

## Authors and affiliations

The Dropen3 research manuscript identifies the following authors in this order:

| Author | Affiliation | Academic profile |
| :--- | :---: | :--- |
| **Lucas Luís Bergonzi Barcellos** | 1, 2 | [Google Scholar](https://scholar.google.com.br/citations?hl=pt-BR&user=2CKjmrcAAAAJ) |
| **Diego Luan Ferreira da Silva** | 1 | [Google Scholar](https://scholar.google.com.br/citations?user=Z51c0i0AAAAJ&hl=pt-BR) · [GitHub](https://github.com/diegoluanfs) |
| **Daniel Eduardo Weibel** | 1 | [Google Scholar](https://scholar.google.com.br/citations?hl=pt-BR&user=OMF-hA4AAAAJ) |
| **Carlo Antonini** | 2 | [Google Scholar](https://scholar.google.com/citations?user=y08irZwAAAAJ&hl=pt-BR) |
| **Marcos José Leite Santos** | 1 | [Google Scholar](https://scholar.google.com/citations?user=z2PY9TkAAAAJ&hl=pt-BR) |

**1** — Instituto de Química, Universidade Federal do Rio Grande do Sul (UFRGS), Porto Alegre, Brazil.

**2** — Department of Materials Science, University of Milano-Bicocca, Milano, Italy.

The project brings together wetting and droplet-impact research with scientific software development. The formal author-contribution statement and corresponding-author details will be provided in the approved publication. The author list above is not a substitute for that statement. Repository-related questions can be directed to [GitHub Issues](https://github.com/diegoluanfs/Dropen3/issues).

## Citation and scientific background

If Dropen3 is used in a study, cite the software revision used and, when available, the approved Dropen3 publication. For now, the following is a **provisional software citation**, not a published journal reference or an assigned DOI:

> Barcellos, L. L. B.; Ferreira da Silva, D. L.; Weibel, D. E.; Antonini, C.; Leite Santos, M. J. *Dropen3: a graphical application for contact angle and droplet impact analysis*. Research software, GitHub repository. https://github.com/diegoluanfs/Dropen3. Include the version or commit SHA and access date.

### Methodological predecessors and selected references

1. Akbari, R.; Antonini, C. Contact angle measurements: From existing methods to an open-source tool. *Advances in Colloid and Interface Science* **294** (2021), 102470. [DOI: 10.1016/j.cis.2021.102470](https://doi.org/10.1016/j.cis.2021.102470). — Dropen.
2. *Wetting characterisation on complex surfaces by an automatic open-source tool: DropenVideo*. [Publication record (PMID: 39236436)](https://pubmed.ncbi.nlm.nih.gov/39236436/). — DropenVideo.
3. Huhtamäki, T.; Tian, X.; Korhonen, J. T.; Ras, R. H. A. Surface-wetting characterization using contact-angle measurements. *Nature Protocols* **13** (2018), 1521–1538. [DOI: 10.1038/s41596-018-0003-z](https://doi.org/10.1038/s41596-018-0003-z).
4. Korhonen, J. T.; Huhtamäki, T.; Ikkala, O.; Ras, R. H. A. Reliable measurement of the receding contact angle. *Langmuir* **29** (2013), 3858–3863. [DOI: 10.1021/la400009m](https://doi.org/10.1021/la400009m).
5. Tsai, P.; Pacheco, S.; Pirat, C.; Lefferts, L.; Lohse, D. Drop impact upon micro- and nanostructured superhydrophobic surfaces. *Langmuir* **25** (2009), 12293–12298. [DOI: 10.1021/la900330q](https://doi.org/10.1021/la900330q).

The references above establish methodological context; their DOIs are not the DOI of Dropen3.

## Contributing and support

For a bug report, feature request or reproducibility question, use [GitHub Issues](https://github.com/diegoluanfs/Dropen3/issues). Include the commit SHA, operating system, analysis method, expected and observed behavior, and a shareable minimal example when possible. Do not attach unpublished experimental data or personal information without permission.

For code contributions, use a focused branch and document the scientific or interaction rationale. Add regression tests and run the complete suite before requesting a merge. Preserve the legacy reference; do not silently update integrity hashes to hide unrelated changes to scientific calculations.

## License and availability

The source repository is publicly accessible. A formal software license and an archived/citable release should be confirmed by the authors before broader redistribution. Public visibility alone does not grant an open-source license. Consult any license notice supplied with the relevant release and contact the authors for clarification when necessary.

The definitive citation, release archive, funding and contribution declarations, approved example datasets and quantitative validation records should accompany the formal research release. The documentation illustrations in this README are original conceptual schematics and synthetic data, not unpublished manuscript figures or evidence of experimental performance.

---

<p align="center">
  <img src="dropen3/assets/logo.png" alt="Dropen3 application logo" width="90" />
</p>
<p align="center"><strong>Dropen3</strong> · Scientific image analysis for wetting and droplet dynamics<br />
Instituto de Química — UFRGS · Department of Materials Science — University of Milano-Bicocca</p>
