"""Presentation-only commands for the main Dropen3 workspace."""


def confirm_workspace_reset(owner, dialogs):
    """Guard the destructive toolbar command; internal resets remain unchanged."""
    if getattr(owner, '_workspace_reset_prompt_open', False):
        return False
    owner._workspace_reset_prompt_open = True
    try:
        confirmed = dialogs.askyesno(
            'Reset Workspace',
            'Reset the current workspace?\n\n'
            'Loaded media, unsaved measurements and analysis progress will be cleared. '
            'Files already saved to disk will not be deleted.\n\n'
            'This action cannot be undone.',
            parent=owner, default='no', icon='warning',
        )
        if confirmed is not True:
            return False
        owner.reset_analysis()
        return True
    finally:
        owner._workspace_reset_prompt_open = False
