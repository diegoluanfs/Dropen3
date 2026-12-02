"""Backend-independent button geometry and painting for HighGUI selection dialogs.

Toolbar pixels are reserved *outside* the scientific frame. The same geometry
is used for rendering and hit testing, so toolbar clicks never select points.
"""

import cv2
from .appearance import value

BAR_BACKGROUND = (32, 35, 39)  # OpenCV BGR
BUTTON_BACKGROUND = (57, 62, 68)
BUTTON_DISABLED = (40, 43, 47)
BUTTON_BORDER = (99, 108, 116)
TEXT_COLOR = (238, 238, 238)
DISABLED_TEXT = (145, 148, 150)
CONFIRM_BACKGROUND = (62, 113, 53)
CANCEL_BACKGROUND = (62, 57, 105)
ROW_HEIGHT = 35
BUTTON_HEIGHT = 26
PADDING = 7
GAP = 5
FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = float(value("video", "toolbar_scale"))


def toolbar_layout(width, top, controls):
    """Return (button rectangles, toolbar height), wrapping on narrow windows.

    Each rectangle is (action, label, x1, y1, x2, y2); right/bottom are exclusive.
    """
    if not controls:
        return (), 0
    layout = []
    x, row = PADDING, 0
    for action, label in controls:
        text_width = cv2.getTextSize(label, FONT, FONT_SCALE, 1)[0][0]
        button_width = min(width - 2 * PADDING, max(45, text_width + 20))
        if x > PADDING and x + button_width > width - PADDING:
            x, row = PADDING, row + 1
        y1 = top + PADDING + row * ROW_HEIGHT
        layout.append((action, label, x, y1, x + button_width, y1 + BUTTON_HEIGHT))
        x += button_width + GAP
    height = PADDING * 2 + (row + 1) * ROW_HEIGHT
    return tuple(layout), height


def draw_toolbar(canvas, top, height, buttons, enabled):
    """Paint only the reserved toolbar, not any frame or original image pixels."""
    if height <= 0:
        return
    canvas[top:top + height] = BAR_BACKGROUND
    for action, label, x1, y1, x2, y2 in buttons:
        active = enabled(action)
        # A live binary viewer uses Live/Close in place of the selector's
        # Confirm/Cancel, keeping the same green/red visual semantics.
        background = (CONFIRM_BACKGROUND if action in ("confirm", "live") else
                      CANCEL_BACKGROUND if action in ("cancel", "close") else BUTTON_BACKGROUND)
        if not active:
            background = BUTTON_DISABLED
        cv2.rectangle(canvas, (x1, y1), (x2 - 1, y2 - 1), background, -1)
        cv2.rectangle(canvas, (x1, y1), (x2 - 1, y2 - 1), BUTTON_BORDER, 1)
        (tw, th), _ = cv2.getTextSize(label, FONT, FONT_SCALE, 1)
        tx = x1 + max(2, (x2 - x1 - tw) // 2)
        ty = y1 + (y2 - y1 + th) // 2
        cv2.putText(canvas, label, (tx, ty), FONT, FONT_SCALE,
                    TEXT_COLOR if active else DISABLED_TEXT, 1, cv2.LINE_AA)


def draw_frame_slider(canvas, *, top, frame_index, total_frames):
    """Draw the same frame seek bar in HighGUI selectors and Tk previews.

    `total_frames` is the actual number of available frames (not last index).
    The buffer belongs to the caller and must be separate from video pixels.
    """
    width = canvas.shape[1]
    canvas[top:] = (23, 25, 25)
    left, right = 20, width - 21
    bar_y = top + 32
    count = max(1, int(total_frames))
    index = max(0, min(int(frame_index), count - 1))
    fraction = index / max(1, count - 1)
    thumb = round(left + fraction * (right - left))
    cv2.putText(canvas, f"Frame: {index} / {count - 1}",
                (left, top + 16), cv2.FONT_HERSHEY_SIMPLEX,
                float(value("video", "frame_counter_scale")),
                (80, 235, 95), 1, cv2.LINE_AA)
    cv2.line(canvas, (left, bar_y), (right, bar_y), (95, 95, 95), 4)
    cv2.line(canvas, (left, bar_y), (thumb, bar_y), (70, 160, 230), 4)
    cv2.circle(canvas, (thumb, bar_y), 7, (235, 235, 235), -1)
