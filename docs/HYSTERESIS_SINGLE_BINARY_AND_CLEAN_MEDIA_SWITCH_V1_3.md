# Dropen3 v1.3 — Single Binary Preview and Clean Media Replacement

## Problem

In Hysteresis, different workflows could leave more than one live binary
viewer open because preview instances were registered by window title. Selecting
another video from the **Media Loaded** confirmation also replaced the path
without fully invalidating results, binary cache, captures or pending callbacks.

## Changes

- Enforce **one** live Tk binary viewer per application session. A new preview
  closes any previous preview registered under another title. Repeated updates
  under the same title reuse the existing window.
- When the user declines to reuse the previous video and confirms a **valid**
  replacement file, silently reset the prior session before loading the new
  source. Invalid selection and Cancel preserve the previous session.
- Clear WLS diagnostic history, measurement tables, cached masks, original/analysis
  preview state, Hysteresis baselines and ROI, Impact tracking, frame indices,
  zoom/pan state, and all previous media captures.
- Cancel WLS and tracked Drop Impact/secondary-analysis `after` callbacks before
  closing captures; even callbacks already queued are invalidated by generation.
- Uncheck **Show Binary Video** on media replacement. The next preview opens
  only after the user explicitly enables the checkbox.
- Explicit **Import** uses the same reset helper after validating the new file.
- Keep all scientific methods, point calculations, morphological processing,
  and WLS results algorithms unchanged.

## Verification

Run `py -3.12 -m pytest tests/test_binary_singleton_media_replacement.py -v` and
`py -3.12 -m pytest -q` on Windows. With Hysteresis running, verify that no more
than one binary window exists. Decline the **Media Loaded** reuse prompt, select
another video, then verify fresh results and unselected Show Binary Video.

**Note:** automated tests exercise Tk windows on Linux through a virtual display;
verify native Windows behavior with real videos before release.
