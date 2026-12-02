"""English, display-only hints in a fixed green banner above selection pixels."""
import cv2
from .appearance import value

GREEN = (80, 235, 95)  # BGR
FONT = cv2.FONT_HERSHEY_SIMPLEX
SCALE = float(value("video", "guidance_scale"))
LINE = int(value("video", "guidance_line_height"))
PADDING = 8
# Each selection stage uses a stable, distinct dark banner color (BGR).
# Bright-green instruction text remains readable and stays outside image pixels.
STAGE_BANNERS = {
    "frame": (61, 39, 29),
    "background": (46, 54, 27),
    "baseline": (58, 31, 54),
    "baseline_confirm": (33, 49, 68),
    "manual_baseline": (58, 43, 30),
    "roi": (49, 54, 37),
    "three_points": (59, 33, 43),
    "review_roi": (39, 58, 36),
    "review_edges": (45, 40, 61),
    "review_points": (53, 45, 35),
    "review_fit": (36, 51, 49),
}
BINARY_PREVIEW = (
    "Binary preview | Live displays the latest frame.",
    "Previous/Next: history | Wheel: zoom | Drag: pan | F: fit",
)
ZOOM = "Wheel/buttons: zoom | Left drag when zoomed: pan | F: fit | Ctrl+C: copy"
FRAME_SELECT = (
    "Choose a reference frame for baseline selection.",
    "Next: baseline step | Slider, A/D, Left/Right: video frames | Enter: select", ZOOM,
)
BACKGROUND = (
    "Choose a background frame before droplet impact.",
    "Next: baseline step | Slider, A/D, Left/Right: video frames | Enter: select", ZOOM,
)
BASE_AUTO = (
    "Click two points along the solid surface (baseline).",
    "Previous: reference frame | Next: continue after two points | R: reset", ZOOM,
)
BASE_CONFIRM = (
    "Click two points along the solid surface (baseline).",
    "Previous/Next: selection steps | A/D, arrows, slider: frames | R: reset", ZOOM,
)
MANUAL_BASE = (
    "Click two points on the solid surface to define the baseline.",
    "A/D, slider or arrows: video frames | Enter or Esc: finish", ZOOM,
)
ROI = (
    "Select a rectangle around the droplet and relevant surface.",
    "Previous: baseline | Next/Enter: accept | R: reset selection",
    "At zoom >1: left drag pans; hold Shift and drag to select ROI. Ctrl+C: copy",
)
THREE_POINTS = (
    "Click point 1 on the baseline, point 2 at the contact point,",
    "then point 3 along the droplet edge to define the angle.", ZOOM,
)
REVIEW_ROI = (
    "Review the region of interest.",
    "Y: accept | R: select again | Esc: cancel", ZOOM,
)
REVIEW_EDGES = (
    "Review the detected binary edges. Press any key to continue.", ZOOM,
)
REVIEW_POINTS = (
    "Review the sampled measurement points. Press any key to continue.", ZOOM,
)
REVIEW_FIT = (
    "Review detected edges and the fitted result.",
    "Enter: continue | Esc: cancel", ZOOM,
)


def banner_color(instructions):
    """Return a deterministic color so changing the instruction changes the banner."""
    stages = {
        FRAME_SELECT: "frame", BINARY_PREVIEW: "frame", BACKGROUND: "background",
        BASE_AUTO: "baseline", BASE_CONFIRM: "baseline_confirm",
        MANUAL_BASE: "manual_baseline", ROI: "roi",
        THREE_POINTS: "three_points", REVIEW_ROI: "review_roi",
        REVIEW_EDGES: "review_edges", REVIEW_POINTS: "review_points",
        REVIEW_FIT: "review_fit",
    }
    return STAGE_BANNERS.get(stages.get(tuple(instructions)), (23, 25, 25))


def wrapped_lines(width, instructions, scale=SCALE):
    """Measure actual glyphs; wrap to fit even narrow windows."""
    lines = []
    for instruction in instructions:
        current = ""
        for word in instruction.split():
            candidate = f"{current} {word}".strip()
            if current and cv2.getTextSize(candidate, FONT, scale, 1)[0][0] > width - 2 * PADDING:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines


def guidance_layout(width, height, instructions):
    if not instructions:
        return [], SCALE, LINE, 0
    for scale in (SCALE, SCALE * 0.85, SCALE * 0.72, SCALE * 0.60, SCALE * 0.49):
        lines = wrapped_lines(width, instructions, scale)
        line_height = max(12, round(LINE * scale / SCALE))
        band_height = (len(lines) + 1) * line_height + 2 * PADDING
        if band_height <= height - 40:
            return lines, scale, line_height, band_height
    raise ValueError("The selection window is too small for its instructions.")


def guidance_height(width, instructions, height=800):
    return guidance_layout(width, height, instructions)[3]


def draw_guidance(canvas, instructions, status=""):
    """Only modify the reserved band, never acquired or measurement pixels."""
    lines, scale, line_height, height = guidance_layout(canvas.shape[1], canvas.shape[0], instructions)
    if not height:
        return
    band = canvas[:height]
    band[:] = banner_color(instructions)
    # Status is supplementary; shorten it rather than increasing header height.
    while status and cv2.getTextSize(status, FONT, scale, 1)[0][0] > canvas.shape[1] - 2 * PADDING:
        status = status[:-1]
    for i, line in enumerate(lines + [status]):
        cv2.putText(band, line, (PADDING, PADDING + line_height - 5 + i * line_height), FONT, scale, GREEN, 1, cv2.LINE_AA)
