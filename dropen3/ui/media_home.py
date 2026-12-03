"""Independent original-media and analysis-preview presentation contexts.

The original video uses its own VideoCapture and frame index. The analysis
pipeline retains its own captures and scientific state; toggling Home never
seeks an analysis capture, clears measurements, or restarts an analysis.
"""
from __future__ import annotations

import os
import tkinter as tk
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
        self._analysis_has_started = False
        self._analysis_paused = False
        self._analysis_processed_frame_index = None
        self._binary_inspection_frame_index = None
        self._binary_inspection_capture = None
        self._home_view_settings = {
            'original': (1.0, None, 0.5, 0.5),
            'analysis': (1.0, None, 0.5, 0.5),
        }

    def _has_loaded_media(self):
        """True only for media accepted by Import or a method's file selector.

        Image selections must count too, because Static Angle depends on images.
        An in-progress analysis, an old table, or the active Home view alone
        must never enable these controls after the media has been reset.
        """
        from ..workflows.media_types import media_kind
        path = getattr(self, '_original_path', None)
        return bool(path and os.path.isfile(path) and media_kind(path) in ('video', 'image'))

    def _ui_workflow_stage(self):
        """0 = startup, 1 = accepted media, 2 = analysis actually started.

        This flag is independent of playback, the currently selected Home and
        analysis_active (which becomes False during Pause/after completion).
        """
        if not self._has_loaded_media():
            return 0
        return 2 if getattr(self, '_analysis_has_started', False) else 1

    def _mark_analysis_started(self):
        """Promote an accepted media to the analysis stage; pause does not undo it."""
        if not self._has_loaded_media():
            return False
        self._analysis_has_started = True
        self._sync_media_action_buttons()
        return True

    def _run_selected_method(self, method):
        """Run a sidebar method and promote only after it truly starts.

        Cancelled media/ROI dialogs do not unlock analysis-only controls.
        Static methods execute synchronously and indicate completion via table
        rows; video methods set analysis_active/vel_active on successful setup.
        """
        # Sidebar launchers build their parameter widgets before asking for a
        # video.  Keep the just-created panel across a validated media switch;
        # Import and explicit Reset must still discard old parameter widgets.
        self._analyze_session_epoch = getattr(self, '_analyze_session_epoch', 0) + 1
        previous = getattr(self, '_method_launch_preserves_adjustments', False)
        self._method_launch_preserves_adjustments = True
        try:
            result = method()
        finally:
            self._method_launch_preserves_adjustments = previous
            if self._has_loaded_media():
                running = bool(getattr(self, 'analysis_active', False) or getattr(self, 'vel_active', False))
                tree = getattr(self, 'tree', None)
                rows = bool(tree is not None and tree.get_children())
                if running or rows:
                    if running:
                        self._analysis_paused = False
                    self._mark_analysis_started()
                else:
                    self._sync_media_action_buttons()
            else:
                self._sync_media_action_buttons()
        return result

    def _sync_media_action_buttons(self):
        """Single source of truth for the three-stage toolbar lifecycle.

        The sidebar method launchers and Import remain usable at startup.
        Playback controls and Start Analysis require accepted media; the chart
        and data actions, analysis Pause/Restart require a started analysis.
        """
        stage = self._ui_workflow_stage()
        grey = value('interface', 'media_action_disabled_color')
        original = getattr(self, '_media_widget_original_styles', None)
        if original is None:
            original = self._media_widget_original_styles = {}

        specs = (
            # Top toolbar: accessible after accepted media.
            ('btn_home', 1, None),
            ('btn_edge_detection', 1, 'edge'),
            ('btn_save_image', 1, None),
            ('btn_reset_toolbar', 1, None),
            # Top toolbar: only after analysis has started.
            ('btn_analysis_home', 2, 'analysis_home'),
            ('btn_analyze', 2, 'analyze'),
            ('btn_data_table', 2, 'data_table'),
            ('btn_save_data', 2, 'save_data'),
            # Original Home-only controls: never operate on Analysis Home.
            ('btn_prev', 1, None),
            ('btn_play', 1, None),
            ('btn_next', 1, None),
            ('btn_zoom_in', 1, None),
            ('btn_zoom_out', 1, None),
            ('btn_zoom_reset', 1, None),
            ('btn_toggle_zoom', 1, None),
            # Unified analysis control is managed separately below.
            ('btn_reset_an', 1, None),
            # Analysis-specific bottom buttons.
            ('btn_restart_an', 2, None),
        )
        configured_colors = {
            'analysis_home': ('media_analysis_home_color', 'media_analysis_home_hover_color'),
            'data_table': ('media_data_table_color', 'media_data_table_hover_color'),
            'save_data': ('media_save_data_color', 'media_save_data_hover_color'),
        }
        for name, min_stage, role in specs:
            widget = getattr(self, name, None)
            if widget is None:
                continue
            if name not in original:
                original[name] = {}
                for key in ('fg_color', 'hover_color'):
                    try:
                        original[name][key] = widget.cget(key)
                    except (AttributeError, ValueError, TypeError):
                        pass
            enabled = stage >= min_stage
            if name in ('btn_prev', 'btn_play', 'btn_next'):
                enabled = enabled and getattr(self, '_active_media_view', 'original') == 'original'
            if not enabled:
                color, hover = grey, grey
            elif role == 'edge':
                token = 'on' if getattr(self, 'show_edges', False) else 'off'
                color = value('interface', f'edge_detection_{token}_color')
                hover = value('interface', f'edge_detection_{token}_hover_color')
            elif role == 'analyze':
                popup = self.__dict__.get('option_win')
                try:
                    is_open = popup is not None and bool(popup.winfo_exists())
                except Exception:
                    is_open = False
                token = 'on' if is_open else 'off'
                color = value('interface', f'analyze_{token}_color')
                hover = value('interface', f'analyze_{token}_hover_color')
            elif role in configured_colors:
                color, hover = (value('interface', key) for key in configured_colors[role])
            else:
                color = original[name].get('fg_color', '#1f538d')
                hover = original[name].get('hover_color', '#17416e')
            widget.configure(state='normal' if enabled else 'disabled',
                             fg_color=color, hover_color=hover)

        self._sync_analysis_play_button()

        for name in ('video_slider', 'slider_pan_lateral', 'slider_pan_inferior'):
            slider = getattr(self, name, None)
            if slider is None:
                continue
            if name not in original:
                original[name] = {}
                for key in ('button_color', 'button_hover_color', 'progress_color', 'fg_color'):
                    try:
                        original[name][key] = slider.cget(key)
                    except (AttributeError, ValueError, TypeError):
                        pass
            colors = original[name]
            if stage == 0:
                slider.configure(state='disabled', button_color=grey,
                                 button_hover_color=grey, progress_color=grey)
            else:
                slider.configure(state='normal', **{
                    key: colors[key] for key in ('button_color', 'button_hover_color', 'progress_color')
                    if key in colors
                })

    def _is_analysis_running(self):
        """Reflect the actual workflow flags (Impact also needs vel_active)."""
        if not getattr(self, 'analysis_active', False):
            return False
        return (getattr(self, 'current_mode', None) not in ('DROP', 'SPRAY_IMPACT')
                or bool(getattr(self, 'vel_active', False)))

    def _sync_analysis_play_button(self, widget=None, *, enabled=None):
        """Green Start/Continue, red Pause; grey without accepted media."""
        widget = widget or getattr(self, 'btn_start_an', None)
        if widget is None:
            return
        if enabled is None:
            enabled = self._ui_workflow_stage() >= 1
        if not enabled:
            label = 'START ANALYSIS'
            color = hover = value('interface', 'media_action_disabled_color')
        elif getattr(self, '_analysis_paused', False) and getattr(self, '_analysis_has_started', False):
            label = 'CONTINUE ANALYSIS'
            color = value('interface', 'analysis_continue_color')
            hover = value('interface', 'analysis_continue_hover_color')
        elif getattr(self, '_analysis_has_started', False) and self._is_analysis_running():
            label = 'PAUSE ANALYSIS'
            color = value('interface', 'analysis_pause_color')
            hover = value('interface', 'analysis_pause_hover_color')
        else:
            label = 'START ANALYSIS'
            color = value('interface', 'analysis_start_color')
            hover = value('interface', 'analysis_start_hover_color')
        widget.configure(text=label, state='normal' if enabled else 'disabled',
                         fg_color=color, hover_color=hover)

    def _close_binary_inspection_capture(self):
        cap = getattr(self, '_binary_inspection_capture', None)
        self._binary_inspection_capture = None
        if cap is not None:
            cap.release()

    def _inspect_binary_frame(self, frame_id):
        """Pause and show the same source frame; never rewind the science decoder.

        frame_id is the OpenCV *next-frame* position (1-based after a read).
        This read-only inspection cannot duplicate table entries or WLS history.
        """
        from ..workflows.media_types import media_kind
        path = getattr(self, '_original_path', None) or getattr(self, 'video_path', None)
        if not path or media_kind(path) != 'video' or not os.path.isfile(path):
            return False
        if frame_id is None or frame_id < 1:
            return False
        reader = getattr(self, '_binary_inspection_capture', None)
        if reader is None or not reader.isOpened():
            reader = cv2.VideoCapture(path)
            if not reader.isOpened():
                reader.release()
                return False
            self._binary_inspection_capture = reader
        index = max(0, int(frame_id) - 1)
        reader.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = reader.read()
        if not ok or frame is None:
            return False
        if self._is_analysis_running():
            self.pause_analysis()
        self._stop_original_playback()
        self._binary_inspection_frame_index = index
        if hasattr(self, 'canvas_view') and hasattr(self, 'table_container'):
            self._switch_home_context('analysis')
            self._present_home_frame(frame)
            self._sync_frame_controls()
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text=(
                f'Inspecting video frame {index}; analysis cursor remains unchanged.'
            ))
        return True

    def _restore_binary_live_preview(self):
        """Return synchronized views to the last scientifically processed frame."""
        self._binary_inspection_frame_index = None
        for viewer in tuple(getattr(self, '_binary_viewers', {}).values()):
            if getattr(viewer, 'is_open', lambda: False)():
                # Do not call go_live here: it calls us when the user clicks Live.
                viewer.index = max(0, len(viewer.history) - 1)
                viewer.follow_latest = True
                viewer._schedule_render()
        frame = getattr(self, '_analysis_latest_frame', None)
        if frame is not None and getattr(self, '_active_media_view', '') == 'analysis':
            self._present_home_frame(frame)
        if hasattr(self, 'video_slider'):
            self._sync_frame_controls()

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
        self._analyze_session_epoch = getattr(self, '_analyze_session_epoch', 0) + 1
        from .binary_viewer import close_all_binary_previews
        # WLS masked panel v1: discard export cache on media reset.
        from dropen3.workflows.wls_panel_cache import clear_wls_panel_cache
        clear_wls_panel_cache(self)
        # Spray panel export v1: discard temporary frames on media reset.
        from ..workflows.spray_panel_cache import clear_spray_panel_cache
        clear_spray_panel_cache(self)
        # Reset is an explicit end to the current media session. Turn off the
        # preview BEFORE closing windows: an already-queued analysis callback
        # must never recreate a binary window during or after reset.
        flag = getattr(self, 'show_binary_var', None)
        if flag is not None and callable(getattr(flag, 'set', None)):
            try:
                flag.set(False)
            except (AttributeError, RuntimeError, tk.TclError):
                pass  # The checkbox may already belong to a destroyed dialog.
        # Clear the most recent mask as well as the associated window name so a
        # later method selection cannot accidentally display the old analysis.
        self._binary_inspection_frame_index = None
        self._binary_last_preview_name = None
        if hasattr(self, 'ultimo_bin_img'):
            del self.ultimo_bin_img
        close_all_binary_previews(self)
        self._close_binary_inspection_capture()
        self._close_original_media()
        # Close any chart selector before disabling the Analyze action.
        popup = self.__dict__.get('option_win')
        if popup is not None:
            try:
                if popup.winfo_exists():
                    popup.destroy()
            except Exception:
                pass
        self._init_media_homes()
        self.show_edges = False
        self._sync_edge_detection_button()
        self._sync_media_action_buttons()

    def _sync_edge_detection_button(self):
        """Keep Edge Detection state visible without touching either video."""
        button = getattr(self, 'btn_edge_detection', None)
        if button is None:
            return
        if self._ui_workflow_stage() == 0:
            grey = value('interface', 'media_action_disabled_color')
            button.configure(fg_color=grey, hover_color=grey)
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
            self._sync_media_action_buttons()
            return True
        self._close_original_media()
        self._original_path = path
        self._analysis_has_started = False
        self._analysis_paused = False
        self._analysis_processed_frame_index = None
        self._binary_inspection_frame_index = None
        self._close_binary_inspection_capture()
        popup = self.__dict__.get('option_win')
        if popup is not None:
            try:
                if popup.winfo_exists():
                    popup.destroy()
            except Exception:
                pass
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
        self._sync_media_action_buttons()
        return True

    def _activate_analysis_source(self, path):
        self._remember_original_media(path)
        self._analysis_context_active = True
        if hasattr(self, 'canvas_view') and hasattr(self, 'table_container') and hasattr(self, 'slider_pan_lateral'):
            self._switch_home_context('analysis')
        else:
            self._active_media_view = 'analysis'
            self._sync_media_action_buttons()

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
        self._sync_media_action_buttons()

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
