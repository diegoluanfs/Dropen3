"""Navigation keys for Tk and native OpenCV frame-selection windows."""
# Win32 HighGUI, GTK/X11, Qt, and legacy low-byte codes (81/83 are Q/S).
# Do not accept 81/83: indistinguishable from ordinary uppercase Q/S.
_PREVIOUS = {ord('a'), ord('A'), 2424832, 65361, 16777234}
_NEXT = {ord('d'), ord('D'), 2555904, 65363, 16777236}


def frame_direction(key):
    if key in _PREVIOUS:
        return -1
    if key in _NEXT:
        return 1
    return 0


def step_index(index, total, delta):
    return min(max(0, int(index) + delta), max(0, int(total) - 1))


def tk_frame_direction(keysym):
    return {'a': -1, 'left': -1, 'd': 1, 'right': 1}.get(keysym.lower(), 0)
