"""Optional Xvfb/Tk smoke: use native Tk widgets for window mapping checks.

Run in a graphical environment: python tests/smoke_wls_selector_tk.py
"""
import sys
import tkinter as tk
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dropen3.ui import wls_diagnostics as diag
from dropen3.ui import branding

class Segmented(tk.Frame):
    def __init__(self, parent, values=(), **kw):
        super().__init__(parent)
        self.var = tk.StringVar(value=values[0])
        for val in values:
            tk.Radiobutton(self, text=val, value=val, variable=self.var).pack(side='left')
    def get(self):
        return self.var.get()
    def set(self, value):
        self.var.set(value)

class CTkFrame(tk.Frame):
    def __init__(self, parent, fg_color=None, **kw):
        super().__init__(parent, **kw)

ctk = types.ModuleType('customtkinter')
ctk.CTkToplevel = tk.Toplevel
ctk.CTkSegmentedButton = Segmented
ctk.CTkFrame = CTkFrame
sys.modules['customtkinter'] = ctk

diag.ui_label = lambda parent, **kw: tk.Label(parent, **kw)
diag.ui_entry = lambda parent, **kw: tk.Entry(parent, **kw)
diag.ui_button = lambda parent, **kw: tk.Button(parent, **kw)
branding.branded_dialog_heading = lambda parent, title, size=26: tk.Label(parent, text=title).pack()

app = tk.Tk()
app.title('Original Dropen3')
app.geometry('700x500')
app.video_path='active.avi'
app.wls_historico=[{'video_path':'active.avi','frame':5,'lado':'dir'}, {'video_path':'active.avi','frame':5,'lado':'esq'}]
app.wls_last_frame=5
app.option_win = tk.Toplevel(app)
app.option_win.title('Analyze Options (topmost)')
app.option_win.attributes('-topmost', True)
app.update()
win = diag.open_wls_diagnostic(app)
assert win is not None
assert not app.option_win
app.update()
app.after(120, app.quit)
app.mainloop()
assert win.winfo_exists() == 1
assert win.winfo_viewable() == 1, 'Selector was not visible on native Tk'
assert app._wls_diagnostic_selection is win
print('PASS native-Tk selector visibly mapped and alive after topmost Analyze menu closed')
win.destroy()
app.destroy()
