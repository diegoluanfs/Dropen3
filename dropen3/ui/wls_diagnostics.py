"""Non-invasive WLS diagnostics for both Hysteresis workflows.

Scientific computations used to produce the original angle measurements are left
untouched. This module records the points *already* chosen by the WLS estimator
and creates the collaborator's six diagnostic views on demand.

Binary masks are PNG-compressed once per frame (shared by the left and right
records), and original video frames are loaded independently on demand. This
avoids duplicating uncompressed image arrays on every analysis frame.
"""
from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np
import matplotlib.pyplot as plt

from .appearance import appearance, font, ui_button, ui_entry, ui_label
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

LOG = logging.getLogger(__name__)


def clear_wls_history(app):
    """Discard diagnostics for the previous run; never reset scientific results."""
    # WLS masked panel v1: invalidate export evidence on new/restarted analysis.
    from dropen3.workflows.wls_panel_cache import clear_wls_panel_cache
    clear_wls_panel_cache(app)
    app.wls_historico = []
    app.wls_last_frame = None


def _safe_float(value):
    try:
        number = float(value)
        return number if np.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def record_wls_frame(app, *, frame_idx, fps, binary, left_points, right_points,
                     left_contact, right_contact, left_angle, right_angle,
                     offset_x=0, offset_y=0, tangent_points_requested=None):
    """Snapshot *display-only* evidence after the unmodified WLS calculation.

    The analysis frame's contact coordinates and ROI-local binary coordinates
    are stored separately; this prevents shifted annotations for pre-deposited
    drops. The binary viewer itself is never changed by this function.
    """
    if not hasattr(app, 'wls_historico'):
        clear_wls_history(app)

    try:
        idx = int(frame_idx)
        offset_x, offset_y = int(offset_x), int(offset_y)
        if idx < 1:
            return
        source_path = str(getattr(app, 'video_path', '') or '')
        binary_png = None
        if isinstance(binary, np.ndarray) and binary.size:
            success, encoded = cv2.imencode('.png', binary)
            if success:
                binary_png = encoded.tobytes()
        # A restarted frame must replace older diagnostics, never append a
        # duplicate that the diagnostic frame selector can pick accidentally.
        app.wls_historico = [r for r in app.wls_historico
                             if r.get('frame') != idx or r.get('video_path') != source_path]
        for side, points, contact, angle in (
            ('esq', left_points, left_contact, left_angle),
            ('dir', right_points, right_contact, right_angle),
        ):
            if points is None or contact is None:
                continue
            pts = np.asarray(points, dtype=float).reshape(-1, 2)
            if len(pts) < 3 or not np.isfinite(pts).all():
                continue
            x_contact = _safe_float(contact[0])
            y_contact = _safe_float(contact[1])
            if x_contact is None or y_contact is None:
                continue
            distances = np.abs(pts[:, 0] - x_contact)
            maximum = max(float(np.max(distances)), 1.0)
            weights = np.exp(-distances / maximum)
            app.wls_historico.append({
                'video_path': source_path,
                'frame': idx,                          # 1-based, matching the measurement table
                'source_index': idx - 1,              # 0-based, for VideoCapture.set
                'tempo_s': float(idx / fps) if fps else None,
                'lado': side,
                'x_contato': float(x_contact + offset_x),
                'y_contato': float(y_contact + offset_y),
                'x_contato_bin': float(x_contact),
                'y_contato_bin': float(y_contact),
                'angulo_deg': _safe_float(angle),
                'tangent_points_requested': (int(tangent_points_requested)
                                             if tangent_points_requested is not None else None),
                'tangent_points_used': int(len(pts)),
                'x_pts': (pts[:, 0] + offset_x).tolist(),
                'y_pts': (pts[:, 1] + offset_y).tolist(),
                'x_pts_bin': pts[:, 0].tolist(),
                'y_pts_bin': pts[:, 1].tolist(),
                'dist_px': distances.tolist(),
                'peso_wls': weights.tolist(),
                'bin_png': binary_png,
            })
        app.wls_last_frame = idx
    except (TypeError, ValueError, OverflowError, cv2.error) as exc:
        LOG.warning('Could not collect WLS diagnostic for frame %s: %s', frame_idx, exc)


def _history_for_active_video(app):
    active = str(getattr(app, 'video_path', '') or '')
    return [r for r in getattr(app, 'wls_historico', ())
            if r.get('video_path') == active]


def _choose_record(history, frame, side):
    matches = [r for r in history if r.get('lado') == side]
    if not matches:
        raise ValueError('No WLS observations are available for this side.')
    return min(matches, key=lambda r: (abs(int(r['frame']) - frame), -int(r['frame'])))


def _load_binary(record):
    raw = record.get('bin_png')
    if raw is None:
        return None
    return cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)


def _load_original_frame(record):
    path = record.get('video_path')
    if not path or not Path(path).is_file():
        return None
    cap = cv2.VideoCapture(path)
    try:
        if not cap.isOpened():
            return None
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(record['source_index']))
        ok, img = cap.read()
        return img if ok else None
    finally:
        cap.release()


def _angle_from_fit(poly, contact_x, side):
    derivative = float(poly.deriv()(contact_x))
    angle = float(np.degrees(np.arctan(abs(derivative))))
    if side == 'esq':
        return 180.0 - angle if derivative > 0 else angle
    return 180.0 - angle if derivative < 0 else angle


def _contact_relative_zoom(xs, ys, contact_x, contact_y):
    """Build one image-coordinate viewport *relative to the contact point*.

    The original video (panel 3) defines the field of view.  Panels 1 and 2
    translate this same viewport to their ROI-local contact coordinates.  All
    three panels therefore start with the same pixel scale and contact-point
    location, even when ROI offsets or recorded binary points differ.

    This is display-only: WLS points, angles and measurements are untouched.
    """
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    dx = np.r_[xs - float(contact_x), 0.0]
    dy = np.r_[ys - float(contact_y), 0.0]
    charts = appearance()['charts']
    margin_ratio = float(charts.get('diagnostic_contact_zoom_padding_ratio', 0.15))
    margin_min = float(charts.get('diagnostic_contact_zoom_min_padding_px', 3.0))
    margin_x = max(margin_min, float(np.ptp(dx)) * margin_ratio)
    margin_y = max(margin_min, float(np.ptp(dy)) * margin_ratio)

    x_min, x_max = float(dx.min()) - margin_x, float(dx.max()) + margin_x
    y_min, y_max = float(dy.min()) - margin_y, float(dy.max()) + margin_y

    # Matplotlib panels have a shared height/width ratio. Expand the shorter
    # dimension, preserving the contact point's position and true pixel scale.
    box_ratio = float(charts['panel_box_aspect'])
    center_x, center_y = (x_min+x_max)/2, (y_min+y_max)/2
    width = max(x_max-x_min, (y_max-y_min)/box_ratio)
    height = width * box_ratio
    return (center_x-width/2, center_x+width/2,
            center_y-height/2, center_y+height/2)


def _apply_contact_zoom(axis, relative_zoom, contact_x, contact_y):
    """Apply a shared contact-relative viewport in the target frame coordinates."""
    dx_min, dx_max, dy_min, dy_max = relative_zoom
    axis.set_xlim(float(contact_x) + dx_min, float(contact_x) + dx_max)
    # Video and binary pixels increase downwards.
    axis.set_ylim(float(contact_y) + dy_max, float(contact_y) + dy_min)
    axis.set_aspect('auto')

def make_wls_figure(record, *, raw_frame=None, binary_frame=None):
    """Build the collaborator's 2x3 panel; caller owns showing/saving the figure."""
    from dropen3.ui.plot_lifecycle import PlotSession
    with PlotSession(plt) as plot_session:
        x = np.asarray(record['x_pts'], dtype=float)
        y = np.asarray(record['y_pts'], dtype=float)
        xb = np.asarray(record['x_pts_bin'], dtype=float)
        yb = np.asarray(record['y_pts_bin'], dtype=float)
        weights = np.asarray(record['peso_wls'], dtype=float)
        distances = np.asarray(record['dist_px'], dtype=float)
        if len(x) < 3 or len(y) != len(x) or len(weights) != len(x) or len(distances) != len(x):
            raise ValueError('Incomplete WLS measurements for the selected frame.')
        if not all(np.isfinite(arr).all() for arr in (x, y, xb, yb, weights, distances)):
            raise ValueError('Invalid WLS measurements for the selected frame.')
        contact_x, contact_y = float(record['x_contato']), float(record['y_contato'])
        contact_bin_x = float(record['x_contato_bin'])
        contact_bin_y = float(record['y_contato_bin'])
        degree = 2 if len(x) >= 6 and len(np.unique(x)) >= 3 else 1
        if len(np.unique(x)) < 2:
            raise ValueError('Insufficient distinct x coordinates for the WLS fit.')
        coef_wls = np.polyfit(x, y, degree, w=weights)
        coef_ols = np.polyfit(x, y, degree)
        fit_wls, fit_ols = np.poly1d(coef_wls), np.poly1d(coef_ols)
        ang_wls = _angle_from_fit(fit_wls, contact_x, record['lado'])
        ang_ols = _angle_from_fit(fit_ols, contact_x, record['lado'])
        residuals = y - fit_wls(x)
        weighted_error = weights * np.abs(residuals)
        x_grid = np.linspace(min(float(np.min(x)), contact_x), max(float(np.max(x)), contact_x), 120)
        order = np.argsort(distances)
        # The zoom of panel 3 is the common reference for the first three panels.
        # Store relative pixel offsets so the same view can be translated to the
        # binary ROI without allowing a differently cropped mask to change scale.
        contact_zoom = _contact_relative_zoom(x, y, contact_x, contact_y)

        charts = appearance()['charts']
        fs_title = int(charts['title'])
        fs_axis = int(charts['axis_label'])
        fs_tick = int(charts['tick_label'])
        fs_legend = int(charts['legend'])
        # Six identical rectangular boxes: each colour bar is in its own inset
        # axes rather than stealing width from the charts alongside it.
        fig = plt.figure(figsize=(float(charts['figure_width'])*2.2,
                                   float(charts['figure_height'])*float(charts.get('diagnostic_height_scale', 1.55))),
                         facecolor=charts['figure_background'])
        panels = fig.subplots(2, 3)
        # Leave a small breathing space between the single-line header and the
        # first row's panel titles.  Only layout changes; data stay untouched.
        fig.subplots_adjust(left=0.06, right=0.96,
                            top=float(charts.get('diagnostic_content_top', 0.855)), bottom=0.10,
                            wspace=float(charts['panel_column_spacing']),
                            hspace=float(charts['panel_row_spacing']))
        (ax_bin, ax_pts, ax_real), (ax_fit, ax_res, ax_weights) = panels
        def add_panel_colorbar(mappable, axis):
            # inset_axes does not shrink the main axis unlike fig.colorbar(ax=...).
            color_axis = inset_axes(
                axis, width=f"{100 * float(charts['colorbar_width_fraction']):g}%",
                height="100%", loc="lower left",
                bbox_to_anchor=(1 + float(charts['colorbar_gap_fraction']), 0, 1, 1),
                bbox_transform=axis.transAxes, borderpad=0,
            )
            cb = fig.colorbar(mappable, cax=color_axis)
            cb.set_label('Weight w', fontsize=fs_axis, fontweight='bold',
                         family=charts['family'], labelpad=5)
            cb.ax.tick_params(labelsize=fs_tick)
            return cb

        bin_gray = _load_binary(record) if binary_frame is None else binary_frame
        real_bgr = _load_original_frame(record) if raw_frame is None else raw_frame

        # Top row: source binary, spatial weights, original frame + both fits.
        if bin_gray is not None:
            ax_bin.imshow(bin_gray, cmap='gray', origin='upper')
        else:
            ax_bin.scatter(xb, yb, s=7, c='black', label='Contour (binary unavailable)')
        ax_bin.scatter([contact_bin_x], [contact_bin_y], c='#00bb44', edgecolors='black', s=60, zorder=5,
                       label='Contact')
        _apply_contact_zoom(ax_bin, contact_zoom, contact_bin_x, contact_bin_y)
        ax_bin.set_title(f'1. Binary Zoom (No Weights) — Frame {record["frame"]}', fontsize=fs_title)
        ax_bin.legend(loc='upper right', fontsize=fs_legend)

        if bin_gray is not None:
            ax_pts.imshow(bin_gray, cmap='gray', origin='upper', alpha=.7)
        scatter = ax_pts.scatter(xb, yb, c=weights, s=35+130*weights, cmap='coolwarm',
                                 edgecolors='black', linewidths=.5, label='Points & Weights')
        ax_pts.scatter([contact_bin_x], [contact_bin_y], c='#00bb44', edgecolors='black', s=60, zorder=5,
                       label='Contact')
        _apply_contact_zoom(ax_pts, contact_zoom, contact_bin_x, contact_bin_y)
        ax_pts.set_title('2. WLS Weight Zoom', fontsize=fs_title)
        ax_pts.legend(loc='upper right', fontsize=fs_legend)
        add_panel_colorbar(scatter, ax_pts)

        if real_bgr is not None:
            ax_real.imshow(cv2.cvtColor(real_bgr, cv2.COLOR_BGR2RGB), origin='upper')
        else:
            ax_real.scatter(x, y, c='gray', s=8, label='Contour (original unavailable)')
        ax_real.plot(x_grid, fit_wls(x_grid), color='#d62728', lw=2, label=f'WLS Fit ({ang_wls:.2f}°)')
        ax_real.plot(x_grid, fit_ols(x_grid), color='#00d5ff', ls='--', lw=1.7, label=f'OLS Fit ({ang_ols:.2f}°)')
        ax_real.axvline(contact_x, color='#00bb44', ls=':', lw=1.7, zorder=4, label='x_contact')
        ax_real.scatter([contact_x], [contact_y], c='#00bb44', edgecolors='black', s=55, zorder=5)
        _apply_contact_zoom(ax_real, contact_zoom, contact_x, contact_y)
        ax_real.set_title('3. Original Frame + Fits', fontsize=fs_title)
        ax_real.legend(loc='best', fontsize=fs_legend)

        # Bottom row: WLS vs OLS, residuals, distance-dependent weights.
        sc_fit = ax_fit.scatter(x, y, c=weights, cmap='coolwarm', edgecolors='black', s=35,
                                label='Local points')
        ax_fit.plot(x_grid, fit_wls(x_grid), color='#d62728', lw=2, label=f'WLS {ang_wls:.2f}°')
        ax_fit.plot(x_grid, fit_ols(x_grid), color='#1f77b4', ls='--', lw=1.8, label=f'OLS {ang_ols:.2f}°')
        ax_fit.axvline(contact_x, color='#00bb44', ls=':', lw=1.5, label='x_contact')
        ax_fit.invert_yaxis()
        ax_fit.set_title('4. WLS vs. OLS Fit', fontsize=fs_title)
        ax_fit.legend(loc='best', fontsize=fs_legend)
        add_panel_colorbar(sc_fit, ax_fit)

        sc_res = ax_res.scatter(distances, residuals, s=25+100*weights, c=weights, cmap='coolwarm',
                                edgecolors='black', alpha=.9, label='Residual (size = weight)')
        ax_res.axhline(0, color='gray', ls='--')
        ax_res.plot(distances[order], weighted_error[order], color='green', marker='o', lw=1.3,
                    ms=3, label='w · |residual|')
        ax_res.set_title('5. Residuals & Weights', fontsize=fs_title)
        ax_res.legend(loc='best', fontsize=fs_legend)
        add_panel_colorbar(sc_res, ax_res)

        ax_weights.plot(distances[order], weights[order], marker='o', lw=1.4,
                        color='#1f77b4', label='Weight w = exp(-d/d_max)')
        ax_weights.set_ylim(-.05, 1.08)
        ax_weights_twin = ax_weights.twinx()
        ax_weights_twin.plot(distances[order], y[order], marker='s', ms=3, ls='--',
                             color='#ff7f0e', label='Contour Y (px)')
        ax_weights_twin.invert_yaxis()
        ax_weights_twin.set_ylabel('Contour Y (px)', fontsize=fs_axis, fontweight='bold', family=charts['family'])
        ax_weights_twin.tick_params(labelsize=fs_tick)
        ax_weights.set_title('6. WLS Weights & Contour', fontsize=fs_title)
        l1, lb1 = ax_weights.get_legend_handles_labels()
        l2, lb2 = ax_weights_twin.get_legend_handles_labels()
        # This legend belongs inside the box but away from the descending blue
        # and ascending orange traces, which meet near its upper-right corner.
        ax_weights.legend(l1+l2, lb1+lb2, loc='center left', fontsize=fs_legend)

        for axis in (ax_bin, ax_pts, ax_real, ax_fit, ax_res, ax_weights):
            axis.set_xlabel('X (px)' if axis in (ax_bin, ax_pts, ax_real, ax_fit) else 'Distance (px)',
                            fontsize=fs_axis, fontweight='bold', family=charts['family'],
                            labelpad=charts['axis_label_padding'])
            axis.set_ylabel('Y (px)' if axis in (ax_bin, ax_pts, ax_real, ax_fit) else
                            ('Residual / Penalty (px)' if axis is ax_res else 'WLS Weight'),
                            fontsize=fs_axis, fontweight='bold', family=charts['family'],
                            labelpad=charts['axis_label_padding'])
            axis.tick_params(labelsize=fs_tick, colors='#334155')
            axis.title.set_fontfamily(charts['family'])
            axis.title.set_fontweight('bold')
            axis.set_title(axis.get_title(), pad=charts['panel_title_padding'],
                           fontsize=fs_title, fontweight='bold', fontfamily=charts['family'])
            axis.set_facecolor(charts['panel_background'])
            # Equal box height/width for all six axes; zoom uses adjustable='datalim'
            # to preserve the original image-pixel aspect ratio without resizing boxes.
            axis.set_box_aspect(float(charts['panel_box_aspect']))
            for spine in axis.spines.values():
                spine.set_color(charts['panel_spine_color'])
            if axis in (ax_fit, ax_res, ax_weights):
                axis.grid(True, ls='--', alpha=float(charts['grid_alpha']),
                          color=charts['grid_color'])
            legend = axis.get_legend()
            if legend is not None:
                legend.get_frame().set_alpha(float(charts.get('diagnostic_legend_alpha', 0.94)))
                legend.get_frame().set_edgecolor('#cbd5e1')
        # Twin axes shares exactly the same geometry and should not alter columns.
        ax_weights_twin.set_box_aspect(float(charts['panel_box_aspect']))
        ax_weights_twin.tick_params(colors='#334155')
        side_label = 'LEFT' if record['lado'] == 'esq' else 'RIGHT'
        # One header row: bold analysis title on the left and muted measurement
        # metadata on the right, instead of placing the metadata below the title.
        # Keep fig._suptitle so existing exports and accessibility checks work.
        header_y = float(charts.get('diagnostic_header_y', 0.967))
        fig.suptitle(f'Full WLS Diagnostic — Frame {record["frame"]} | {side_label} | '
                     f'WLS {ang_wls:.2f}° vs OLS {ang_ols:.2f}°',
                     fontsize=fs_title, fontweight='bold', family=charts['family'],
                     x=0.06, y=header_y, ha='left', va='center')
        # These are the values recorded for the selected frame, not the current
        # Tangent Points slider settings, which may have changed afterwards.
        requested = record.get('tangent_points_requested')
        if requested is not None:
            fig.text(0.96, header_y,
                     f'Tangent Points requested: {requested}  |  Points used ({side_label}): {len(x)}',
                     ha='right', va='center', fontsize=fs_tick,
                     color=charts.get('diagnostic_metadata_color', '#64748b'),
                     family=charts['family'])
        plot_session.keep(fig)
        return fig


def open_wls_diagnostic(app):
    """Display a persistent, foreground WLS selection dialog.

    The Analyze options window used to be always-on-top. Opening this child
    while it remained visible could put the selector *behind* that window,
    which looked like an instant close on Windows. Close the former first;
    do not enter another Tk event loop or depend on widget-local references.
    """
    import tkinter as tk
    import customtkinter as ctk
    from tkinter import messagebox
    from .branding import brand_plot_windows, configure_child_window, branded_dialog_heading, position_child_window

    # If the selection already exists, foreground it instead of creating an
    # apparently disappearing second selector.
    existing = app.__dict__.get('_wls_diagnostic_selection')
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.deiconify()
                existing.lift()
                existing.focus_force()
                return existing
        except (tk.TclError, RuntimeError):
            pass
        app._wls_diagnostic_selection = None

    # The Analyze options popup is configured -topmost=True. Close it before
    # presenting the WLS selector; a transient of the main app otherwise loses
    # the stacking competition and is mistaken for a destroyed window.
    options = app.__dict__.get('option_win')
    if options is not None:
        try:
            if options.winfo_exists():
                options.destroy()
        except (tk.TclError, RuntimeError):
            pass
        # The Analyze <Destroy> handler updates the button colour. Make the
        # reference unambiguous even when a test uses a lightweight popup.
        app.option_win = None
        set_analyze_state = getattr(type(app), '_set_analyze_button_state', None)
        if callable(set_analyze_state):
            set_analyze_state(app, False)

    history = _history_for_active_video(app)
    if not history:
        messagebox.showwarning(
            'WLS Diagnostics',
            'No WLS history for this video. Run either Hysteresis WLS method first.',
            parent=app,
        )
        return None
    frames = sorted({int(r['frame']) for r in history})
    default = int(getattr(app, 'wls_last_frame', frames[-1]) or frames[-1])
    selected = min(frames, key=lambda f: abs(f-default))

    from .analyze_modeless import capture_session, require_current_session
    source_session = capture_session(app)
    win = ctk.CTkToplevel(app)
    app._wls_diagnostic_selection = win  # keep an explicit owner reference
    win.title('WLS Full Diagnostic Panel — Selection')
    configure_child_window(win, 440, 310)
    position_child_window(win, app, 460, 340)
    win.resizable(False, False)
    branded_dialog_heading(win, 'Select WLS frame and side', size=28)
    ui_label(win, text=f'Available frames: {frames[0]}–{frames[-1]} ({len(frames)} frames)').pack(pady=3)
    frame_entry = ui_entry(win, width=200)
    frame_entry.insert(0, str(selected))
    frame_entry.pack(pady=7)
    side_choice = ctk.CTkSegmentedButton(win, values=['Left', 'Right'])
    side_choice.pack(pady=8)
    side_choice.set('Right')

    def on_destroy(event):
        if event.widget is win and app.__dict__.get('_wls_diagnostic_selection') is win:
            app._wls_diagnostic_selection = None

    win.bind('<Destroy>', on_destroy, add='+')

    def close_selection():
        try:
            if win.winfo_exists():
                win.destroy()
        except tk.TclError:
            pass
        if app.__dict__.get('_wls_diagnostic_selection') is win:
            app._wls_diagnostic_selection = None

    def show_panel():
        if not require_current_session(app, source_session, win):
            return
        from dropen3.ui.plot_lifecycle import PlotSession
        with PlotSession(plt, messagebox, title="WLS Diagnostics") as plot_session:
            try:
                requested = int(frame_entry.get().strip())
                side = 'esq' if side_choice.get() == 'Left' else 'dir'
                record = _choose_record(history, requested, side)
                fig = make_wls_figure(record)
            except (ValueError, TypeError, np.linalg.LinAlgError, cv2.error) as exc:
                messagebox.showerror('WLS Diagnostics', str(exc), parent=win)
                return
            try:
                brand_plot_windows(plt, owner=app)
            except Exception:
                LOG.debug('Could not set diagnostic window icon', exc_info=True)
            if plot_session.show():
                close_selection()

    buttons = ctk.CTkFrame(win, fg_color='transparent')
    buttons.pack(pady=(15, 7))
    ui_button(buttons, text='Plot Diagnostic', command=show_panel).pack(side='left', padx=6)
    ui_button(buttons, text='Cancel', command=close_selection).pack(side='left', padx=6)
    frame_entry.bind('<Return>', lambda _event: show_panel())
    win.bind('<Escape>', lambda _event: close_selection())
    win.protocol('WM_DELETE_WINDOW', close_selection)

    def present_selection():
        """Bring forward after CTk finishes creating its native window."""
        try:
            if win.winfo_exists():
                win.deiconify()
                win.lift()
                frame_entry.focus_set()
                # Analyze modeless windows v1: no input grab.
        except tk.TclError:
            LOG.debug('WLS selector closed before initial display', exc_info=True)

    win.after(50, present_selection)
    return win
