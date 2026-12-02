"""Independent original-media and analysis-preview presentation contexts.

The original video uses its own VideoCapture and frame index. The analysis
pipeline retains its own captures and scientific state; toggling Home never
seeks an analysis capture, clears measurements, or restarts an analysis.
"""
from __future__ import annotations

import os
import cv2

from .source_edges import render_source_edges
from .appearance import value


class MediaHomeMixin:
    def _init_media_homes(self):
        self._active_media_view = 'original'
        self._original_path = None
        self._original_capture = None
        self._original_frame = None
        self._source_edge_contour = None
        self._original_frame_idx = 0
        self._original_total_frames = 0
        self._original_after_id = None
        self._original_playing = False
        self._original_finished = False
        self._analysis_latest_frame = None
        self._analysis_context_active = False
        self._home_view_settings = {
            'original': (1.0, None, 0.5, 0.5),
            'analysis': (1.0, None, 0.5, 0.5),
        }

    def _sync_home_play_button(self):
        """Reflect the active *viewer* rather than the other viewer's state.

        A completed original video remains RESTART after switching to Analysis
        Home. The independent analysis preview never inherits that state.
        """
        if not hasattr(self, 'btn_play'):
            return
        if getattr(self, '_active_media_view', 'original') == 'original':
            if self._original_playing:
                label = 'PAUSE'
            elif self._original_finished:
                label = 'RESTART'
            else:
                label = 'START'
        else:
            label = 'PAUSE' if getattr(self, 'video_playing', False) else 'START'
        self.btn_play.configure(text=label)

    def _stop_original_playback(self):
        """Pause playback without discarding whether the end was reached."""
        self._original_playing = False
        pending = getattr(self, '_original_after_id', None)
        if pending is not None:
            self.after_cancel(pending)
            self._original_after_id = None
        self._sync_home_play_button()

    def _close_original_media(self):
        self._stop_original_playback()
        cap = getattr(self, '_original_capture', None)
        if cap is not None:
            cap.release()
        self._original_capture = None

    def _reset_media_homes(self):
        self._close_original_media()
        self._init_media_homes()
        self.show_edges = False
        self._sync_edge_detection_button()

    def _sync_edge_detection_button(self):
        """Keep Edge Detection state visible without touching either video."""
        button = getattr(self, 'btn_edge_detection', None)
        if button is None:
            return
        state = 'on' if getattr(self, 'show_edges', False) else 'off'
        button.configure(
            fg_color=value('interface', f'edge_detection_{state}_color'),
            hover_color=value('interface', f'edge_detection_{state}_hover_color'),
        )

    def _remember_original_media(self, path):
        if not path:
            return False
        path = os.path.abspath(os.fspath(path))
        if path == getattr(self, '_original_path', None):
            return True
        self._close_original_media()
        self._original_path = path
        self.show_edges = False
        self._sync_edge_detection_button()
        self._original_frame = None
        self._source_edge_contour = None
        self._original_frame_idx = 0
        self._original_total_frames = 0
        self._original_finished = False
        self._sync_home_play_button()
        self._analysis_latest_frame = None
        self._analysis_context_active = False
        self._home_view_settings = {
            'original': (1.0, None, 0.5, 0.5),
            'analysis': (1.0, None, 0.5, 0.5),
        }
        return True

    def _activate_analysis_source(self, path):
        self._remember_original_media(path)
        self._analysis_context_active = True
        if hasattr(self, 'canvas_view') and hasattr(self, 'table_container') and hasattr(self, 'slider_pan_lateral'):
            self._switch_home_context('analysis')
        else:
            self._active_media_view = 'analysis'

    def _ensure_original_media(self):
        from ..workflows.media_types import media_kind
        path = getattr(self, '_original_path', None)
        if not path or not os.path.isfile(path):
            return False
        kind = media_kind(path)
        if kind == 'image':
            if self._original_frame is None:
                frame = cv2.imread(path)
                if frame is None or not frame.size:
                    return False
                self._original_frame = frame.copy()
                self._original_total_frames = 1
            return True
        if kind != 'video':
            return False
        cap = getattr(self, '_original_capture', None)
        if cap is None or not cap.isOpened():
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                cap.release()
                return False
            self._original_capture = cap
            self._original_total_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        return True

    def _seek_original_frame(self, index):
        if not self._ensure_original_media():
            return False
        if self._original_capture is not None:
            cap = self._original_capture
            requested = max(0, min(int(index), self._original_total_frames - 1))
            cap.set(cv2.CAP_PROP_POS_FRAMES, requested)
            ok, frame = cap.read()
            if not ok or frame is None:
                return False
            self._original_frame = frame.copy()
            self._original_frame_idx = requested
        else:
            self._original_frame_idx = 0
        # Seeking away from the end makes playback resumable; seeking to the
        # last decoded video frame produces RESTART even via slider/Next.
        self._original_finished = (
            self._original_capture is not None
            and self._original_total_frames > 1
            and self._original_frame_idx >= self._original_total_frames - 1
        )
        if getattr(self, '_active_media_view', None) == 'original':
            self._present_home_frame(self._original_frame)
            self._sync_frame_controls()
        self._sync_home_play_button()
        return True

    def _save_home_settings(self):
        view = getattr(self, '_active_media_view', 'original')
        if callable(getattr(getattr(self, 'pan_x_var', None), 'get', None)):
            self._home_view_settings[view] = (
                self.zoom_factor, self.roi_zoom,
                self.pan_x_var.get(), self.pan_y_var.get(),
            )

    def _switch_home_context(self, view):
        if view not in {'original', 'analysis'}:
            raise ValueError('Unknown media view')
        current = getattr(self, '_active_media_view', 'original')
        if current != view:
            self._save_home_settings()
            if current == 'original':
                self._stop_original_playback()
            self._active_media_view = view
            zoom, roi, px, py = self._home_view_settings[view]
            self.zoom_factor = zoom
            self.roi_zoom = roi
            self.pan_x_var.set(px)
            self.pan_y_var.set(py)
        # Switching viewers must not change analysis or edge-detection state.
        self.table_container.pack_forget()
        self.slider_pan_lateral.place(relx=0.5, rely=1.0, anchor='s', relwidth=0.75, y=-10)
        self.slider_pan_inferior.place(relx=1.0, rely=0.5, anchor='e', relheight=0.75)
        self.canvas_view.pack(fill='both', expand=True)
        self._sync_frame_controls()
        self._sync_home_play_button()

    def _present_home_frame(self, frame):
        if frame is None:
            return
        # The original frame is immutable and independent of analysis preview.
        # Apply overlays to a separate display copy so stepping/playback never
        # accumulates green contours on the source pixels or analysis results.
        display = frame.copy()
        if getattr(self, '_active_media_view', 'original') == 'original':
            self._source_edge_contour = None
            if getattr(self, 'show_edges', False):
                display, self._source_edge_contour = render_source_edges(frame)
        self._viewport_frame = display
        # Legacy processing methods may use this as their own working buffer;
        # do not replace it with source frames while a method is in progress.
        if self.img_result_original is None:
            self.img_result_original = frame.copy()
        self._render_view(self._viewport_frame)

    def show_source_home_view(self):
        path = getattr(self, '_original_path', None) or getattr(self, 'video_path', None)
        if not path:
            self.lbl_status.configure(text='No original media loaded.')
            return
        self._remember_original_media(path)
        if not self._ensure_original_media():
            self.lbl_status.configure(text='Unable to open original media.')
            return
        self._switch_home_context('original')
        if self._original_frame is None:
            if not self._seek_original_frame(self._original_frame_idx):
                self.lbl_status.configure(text='Unable to open original media.')
                return
        else:
            self._present_home_frame(self._original_frame)
        self.lbl_status.configure(text='Original media (unaltered): ' + os.path.basename(path))

    def show_analysis_home_view(self):
        self._switch_home_context('analysis')
        frame = getattr(self, '_analysis_latest_frame', None)
        if frame is None:
            # The analysis might not yet have produced its first frame.
            self.canvas_view.configure(image='', text='No analyzed frame available yet.')
            self.canvas_view.image = None
            self._viewport_frame = None
            self.lbl_status.configure(text='Waiting for an analyzed frame. Original media is unchanged.')
            return
        self._present_home_frame(frame)
        self.lbl_status.configure(text='Analysis preview: latest processed frame (results preserved).')

    def _step_original_frame(self, direction):
        if getattr(self, '_active_media_view', None) != 'original':
            return
        self._stop_original_playback()
        if self._ensure_original_media():
            self._seek_original_frame(self._original_frame_idx + direction)

    def _seek_original_from_slider(self, value):
        if getattr(self, '_active_media_view', None) != 'original':
            return
        self._stop_original_playback()
        self._seek_original_frame(round(float(value)))

    def _toggle_original_playback(self):
        if getattr(self, '_active_media_view', None) != 'original':
            return
        if self._original_playing:
            self._stop_original_playback()
            return
        if not self._ensure_original_media() or self._original_total_frames <= 1:
            self._sync_home_play_button()
            return
        if self._original_finished:
            # RESTART starts a fresh playback; it does not reset analysis
            # captures, measurements, or the Analysis Home timeline.
            if not self._seek_original_frame(0):
                return
        elif self._original_frame is None and not self._seek_original_frame(0):
            return
        self._original_playing = True
        self._sync_home_play_button()
        self._run_original_loop()

    def _run_original_loop(self):
        self._original_after_id = None
        if not self._original_playing or self._active_media_view != 'original':
            return
        if self._original_frame_idx >= self._original_total_frames - 1:
            self._original_finished = True
            self._stop_original_playback()
            return
        if not self._seek_original_frame(self._original_frame_idx + 1):
            # The decoder reached EOF before its reported frame count.
            self._original_finished = True
            self._stop_original_playback()
            return
        if self._original_finished:
            self._stop_original_playback()
            return
        self._original_after_id = self.after(30, self._run_original_loop)
