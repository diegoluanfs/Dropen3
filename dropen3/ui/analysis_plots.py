"""Presentation helpers; never alter captured measurements or scientific calculations."""
from .appearance import figure_size, value
from collections import defaultdict
import math


def secondary_tracks(rows):
    """Return chronological (time, diameter_mm) tracks grouped by stable drop ID.

    The secondary table layout is [frame, time, id, diameter_px, diameter_mm, x, y].
    Invalid values are ignored, with zero/negative diameters excluded.
    """
    tracks = defaultdict(list)
    for row in rows:
        if len(row) < 5:
            continue
        try:
            time_s, ident, diameter = float(row[1]), int(float(row[2])), float(row[4])
        except (ValueError, TypeError):
            continue
        if all(map(math.isfinite, (time_s, diameter))) and diameter > 0:
            tracks[ident].append((time_s, diameter))
    return {ident: sorted(points) for ident, points in sorted(tracks.items())}


def max_diameter_per_droplet(rows):
    """One maximum recorded diameter (mm) per tracked droplet ID."""
    return {ident: max(diameter for _, diameter in points)
            for ident, points in secondary_tracks(rows).items()}


def plot_secondary_droplets(pyplot, kind, rows):
    """Add the collaborator's views without reinterpreting the older plots."""
    from dropen3.ui.plot_lifecycle import PlotSession
    with PlotSession(pyplot) as plot_session:
        tracks = secondary_tracks(rows)
        if not tracks:
            return False
        pyplot.figure(figsize=figure_size())
        if kind == 'SECONDARY_TRACKS':
            for ident, points in tracks.items():
                pyplot.plot([point[0] for point in points],
                            [point[1] for point in points],
                            marker='o', markersize=3, linewidth=1, label=f'Droplet {ident}')
            pyplot.xlabel('Time (s)')
            pyplot.ylabel('Secondary Droplet Diameter (mm)')
            pyplot.title('Individual Secondary Droplet Evolution')
            # Avoid an unreadable legend on videos containing hundreds of droplets.
            if len(tracks) <= 20:
                pyplot.legend()
        elif kind == 'SECONDARY_MAX_DIAMETER':
            pyplot.hist(list(max_diameter_per_droplet(rows).values()), bins=20,
                        edgecolor='black', alpha=0.75, color='teal')
            pyplot.xlabel('Maximum Secondary Droplet Diameter (mm)')
            pyplot.ylabel('Number of Droplets')
            pyplot.title('Maximum Recorded Diameter per Secondary Droplet')
        else:
            raise ValueError(f'Unsupported secondary plot: {kind}')
        pyplot.grid(True, linestyle='--', alpha=0.4)
        plot_session.keep()
        return True


def style_analysis_plots(pyplot, plot_type, previous_figures=()):
    """Apply consistent chart typography/layout without altering plotted measurements.

    Titles, axes, legends and annotations use the same appearance tokens for
    Static, Hysteresis, Impact and Spray. Multi-plot charts align their boxes;
    their scientific scales and data objects are not modified.
    """
    family = value("charts", "family")
    charts = {name: value("charts", name) for name in
              ("title", "axis_label", "tick_label", "legend", "annotation")}
    for number in set(pyplot.get_fignums()) - set(previous_figures):
        fig = pyplot.figure(number)
        panel_rows = [
            axis.get_subplotspec().get_gridspec().nrows
            for axis in fig.axes if hasattr(axis, "get_subplotspec")
            and axis.get_subplotspec() is not None
        ]
        fig.set_size_inches(*figure_size(max(panel_rows, default=1)))
        fig.patch.set_facecolor(value("charts", "figure_background"))
        for axis in fig.axes:
            axis.title.set_fontsize(int(charts["title"]))
            axis.title.set_fontweight('bold')
            axis.title.set_fontfamily(family)
            if axis.get_title():
                axis.set_title(axis.get_title(), pad=float(value("charts", "panel_title_padding")),
                               fontsize=int(charts["title"]), fontweight="bold",
                               fontfamily=family)
            axis.set_facecolor(value("charts", "panel_background"))
            for label in (axis.xaxis.label, axis.yaxis.label):
                label.set_fontsize(int(charts["axis_label"]))
                label.set_fontweight(value("charts", "axis_label_weight"))
                label.set_fontfamily(family)
            axis.xaxis.labelpad = float(value("charts", "axis_label_padding"))
            axis.yaxis.labelpad = float(value("charts", "axis_label_padding"))
            axis.tick_params(axis='both', which='major', labelsize=charts["tick_label"],
                             colors='#334155')
            axis.tick_params(axis='both', which='minor', labelsize=charts["tick_label"])
            for tick in (*axis.get_xticklabels(), *axis.get_yticklabels()):
                tick.set_fontfamily(family)
            for spine in axis.spines.values():
                spine.set_color(value("charts", "panel_spine_color"))
            legend = axis.get_legend()
            if legend is not None:
                for label in legend.get_texts():
                    label.set_fontsize(int(charts["legend"]))
                    label.set_fontfamily(family)
                if legend.get_title():
                    legend.get_title().set_fontsize(int(charts["legend"]))
                    legend.get_title().set_fontfamily(family)
                legend.get_frame().set_alpha(0.92)
                legend.get_frame().set_edgecolor('#cbd5e1')
            for annotation in axis.texts:
                annotation.set_fontsize(int(charts["annotation"]))
                annotation.set_fontfamily(family)
        # Do not use a box-aspect here: existing scientific coordinate ratios,
        # including image plots, must be kept exactly as originally authored.
        try:
            fig.align_labels()
            fig.tight_layout(pad=2.1, w_pad=2.3, h_pad=2.0)
        except (ValueError, RuntimeError):
            pass
