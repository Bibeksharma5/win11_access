# Accessibility Enhancement for Windows 11 (win11_access)

* **Author:** Bibek Sharma Dhakal
* **Version:** 1.3
* **NVDA Compatibility:** 2026.1 to 2026.3
* **Target OS:** Windows 11
* **Homepage:** [https://github.com/Bibeksharma5/win11_access](https://github.com/Bibeksharma5/win11_access)

This add-on provides lightweight but important accessibility enhancements for Windows 11, inspired by [Windows App Essentials](https://github.com/josephsl/wintenApps).

---

## Features

* **Windows Search (Start Menu):** Suppresses repetitive `"context menu list"` announcements when navigating search result context menu items with Up/Down arrow keys.
* **Windows 11 New WinUI 3 Search:**
  * **Search Result Announcements:** Replaces the raw ViewModel placeholder announcement (e.g. *"RunUX.Palettes.ViewModels.PaletteItemViewModel 1 of 9"*) when typing in the search box with the actual result item name and position information (e.g. *"NVDA, App 1 of 10"*).
  * **Document Results:** Suppresses the repetitive *"Expanded"* announcement that interrupts speech when navigating to document search results (such as PDF or DOCX files).
  * *Note:* These enhancements apply exclusively to the new WinUI 3-based Windows 11 Search, leaving the classic Windows Search unaffected.
* **Windows Settings:**
  * **Installed Apps:** Announces the total number of applications found when focusing the "Filter by drive" combo box, and automatically announces each application's storage size while navigating through the installed applications list.
  * **Windows Update:** Automatically speaks the name of the available cumulative or feature update when focus is on the **Download and install** link.
* **Windows Calculator:** Automatically announces the active calculation mode (e.g. Standard, Scientific, Programmer) upon opening Calculator.
* **Windows Clock:** In the **Alarms** section, automatically speaks the warning text above the **Change power settings** link (explaining that alarms only ring when the computer is awake) when the link receives focus.
* **Windows 11 Modern Run Dialog:** Reads the run command path clearly while navigating the suggestions list in the new Windows 11 modern Run dialog. This enhancement applies exclusively to the new Windows 11 Run dialog, leaving the classic Run dialog unaffected.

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
