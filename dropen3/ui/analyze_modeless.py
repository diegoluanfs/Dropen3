"""Session safety for modeless Analyze parameter windows."""
from tkinter import messagebox


def capture_session(app):
    """Home navigation is deliberately not part of the analysis session key."""
    return (getattr(app, 'video_path', None),
            getattr(app, 'ultimo_metodo_selecionado', None),
            getattr(app, '_analyze_session_epoch', 0))


def require_current_session(app, session, parent):
    """Reject stale parameters after a reset/import/new method launch."""
    if capture_session(app) == session:
        return True
    messagebox.showwarning('Analysis session changed',
                           'The analysis session has changed. Close this window and reopen the tool from Analyze.',
                           parent=parent)
    return False
