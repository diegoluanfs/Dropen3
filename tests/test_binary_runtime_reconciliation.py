"""Binary UI and media switching must use the same current runtime contract."""

import inspect


def test_visibility_toggle_is_public_and_callable():
    from dropen3.ui import binary_viewer

    assert callable(binary_viewer.on_binary_visibility_changed)
    assert callable(binary_viewer.close_all_binary_previews)
    assert callable(binary_viewer.show_binary_preview)


def test_media_replacement_has_full_session_reset():
    from dropen3.workflows.media import MediaMixin

    assert callable(MediaMixin._reset_session_for_new_media)
    source = inspect.getsource(MediaMixin.get_or_load_media)
    assert 'self._reset_session_for_new_media()' in source


def test_reset_cancels_wls_and_workflow_callbacks():
    from dropen3.workflows.media import MediaMixin

    source = inspect.getsource(MediaMixin._reset_session_for_new_media)
    assert 'cancel_wls_scheduled_frame(self)' in source
    assert 'cancel_workflow_scheduled_frames(self)' in source
    assert 'close_all_binary_previews(self)' in source
