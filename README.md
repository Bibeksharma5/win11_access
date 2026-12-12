# Accessibility Enhancement for Windows 11 (`win11_access`)

An NVDA add-on providing lightweight but important accessibility enhancements for Windows 11, inspired by [Windows App Essentials](https://github.com/josephsl/wintenApps).

---

## Add-on Information

* **Version:** 1.1
* **Author:** Bibek Sharma Dhakal
* **Homepage:** [https://github.com/Bibeksharma5/win11_access](https://github.com/Bibeksharma5/win11_access)
* **NVDA Compatibility:** 2026.1 to 2026.3
* **Target OS:** Windows 11

---

## Features

* **Windows Search (Start Menu):** Suppresses the repetitive `"context menu list"` announcement when navigating search result context menu options with the Up and Down arrow keys.
* **Windows Settings:**
  * **Installed Apps — App Count Announcement:** Automatically speaks the total number of apps found when focusing the "Filter by drive" combo box.
  * **Installed Apps — Application Size:** Speaks each application's storage size (e.g. *"Google Chrome, 350 MB"*) while navigating through the installed applications list without requiring object navigation.
  * **System > Clipboard:** Automatically speaks the descriptive text above the "Clipboard history" toggle switch when focusing it.
  * **Bluetooth & devices:** Automatically speaks the status/descriptive text above the "Bluetooth" toggle switch when focusing it.
  * **Windows Update:** Automatically speaks the available update text above the "Download and install" link when focusing it.
* **Windows Calculator:** Automatically announces the active calculation mode (e.g. Standard, Scientific, Programmer) upon opening the application.
* **Windows 11 Modern Run Dialog:** Suppresses redundant short command-name announcements and repetitive `"list"` announcements during Up/Down, PageUp/PageDown, and Home/End navigation in the suggestions list so NVDA reads the full suggestion text and command path uninterrupted, without affecting the classic Run dialog.

---

## Architecture

* **App Modules (`addon/appModules/`):**
  * **`systemsettings.py`:** Handles Windows Settings (`SystemSettings.exe`). Attaches custom overlay classes for the Installed apps list to report application storage sizes effortlessly, announces the total application count upon focusing the drive filter combo box, and speaks the descriptive/status text above "Clipboard history" (System > Clipboard), "Bluetooth" (Bluetooth & devices), and the "Download and install" link (Windows Update) when focusing those controls.
  * **`calculatorapp.py` / `calculator.py`:** Handles Windows Calculator (`CalculatorApp.exe` and `calculator.exe`). Automatically detects and announces the active calculation mode upon opening or switching to the app.
  * **`shellexperiencehost.py` / `shellhost.py`:** Handles Windows 11 Shell Host (`ShellHost.exe` / `ShellExperienceHost.exe`). Suppresses redundant short command-name announcements during suggestions list navigation in the modern WinUI Run dialog.
* **Global Plugin (`addon/globalPlugins/win11_access/`):**
  * Tracks global input gestures and intercepts search menu focus events to suppress repetitive context menu list announcements during arrow navigation in Windows Search.

---

## Installation

1. Download `win11_access.nvda-addon` from the [releases page](https://github.com/Bibeksharma5/win11_access/releases).
2. Press `Enter` on the file or install it via NVDA Menu > **Tools** > **Add-on Store**.
3. Select **Yes** to confirm installation and restart NVDA.

---

## Development & Testing

* **Run tests:**
  ```powershell
  python -m unittest discover tests
  ```
* **Build package:**
  ```powershell
  python build.py
  ```

---

## Notes

* This add-on was developed independently from scratch without utilizing or borrowing any external source code.
* This add-on has been tested with the latest Windows 11 builds.
* If you would like to see any new feature or enhancement integrated, you are welcome to report suggestions or open an issue on the [GitHub Issue Tracker](https://github.com/Bibeksharma5/win11_access/issues).
