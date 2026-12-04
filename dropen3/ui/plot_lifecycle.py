"""Transaction-like ownership of Matplotlib windows for one UI plot request.

No global pyplot monkeypatching. Numerical routines remain in their callers.
"""
from __future__ import annotations

import logging

import numpy as np
from matplotlib._pylab_helpers import Gcf
from matplotlib.backend_bases import NonGuiException
from matplotlib.collections import PathCollection
from matplotlib.patches import Rectangle

LOG = logging.getLogger(__name__)


def _finite_pairs(values):
    points = np.ma.asarray(values, dtype=float).filled(np.nan)
    return points.ndim == 2 and points.shape[1] == 2 and bool(np.isfinite(points).all(axis=1).any())


def figure_has_measurements(figure):
    """Recognize data-bearing artists used by Dropen3, not titles/grid/guide lines."""
    for axis in figure.axes:
        if getattr(axis, '_colorbar', None) is not None:
            continue
        for line in axis.lines:
            # axvline/axhline use a blended axes/data transform: not measurements.
            if line.get_visible() and line.get_transform().contains_branch(axis.transData) and _finite_pairs(line.get_xydata()):
                return True
        for collection in axis.collections:
            if isinstance(collection, PathCollection) and collection.get_visible() and _finite_pairs(collection.get_offsets()):
                return True
        for patch in axis.patches:
            # Current histogram modes use rectangles; empty histograms have zero counts.
            if isinstance(patch, Rectangle) and patch.get_visible():
                values = [patch.get_x(), patch.get_y(), patch.get_width(), patch.get_height()]
                if np.isfinite(values).all() and patch.get_width() != 0 and patch.get_height() != 0:
                    return True
        for image in axis.images:
            if image.get_visible() and np.ma.masked_invalid(np.ma.asarray(image.get_array(), dtype=float)).count():
                return True
    return False


class PlotSession:
    """A synchronous UI request owns only managers created after entry.

    Uncommitted figures are closed on every exit (return or exception). The
    interactive state is restored. Prior windows are neither closed nor shown.
    """
    def __init__(self, pyplot, messages=None, *, title='Plot'):
        self.pyplot = pyplot
        self.messages = messages
        self.title = title
        self._kept = None

    def __enter__(self):
        self._previous = set(Gcf.get_all_fig_managers())
        self.previous_figures = {manager.num for manager in self._previous}
        self._active = Gcf.get_active()
        self._interactive = self.pyplot.ioff()
        self._interactive.__enter__()
        return self

    def _new(self):
        return [manager for manager in Gcf.get_all_fig_managers() if manager not in self._previous]

    def _discard(self, except_manager=None):
        for manager in self._new():
            if manager is not except_manager:
                self.pyplot.close(manager.canvas.figure)

    def ready(self):
        """Drop empty provisional windows; require exactly one valid result."""
        valid = []
        for manager in self._new():
            if figure_has_measurements(manager.canvas.figure):
                valid.append(manager)
            else:
                self.pyplot.close(manager.canvas.figure)
        if not valid:
            if self.messages is None:
                raise ValueError('No valid measurement data is available for this plot.')
            self.messages.showwarning(self.title, 'No valid measurement data is available for this plot.')
            return False
        if len(valid) != 1:
            raise RuntimeError('The plot produced more than one populated figure.')
        Gcf.set_active(valid[0])
        return True

    def keep(self, figure=None):
        """Commit a constructed figure to a caller, without displaying it."""
        if not self.ready():
            return False
        manager, = self._new()
        if figure is not None and manager.canvas.figure is not figure:
            raise RuntimeError('The returned figure does not belong to this plot request.')
        self._kept = manager
        return True

    def show(self):
        """Render and display just this request's figure, never global pyplot.show."""
        if not self.ready():
            return False
        manager, = self._new()
        manager.canvas.draw()
        try:
            manager.show()
        except NonGuiException:
            # Agg and other non-GUI renderers can still export the figure.
            if manager.canvas.required_interactive_framework is not None:
                raise
        self._kept = manager
        return True

    def __exit__(self, exc_type, exc, tb):
        try:
            self._discard(self._kept if exc_type is None else None)
            if (exc_type is not None or self._kept is None) and self._active in Gcf.get_all_fig_managers():
                Gcf.set_active(self._active)
        finally:
            self._interactive.__exit__(exc_type, exc, tb)
        if exc_type is not None and isinstance(exc, Exception) and self.messages is not None:
            LOG.error('Plot request failed', exc_info=(exc_type, exc, tb))
            self.messages.showerror(self.title, f'Unable to generate this plot: {exc}')
            return True
        return False
