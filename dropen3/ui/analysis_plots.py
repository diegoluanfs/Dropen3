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
    return True


def style_analysis_plots(pyplot, plot_type, previous_figures=()):
    """Standardize chart typography; never touch observations, fits or scales."""
    family = value("charts", "family")
    chart = {
        name: int(value("charts", name))
        for name in ("title", "axis_label", "tick_label", "legend", "annotation")
    }
    for number in set(pyplot.get_fignums()) - set(previous_figures):
        fig = pyplot.figure(number)
        # Twin axes share one visual panel; count rows, not Axes objects.
        panel_rows = [
            axis.get_subplotspec().get_gridspec().nrows
            for axis in fig.axes if hasattr(axis, "get_subplotspec")
            and axis.get_subplotspec() is not None
        ]
        fig.set_size_inches(*figure_size(max(panel_rows, default=1)))
        for axis in fig.axes:
            axis.title.set_fontsize(chart["title"])
            axis.title.set_fontweight('semibold')
            axis.title.set_fontfamily(family)
            axis.xaxis.label.set_fontsize(chart["axis_label"])
            axis.xaxis.label.set_fontfamily(family)
            axis.yaxis.label.set_fontsize(chart["axis_label"])
            axis.yaxis.label.set_fontfamily(family)
            axis.tick_params(axis='both', which='major', labelsize=chart["tick_label"])
            axis.tick_params(axis='both', which='minor', labelsize=chart["tick_label"])
            for tick in (*axis.get_xticklabels(), *axis.get_yticklabels()):
                tick.set_fontfamily(family)
            legend = axis.get_legend()
            if legend is not None:
                for label in legend.get_texts():
                    label.set_fontsize(chart["legend"])
                    label.set_fontfamily(family)
                if legend.get_title():
                    legend.get_title().set_fontsize(chart["legend"])
                    legend.get_title().set_fontfamily(family)
            for annotation in axis.texts:
                annotation.set_fontsize(chart["annotation"])
                annotation.set_fontfamily(family)
        try:
            fig.tight_layout()
        except ValueError:
            pass
