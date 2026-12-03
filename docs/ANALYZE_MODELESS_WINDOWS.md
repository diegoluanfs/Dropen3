# Analyze modeless windows

The frame-extraction, masked-frame and WLS selector windows no longer grab input from the main window. Ordinary Analyze figures use nonblocking pyplot display. The export forms are normal movable windows, not permanently topmost. Home and Analysis Home keep their existing independent navigation.

The forms capture the source session at opening and reject generation if the media/method changes or a reset/new method launch occurs. A method launch invalidates the session even if the selection is later cancelled; close and reopen an old form in that case. Native file dialogs and warnings remain modal. The extraction/rendering computation itself is still synchronous and may be slow; this patch does not change scientific calculations or move Tk operations onto worker threads.

Apply from checkout root. Run `python apply_patch.py --check` before applying, then run the new test and the full suite. On a desktop, verify that Home can be clicked with each form open, that the frame timeline works and that the fields retain their values. Verify the WLS selector and Matplotlib figures too.
