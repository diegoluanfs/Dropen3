"""Keep Hysteresis WLS frame callbacks from surviving a restart.

The original Home video controller and scientific estimators remain untouched.
Only the two WLS Hysteresis loops use this scheduler.
"""
from __future__ import annotations

import tkinter as tk


def cancel_wls_scheduled_frame(app):
    """Invalidate any pending WLS loop tick before seeking/restarting a video."""
    app._wls_scheduled_token = None
    event = getattr(app, '_wls_after_id', None)
    app._wls_after_id = None
    if event is not None:
        try:
            app.after_cancel(event)
        except (tk.TclError, RuntimeError, ValueError):
            # A Tk event may already have fired or the window may have closed.
            pass


def schedule_wls_frame(app, milliseconds, callback):
    """Schedule precisely one WLS tick; obsolete callbacks are harmless."""
    cancel_wls_scheduled_frame(app)
    token = object()
    app._wls_scheduled_token = token

    def invoke_if_current():
        if getattr(app, '_wls_scheduled_token', None) is not token:
            return
        app._wls_scheduled_token = None
        app._wls_after_id = None
        callback()

    app._wls_after_id = app.after(milliseconds, invoke_if_current)
    return app._wls_after_id
