"""Manual/offscreen smoke: xvfb-run -a python tests/smoke_new_toolbar_gui.py"""
import tkinter as tk
import cv2
import numpy as np
from dropen3.ui.frame_picker import FramePicker
from dropen3.ui.guidance import BASE_CONFIRM
from dropen3.ui.binary_viewer import show_binary_preview

root=tk.Tk();root.geometry('900x700+50+50');root.update()
frame=np.zeros((320,480,3),np.uint8);frame[140:210,190:280]=(80,190,230)
p=FramePicker(root,'Selector Smoke',BASE_CONFIRM,stage_index=1,stage_count=3)
p.set_frame_position(12,300);p.show(frame);cv2.waitKey(20)
assert cv2.getWindowProperty('Selector Smoke',cv2.WND_PROP_VISIBLE)>=1
assert p.header>p.guidance_height and p.toolbar_height>0
p.close()
mask=np.zeros((200,300),np.uint8);mask[50:90,140:175]=255
show_binary_preview(root,'Binary Smoke',mask)
assert cv2.getWindowProperty('Binary Smoke',cv2.WND_PROP_VISIBLE)>=1
assert root._binary_viewers['Binary Smoke'].picker.toolbar_height>0
cv2.destroyAllWindows();root.destroy()
print('Graphical smoke passed')
