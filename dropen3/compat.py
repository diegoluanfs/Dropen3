"""Original dependency bindings and CustomTkinter appearance configuration.

Preserve import names and order used by the monolith; do not add new dependencies.
"""

import cv2
import os
import numpy as np
import tkinter as tk
import matplotlib.pyplot as plt
import scipy.optimize as spopt
import scipy.integrate as spint
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
from PIL import Image, ImageTk
import math
import pandas as pd
from scipy.signal import savgol_filter
from matplotlib import pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PIL import Image, ImageTk
import io
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")
