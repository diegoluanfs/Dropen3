"""Presentation helpers; never alter captured measurements or scientific calculations."""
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
    pyplot.figure(figsize=(9, 6.5))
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
    group = 'HIS' if plot_type.startswith('HIS_') else 'DROP' if plot_type.startswith(('DROP_', 'SECONDARY_')) else 'WCA'
    for number in set(pyplot.get_fignums()) - set(previous_figures):
        fig = pyplot.figure(number)
        panels = max(1, len(fig.axes))
        if group == 'HIS':
            fig.set_size_inches(9, 6.5 if panels == 1 else 3.5 * panels)
        elif group == 'DROP':
            fig.set_size_inches(9, 6.5 if panels == 1 else 3.5 * panels)
        for axis in fig.axes:
            axis.title.set_fontsize(15 if group == 'HIS' else 16)
            axis.title.set_fontweight('semibold')
            axis.xaxis.label.set_fontsize(14)
            axis.yaxis.label.set_fontsize(14)
            axis.tick_params(axis='both', which='major', labelsize=11)
            legend = axis.get_legend()
            if legend is not None:
                for label in legend.get_texts():
                    label.set_fontsize(10)
            for annotation in axis.texts:
                if annotation.get_fontsize() < 11:
                    annotation.set_fontsize(11)
        try:
            fig.tight_layout()
        except ValueError:
            pass
