"""Display-only Canny overlay for the raw Home media frame.

The input pixels and analysis data are never modified. The edge extraction
parameters intentionally preserve the earlier Dropen3 Edge Detection logic.
"""

import cv2
import numpy as np


def render_source_edges(frame):
    """Return (annotated BGR copy, largest contour or None)."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    median = np.median(blur)
    lower = int(max(0, (1.0 - 0.33) * median))
    upper = int(min(255, (1.0 + 0.33) * median))
    edged = cv2.Canny(blur, lower, upper)
    kernel = np.ones((3, 3), np.uint8)
    edged = cv2.dilate(edged, kernel, iterations=1)
    contours, _ = cv2.findContours(edged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    overlay = frame.copy()
    if not contours:
        return overlay, None
    largest = max(contours, key=cv2.contourArea)
    cv2.drawContours(overlay, [largest], -1, (0, 255, 0), 2)
    return overlay, largest
