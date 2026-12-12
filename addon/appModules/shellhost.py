# -*- coding: UTF-8 -*-
# shellhost.py
# NVDA App Module alias for Windows 11 Shell Host (ShellHost.exe)
# Part of win11_access add-on.
# Author: Bibek Sharma Dhakal

try:
    from .shellexperiencehost import AppModule
except ImportError:
    from appModules.shellexperiencehost import AppModule
