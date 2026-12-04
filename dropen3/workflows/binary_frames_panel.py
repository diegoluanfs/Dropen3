"""Export actual binary preview frames, not a new threshold or measurement."""
from PIL import Image
from .binary_panel_cache import current_binary_cache
from .wls_panel_cache import PanelError
from .wls_masked_panel import draw_info_badge

TITLE = 'Generate Binary Frames Panel'


def validate_binary_selection(cache, plan):
    if cache.failed or cache.closed:
        raise PanelError(cache.failed or 'Binary analysis session closed.')
    missing = [str(index) for index in plan.indices if index not in cache.records]
    if missing:
        raise PanelError('No binary mask available for: ' + ', '.join(missing) + '. Select frames with recorded binary masks.')


def render_binary_panel(cache, plan, roi, *, show_frame_number=True):
    from .video_frames_panel import validate_export
    validate_binary_selection(cache, plan)
    w, h, width, height = validate_export(plan, roi, cache.shape, cache.total, cache.minimum)
    panel = Image.new('RGB', (width, height), 'white')
    y0, y1, x0, x1 = roi
    for pos, selected in enumerate(plan.frames):
        tile = Image.fromarray(cache.read(selected.index)[y0:y1, x0:x1]).convert('RGB')
        panel.paste(draw_info_badge(tile, selected.labels(show_frame_number=show_frame_number)),
                    ((pos % plan.columns)*(w+8), (pos // plan.columns)*(h+8)))
    return panel


def open_binary_frames_panel(app):
    from tkinter import messagebox
    from .video_frames_panel import open_video_frames_panel
    try:
        cache = current_binary_cache(app)
    except PanelError as exc:
        messagebox.showwarning(TITLE, str(exc), parent=app)
        return
    return open_video_frames_panel(app, binary_cache=cache)
