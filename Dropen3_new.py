"""Compatibility launcher for the modular Dropen3 application.

The original unchanged reference is retained at legacy/Dropen3_new.py.
"""

from dropen3.application import Dropen3App, main
from dropen3.science.legacy_methods import *
from dropen3.ui.tooltip import Tooltip

if __name__ == "__main__":
    main()
