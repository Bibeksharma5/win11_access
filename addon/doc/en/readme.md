# Accessibility Enhancement for Windows 11 (win11_access)

* **Author:** Bibek Sharma Dhakal
* **Version:** 1.1
* **NVDA Compatibility:** 2026.1 to 2026.3
* **Target OS:** Windows 11
* **Homepage:** [https://github.com/Bibeksharma5/win11_access](https://github.com/Bibeksharma5/win11_access)

This add-on provides lightweight but important accessibility enhancements for Windows 11, inspired by [Windows App Essentials](https://github.com/josephsl/wintenApps).

---

## Features

* **Windows Search (Start Menu):** Suppresses repetitive `"context menu list"` announcements when navigating search result context menu items with Up/Down arrow keys.
* **Windows Settings:**
  * **Installed Apps:** Announces the total number of applications found when focusing the "Filter by drive" combo box, and automatically announces each application's storage size while navigating through the installed applications list.
  * **System > Clipboard:** Automatically speaks the descriptive text above the "Clipboard history" toggle switch when focusing it.
  * **Bluetooth & devices:** Automatically speaks the status/descriptive text above the "Bluetooth" toggle switch when focusing it.
  * **Windows Update:** Automatically speaks the available update text above the "Download and install" link when focusing it.
* **Windows Calculator:** Automatically announces the active calculation mode (e.g. Standard, Scientific, Programmer) upon opening Calculator.
* **Windows 11 Modern Run Dialog:** Suppresses redundant short command-name announcements and repetitive `"list"` announcements during Up/Down, PageUp/PageDown, and Home/End navigation in the suggestions list so NVDA speaks the full suggestion text and command path uninterrupted, without affecting the classic Run dialog.

---

## Architecture

* **App Modules (`addon/appModules/`):**
  * **`systemsettings.py`:** Dedicated application module for Windows Settings (`SystemSettings.exe`). Attaches custom overlay classes for the Installed apps list to report application storage sizes effortlessly, announces the total application count upon focusing the drive filter combo box, and speaks the descriptive/status text above "Clipboard history" (System > Clipboard), "Bluetooth" (Bluetooth & devices), and the "Download and install" link (Windows Update) when focusing those controls.
  * **`calculatorapp.py` / `calculator.py`:** Dedicated application module for Windows Calculator (`CalculatorApp.exe` and `calculator.exe`). Automatically detects and announces the active calculation mode upon opening or switching to the app.
  * **`shellexperiencehost.py` / `shellhost.py`:** Dedicated application module for Windows 11 Shell Host (`ShellHost.exe` / `ShellExperienceHost.exe`). Suppresses redundant short command-name announcements while navigating the modern WinUI Run dialog suggestions list.
* **Global Plugin (`addon/globalPlugins/win11_access/`):**
  * Tracks global input gestures and intercepts search menu focus events to suppress repetitive context menu list announcements during arrow navigation in Windows Search.

---

## Installation

1. Download or locate `win11_access.nvda-addon`.
2. Press `Enter` on the file or install it through NVDA Menu > **Tools** > **Add-on Store**.
3. Confirm the installation prompt and restart NVDA.

---

## Notes

* This add-on was developed independently from scratch without utilizing or borrowing any external source code.
* This add-on has been tested with the latest Windows 11 builds.
* If you would like to see any new feature or enhancement integrated, you are welcome to submit an issue or suggestion on the [GitHub Issue Tracker](https://github.com/Bibeksharma5/win11_access/issues).
