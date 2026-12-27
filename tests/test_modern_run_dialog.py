# -*- coding: UTF-8 -*-
import os
import sys
import unittest
from types import SimpleNamespace

tests_dir = os.path.dirname(__file__)
addon_dir = os.path.join(tests_dir, "..", "addon")
sys.path.insert(0, addon_dir)
sys.path.insert(0, tests_dir)

import nvda_mocks
nvda_mocks.install_mocks()

from appModules import shellexperiencehost
from appModules import shellhost


class TestModernRunDialog(unittest.TestCase):
    def setUp(self):
        nvda_mocks.ui.messages.clear()
        nvda_mocks.api._foreground = None
        nvda_mocks.api._focus = None
        nvda_mocks.winUser._window_texts.clear()
        nvda_mocks.winUser._key_states.clear()
        nvda_mocks.keyboardHandler.lastPassThroughKeyDown = None
        nvda_mocks.inputCore.decide_executeGesture.callbacks.clear()
        shellexperiencehost._lastListNavTime = 0.0
        shellexperiencehost._gestureHookRefCount = 0
        shellexperiencehost._clearRunDialogCache()

    def _make_run_dialog_tree(self, item_name="notepad, C:\\Program Files\\WindowsApps\\Notepad.exe"):
        app_mod = SimpleNamespace(appName="shellhost")
        fg = SimpleNamespace(
            appModule=app_mod,
            name="Run Dialog",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=9001,
            parent=None,
            children=[],
        )
        nvda_mocks.winUser._window_texts[9001] = "Run Dialog"
        combo = SimpleNamespace(
            appModule=app_mod,
            name="RunDialog",
            role=nvda_mocks.controlTypes.Role.COMBOBOX,
            UIAAutomationId="RunDialog",
            windowHandle=9001,
            parent=fg,
            children=[],
        )
        list_container = SimpleNamespace(
            appModule=app_mod,
            name="",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="SuggestionsList",
            windowHandle=9001,
            parent=fg,
            children=[],
        )
        list_item = SimpleNamespace(
            appModule=app_mod,
            name=item_name,
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=9001,
            parent=list_container,
            children=[],
        )
        list_container.children = [list_item]
        fg.children = [combo, list_container]
        return app_mod, fg, combo, list_container, list_item

    def test_shellhost_module_aliases_shellexperiencehost(self):
        self.assertIs(shellhost.AppModule, shellexperiencehost.AppModule)

    def test_isShellHostApp(self):
        self.assertTrue(shellexperiencehost.isShellHostApp(SimpleNamespace(appModule=SimpleNamespace(appName="shellhost"))))
        self.assertTrue(shellexperiencehost.isShellHostApp(SimpleNamespace(appModule=SimpleNamespace(appName="ShellHost"))))
        self.assertTrue(shellexperiencehost.isShellHostApp(SimpleNamespace(appModule=SimpleNamespace(appName="shellexperiencehost"))))
        self.assertFalse(shellexperiencehost.isShellHostApp(SimpleNamespace(appModule=SimpleNamespace(appName="explorer"))))
        self.assertFalse(shellexperiencehost.isShellHostApp(SimpleNamespace(appModule=None)))

    def test_isModernRunDialog_and_suggestion_item(self):
        _, fg, _, _, list_item = self._make_run_dialog_tree()
        nvda_mocks.api._foreground = fg

        self.assertTrue(shellexperiencehost.isModernRunDialog(list_item))
        self.assertTrue(shellexperiencehost.isRunDialogSuggestionItem(list_item))

        # Quick Settings list item in shellhost must NOT be detected as Run dialog
        qs_app = SimpleNamespace(appName="shellhost")
        qs_fg = SimpleNamespace(
            appModule=qs_app,
            name="Quick settings",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="ControlCenterWindow",
            windowHandle=9002,
            parent=None,
            children=[],
        )
        nvda_mocks.winUser._window_texts[9002] = "Quick settings"
        qs_list = SimpleNamespace(
            appModule=qs_app,
            name="Wi-Fi networks",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="WifiList",
            windowHandle=9002,
            parent=qs_fg,
            children=[],
        )
        qs_item = SimpleNamespace(
            appModule=qs_app,
            name="HomeWiFi, Connected, Secured",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=9002,
            parent=qs_list,
            children=[],
        )
        qs_list.children = [qs_item]
        qs_fg.children = [qs_list]
        nvda_mocks.api._foreground = qs_fg

        self.assertFalse(shellexperiencehost.isModernRunDialog(qs_item))
        self.assertFalse(shellexperiencehost.isRunDialogSuggestionItem(qs_item))

        # Classic Run dialog in explorer.exe must NOT match
        classic_item = SimpleNamespace(
            appModule=SimpleNamespace(appName="explorer"),
            name="notepad",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            parent=SimpleNamespace(name="Run", role=nvda_mocks.controlTypes.Role.LIST),
            windowHandle=9003,
        )
        nvda_mocks.winUser._window_texts[9003] = "Run"
        self.assertFalse(shellexperiencehost.isModernRunDialog(classic_item))
        self.assertFalse(shellexperiencehost.isRunDialogSuggestionItem(classic_item))

    def test_isModernRunDialog_localized_window_with_RunDialog_sibling(self):
        # Even if foreground title is localized, shallow sibling RunDialog ComboBox identifies it
        app_mod = SimpleNamespace(appName="shellhost")
        fg = SimpleNamespace(
            appModule=app_mod,
            name="Ejecutar",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=9010,
            parent=None,
            children=[],
        )
        nvda_mocks.winUser._window_texts[9010] = "Ejecutar"
        combo = SimpleNamespace(
            appModule=app_mod,
            name="RunDialog",
            role=nvda_mocks.controlTypes.Role.COMBOBOX,
            UIAAutomationId="",
            windowHandle=9010,
            parent=fg,
            children=[],
        )
        list_container = SimpleNamespace(
            appModule=app_mod,
            name="",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="",
            windowHandle=9010,
            parent=fg,
            children=[],
        )
        list_item = SimpleNamespace(
            appModule=app_mod,
            name="winver, C:\\WINDOWS\\system32\\winver.exe",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=9010,
            parent=list_container,
            children=[],
        )
        list_container.children = [list_item]
        fg.children = [combo, list_container]
        nvda_mocks.api._foreground = fg

        self.assertTrue(shellexperiencehost.isRunDialogSuggestionItem(list_item))

    def test_isRedundantSuggestionAnnouncement(self):
        samples = [
            ("winver", "winver, C:\\WINDOWS\\system32\\winver.exe"),
            ("%localappdata%", "%localappdata%, C:\\Users\\Bibek\\AppData\\Local"),
            ("notepad", "notepad, C:\\Program Files\\WindowsApps\\Microsoft.WindowsNotepad_11.2609.11.0_x64__8wekyb3d8bbwe\\Notepad\\Notepad.exe"),
            ("temp", "temp, C:\\WINDOWS\\temp"),
            ("cleanmgr", "cleanmgr, C:\\WINDOWS\\system32\\cleanmgr.exe"),
            ("winword", "winword, C:\\Program Files\\Microsoft Office\\Root\\Office16\\WINWORD.EXE"),
            ("cmd", "cmd"),
        ]
        for announcement, item_name in samples:
            focus_obj = SimpleNamespace(name=item_name)
            self.assertTrue(
                shellexperiencehost.isRedundantSuggestionAnnouncement(announcement, focus_obj),
                f"Expected redundant match for {announcement!r} vs {item_name!r}",
            )

        focus_obj = SimpleNamespace(name="notepad, C:\\Program Files\\WindowsApps\\Notepad.exe")
        self.assertFalse(shellexperiencehost.isRedundantSuggestionAnnouncement("Suggestions", focus_obj))
        self.assertFalse(shellexperiencehost.isRedundantSuggestionAnnouncement("winver", focus_obj))
        self.assertFalse(shellexperiencehost.isRedundantSuggestionAnnouncement("", focus_obj))

    def test_AppModule_suppresses_UIA_notification_on_suggestion_list_item(self):
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        _, fg, combo, _, list_item = self._make_run_dialog_tree(
            "notepad, C:\\Program Files\\WindowsApps\\Microsoft.WindowsNotepad_11.2609.11.0_x64__8wekyb3d8bbwe\\Notepad\\Notepad.exe"
        )
        nvda_mocks.api._foreground = fg
        nvda_mocks.api._focus = list_item

        called = []
        def nextHandler():
            called.append(True)

        # Redundant UIA notification "notepad" while focused on suggestion item -> SUPPRESSED
        app_mod_obj.event_UIA_notification(
            combo,
            nextHandler,
            notificationKind=0,
            notificationProcessing=1,
            displayString="notepad",
            activityId="",
        )
        self.assertEqual(len(called), 0)

        # Non-redundant UIA notification (e.g. "Suggestions") -> NOT suppressed
        app_mod_obj.event_UIA_notification(
            combo,
            nextHandler,
            notificationKind=0,
            notificationProcessing=1,
            displayString="Suggestions",
            activityId="",
        )
        self.assertEqual(len(called), 1)
        app_mod_obj.terminate()

    def test_AppModule_does_not_suppress_when_focus_is_in_edit_box(self):
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        app_mod, fg, combo, _, _ = self._make_run_dialog_tree()
        edit_box = SimpleNamespace(
            appModule=app_mod,
            name="Type the name of a command to run",
            role=nvda_mocks.controlTypes.Role.EDITABLETEXT,
            UIAAutomationId="",
            windowHandle=9001,
            parent=combo,
            children=[],
        )
        nvda_mocks.api._foreground = fg
        nvda_mocks.api._focus = edit_box

        called = []
        def nextHandler():
            called.append(True)

        # While typing in edit box, "Suggestions" notification must NOT be suppressed
        app_mod_obj.event_UIA_notification(
            combo,
            nextHandler,
            displayString="Suggestions",
        )
        self.assertEqual(len(called), 1)
        app_mod_obj.terminate()

    def test_AppModule_suppresses_liveRegionChange_on_suggestion_list_item(self):
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        app_mod, fg, _, _, list_item = self._make_run_dialog_tree(
            "%temp%, C:\\Users\\Bibek\\AppData\\Local\\Temp"
        )
        nvda_mocks.api._foreground = fg
        nvda_mocks.api._focus = list_item

        live_region = SimpleNamespace(
            appModule=app_mod,
            name="%temp%",
            role=nvda_mocks.controlTypes.Role.STATICTEXT,
            parent=fg,
        )

        called = []
        def nextHandler():
            called.append(True)

        app_mod_obj.event_liveRegionChange(live_region, nextHandler)
        self.assertEqual(len(called), 0)

        # Different text in live region is allowed through
        live_region.name = "Suggestions"
        app_mod_obj.event_liveRegionChange(live_region, nextHandler)
        self.assertEqual(len(called), 1)
        app_mod_obj.terminate()

    def test_AppModule_does_not_suppress_in_quick_settings(self):
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        qs_app = SimpleNamespace(appName="shellhost")
        qs_fg = SimpleNamespace(
            appModule=qs_app,
            name="Quick settings",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="ControlCenterWindow",
            windowHandle=9002,
            parent=None,
            children=[],
        )
        nvda_mocks.winUser._window_texts[9002] = "Quick settings"
        qs_list = SimpleNamespace(
            appModule=qs_app,
            name="Wi-Fi",
            role=nvda_mocks.controlTypes.Role.LIST,
            parent=qs_fg,
            children=[],
        )
        qs_item = SimpleNamespace(
            appModule=qs_app,
            name="HomeWiFi, Connected",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            parent=qs_list,
            windowHandle=9002,
            children=[],
        )
        qs_list.children = [qs_item]
        qs_fg.children = [qs_list]
        nvda_mocks.api._foreground = qs_fg
        nvda_mocks.api._focus = qs_item

        called = []
        def nextHandler():
            called.append(True)

        app_mod_obj.event_UIA_notification(qs_fg, nextHandler, displayString="HomeWiFi")
        self.assertEqual(len(called), 1)
        app_mod_obj.terminate()

    def test_isListNavigationKey_supports_arrows_page_and_home_end(self):
        for vk in (
            nvda_mocks.winUser.VK_UP,
            nvda_mocks.winUser.VK_DOWN,
            nvda_mocks.winUser.VK_PRIOR,
            nvda_mocks.winUser.VK_NEXT,
            nvda_mocks.winUser.VK_HOME,
            nvda_mocks.winUser.VK_END,
        ):
            nvda_mocks.keyboardHandler.lastPassThroughKeyDown = (vk, False)
            self.assertTrue(shellexperiencehost.isListNavigationKey(), f"Expected True for vk={vk}")

        nvda_mocks.keyboardHandler.lastPassThroughKeyDown = (9, False)  # VK_TAB
        self.assertFalse(shellexperiencehost.isListNavigationKey())

        # Gesture hook detects key names and clears on non-nav gestures
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        for key_name in ("upArrow", "downArrow", "pageUp", "pageDown", "home", "end"):
            nvda_mocks.inputCore.decide_executeGesture.decide(
                SimpleNamespace(vkCode=None, mainKeyName=key_name, modifierNames=())
            )
            self.assertTrue(shellexperiencehost.isListNavigationKey(), f"Expected True for {key_name}")

        nvda_mocks.inputCore.decide_executeGesture.decide(
            SimpleNamespace(vkCode=9, mainKeyName="tab", modifierNames=("shift",))
        )
        self.assertFalse(shellexperiencehost.isListNavigationKey())
        app_mod_obj.terminate()

    def test_AppModule_suppresses_list_focusEntered_only_during_list_navigation(self):
        app_mod_obj = shellexperiencehost.AppModule(4732, "shellhost")
        app_mod, fg, combo, list_container, list_item = self._make_run_dialog_tree()
        edit_box = SimpleNamespace(
            appModule=app_mod,
            name="Type the name of a command to run",
            role=nvda_mocks.controlTypes.Role.EDITABLETEXT,
            windowHandle=9001,
            parent=combo,
            children=[],
        )
        nvda_mocks.api._foreground = fg

        called = []
        def nextHandler():
            called.append(True)

        # Case 1: Entering list from edit box via Shift+Tab -> "list" MUST be announced
        app_mod_obj.event_gainFocus(edit_box, lambda: None)
        nvda_mocks.inputCore.decide_executeGesture.decide(
            SimpleNamespace(vkCode=9, mainKeyName="tab", modifierNames=("shift",))
        )
        app_mod_obj.event_focusEntered(list_container, nextHandler)
        self.assertEqual(len(called), 1)

        # Case 2: Entering list from edit box even with downArrow -> "list" MUST still be announced on first entry
        called.clear()
        app_mod_obj.event_gainFocus(edit_box, lambda: None)
        nvda_mocks.inputCore.decide_executeGesture.decide(
            SimpleNamespace(vkCode=nvda_mocks.winUser.VK_DOWN, mainKeyName="downArrow", modifierNames=())
        )
        app_mod_obj.event_focusEntered(list_container, nextHandler)
        self.assertEqual(len(called), 1)

        # Case 3: Navigating inside the suggestions list with Up/Down, PageUp/PageDown, Home/End -> SUPPRESSED
        app_mod_obj.event_gainFocus(list_item, lambda: None)
        for vk, name in (
            (nvda_mocks.winUser.VK_DOWN, "downArrow"),
            (nvda_mocks.winUser.VK_UP, "upArrow"),
            (nvda_mocks.winUser.VK_NEXT, "pageDown"),
            (nvda_mocks.winUser.VK_PRIOR, "pageUp"),
            (nvda_mocks.winUser.VK_END, "end"),
            (nvda_mocks.winUser.VK_HOME, "home"),
        ):
            called.clear()
            nvda_mocks.inputCore.decide_executeGesture.decide(
                SimpleNamespace(vkCode=vk, mainKeyName=name, modifierNames=())
            )
            app_mod_obj.event_focusEntered(list_container, nextHandler)
            self.assertEqual(len(called), 0, f"Expected 'list' focusEntered suppressed on {name}")

        # Case 4: Quick Settings list in shellhost must NEVER have 'list' suppressed
        qs_app = SimpleNamespace(appName="shellhost")
        qs_fg = SimpleNamespace(
            appModule=qs_app,
            name="Quick settings",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="ControlCenterWindow",
            windowHandle=9002,
            parent=None,
            children=[],
        )
        nvda_mocks.winUser._window_texts[9002] = "Quick settings"
        qs_list = SimpleNamespace(
            appModule=qs_app,
            name="Wi-Fi",
            role=nvda_mocks.controlTypes.Role.LIST,
            parent=qs_fg,
            windowHandle=9002,
            children=[],
        )
        qs_fg.children = [qs_list]
        nvda_mocks.api._foreground = qs_fg
        called.clear()
        nvda_mocks.inputCore.decide_executeGesture.decide(
            SimpleNamespace(vkCode=nvda_mocks.winUser.VK_DOWN, mainKeyName="downArrow", modifierNames=())
        )
        app_mod_obj.event_focusEntered(qs_list, nextHandler)
        self.assertEqual(len(called), 1)
        app_mod_obj.terminate()

    def test_isModernRunDialog_does_not_climb_to_desktop_or_other_app(self):
        # Share dialog inside shellexperiencehost whose parent is the Desktop (explorer.exe).
        # An unrelated window on the Desktop with "Run Dialog" in its title must NOT cause a false positive.
        desktop_app = SimpleNamespace(appName="explorer")
        unrelated_win = SimpleNamespace(
            appModule=desktop_app,
            name="test_modern_run_dialog.py - Visual Studio Code",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=9999,
            parent=None,
            children=[],
        )
        desktop = SimpleNamespace(
            appModule=desktop_app,
            name="Desktop",
            role=nvda_mocks.controlTypes.Role.PANE,
            UIAAutomationId="",
            windowHandle=65552,
            parent=None,
            children=[unrelated_win],
        )
        nvda_mocks.winUser._window_texts[65552] = "Program Manager"
        nvda_mocks.winUser._window_texts[9999] = "test_modern_run_dialog.py - Visual Studio Code"

        share_app = SimpleNamespace(appName="shellexperiencehost")
        share_fg = SimpleNamespace(
            appModule=share_app,
            name="Share",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=1705532,
            parent=desktop,
            children=[],
        )
        nvda_mocks.winUser._window_texts[1705532] = "Share"
        share_grid = SimpleNamespace(
            appModule=share_app,
            name="",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="",
            windowHandle=1705532,
            parent=share_fg,
            children=[],
        )
        share_item = SimpleNamespace(
            appModule=share_app,
            name="Nearby Sharing",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=1705532,
            parent=share_grid,
            children=[],
        )
        share_grid.children = [share_item]
        share_fg.children = [share_grid]
        desktop.children.append(share_fg)
        nvda_mocks.api._foreground = share_fg

        self.assertFalse(shellexperiencehost.isModernRunDialog(share_item))
        self.assertFalse(shellexperiencehost.isRunDialogSuggestionItem(share_item))

    def test_isModernRunDialog_caches_and_skips_list_children(self):
        access_log = {"children_calls": 0, "first_child_calls": 0, "list_descend": 0}

        class TrackingObj:
            def __init__(self, name, role, hwnd, app_mod, parent=None, first_child=None, next_obj=None):
                self.name = name
                self.role = role
                self.windowHandle = hwnd
                self.appModule = app_mod
                self.UIAAutomationId = ""
                self.parent = parent
                self._first_child = first_child
                self.next = next_obj

            @property
            def firstChild(self):
                access_log["first_child_calls"] += 1
                if self.role == nvda_mocks.controlTypes.Role.LIST:
                    access_log["list_descend"] += 1
                return self._first_child

            @property
            def children(self):
                access_log["children_calls"] += 1
                raise AssertionError(".children should not be materialized when firstChild exists")

        share_app = SimpleNamespace(appName="shellexperiencehost")
        nvda_mocks.winUser._window_texts[1705533] = "Share"
        share_fg = TrackingObj("Share", nvda_mocks.controlTypes.Role.WINDOW, 1705533, share_app)
        share_grid = TrackingObj("", nvda_mocks.controlTypes.Role.LIST, 1705533, share_app, parent=share_fg)
        item2 = TrackingObj("Mail", nvda_mocks.controlTypes.Role.LISTITEM, 1705533, share_app, parent=share_grid)
        item1 = TrackingObj("Nearby Sharing", nvda_mocks.controlTypes.Role.LISTITEM, 1705533, share_app, parent=share_grid, next_obj=item2)
        share_grid._first_child = item1
        share_fg._first_child = share_grid
        nvda_mocks.api._foreground = share_fg

        # First call inspects shallow tree once, never calls .children, never descends into LIST
        self.assertFalse(shellexperiencehost.isModernRunDialog(item1))
        self.assertEqual(access_log["children_calls"], 0)
        self.assertEqual(access_log["list_descend"], 0)
        calls_after_first = access_log["first_child_calls"]
        self.assertGreater(calls_after_first, 0)

        # Second call on another item in the same Share window hits cache (0 extra tree calls)
        self.assertFalse(shellexperiencehost.isModernRunDialog(item2))
        self.assertEqual(access_log["first_child_calls"], calls_after_first)

        # event_foreground invalidates cache
        app_mod_obj = shellexperiencehost.AppModule(14228, "shellexperiencehost")
        app_mod_obj.event_foreground(share_fg, lambda: None)
        self.assertFalse(shellexperiencehost.isModernRunDialog(item2))
        self.assertGreater(access_log["first_child_calls"], calls_after_first)
        app_mod_obj.terminate()

    def test_event_gainFocus_calls_nextHandler_before_detection(self):
        order = []
        app_mod_obj = shellexperiencehost.AppModule(14228, "shellexperiencehost")
        share_app = SimpleNamespace(appName="shellexperiencehost")
        nvda_mocks.winUser._window_texts[1705534] = "Share"
        share_fg = SimpleNamespace(
            appModule=share_app,
            name="Share",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=1705534,
            parent=None,
            children=[],
        )
        share_grid = SimpleNamespace(
            appModule=share_app,
            name="",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="",
            windowHandle=1705534,
            parent=share_fg,
            children=[],
        )
        share_item = SimpleNamespace(
            appModule=share_app,
            name="Nearby Sharing",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=1705534,
            parent=share_grid,
            children=[],
        )
        share_grid.children = [share_item]
        share_fg.children = [share_grid]
        nvda_mocks.api._foreground = share_fg

        orig_check = shellexperiencehost.isRunDialogSuggestionItem
        def tracked_check(obj):
            order.append("check")
            return orig_check(obj)

        shellexperiencehost.isRunDialogSuggestionItem = tracked_check
        try:
            app_mod_obj.event_gainFocus(share_item, lambda: order.append("nextHandler"))
        finally:
            shellexperiencehost.isRunDialogSuggestionItem = orig_check
            app_mod_obj.terminate()

        self.assertEqual(order, ["nextHandler", "check"])

    def test_event_focusEntered_skips_detection_when_not_list_nav(self):
        app_mod_obj = shellexperiencehost.AppModule(14228, "shellexperiencehost")
        calls = []
        orig_check = shellexperiencehost.isRunDialogSuggestionsList
        shellexperiencehost.isRunDialogSuggestionsList = lambda obj: calls.append(obj) or False

        called_next = []
        list_obj = SimpleNamespace(
            appModule=SimpleNamespace(appName="shellexperiencehost"),
            role=nvda_mocks.controlTypes.Role.LIST,
            windowHandle=1705535,
        )
        try:
            # Left/Right or Tab is not a list navigation key -> no detection call
            nvda_mocks.inputCore.decide_executeGesture.decide(
                SimpleNamespace(vkCode=39, mainKeyName="rightArrow", modifierNames=())
            )
            app_mod_obj.event_focusEntered(list_obj, lambda: called_next.append(True))
        finally:
            shellexperiencehost.isRunDialogSuggestionsList = orig_check
            app_mod_obj.terminate()

        self.assertEqual(len(calls), 0)
        self.assertEqual(len(called_next), 1)

    def test_shouldSuppress_skips_tree_check_for_unrelated_notification_and_cached_non_suggestion(self):
        calls = []
        orig_check = shellexperiencehost.isModernRunDialog
        shellexperiencehost.isModernRunDialog = lambda obj: calls.append(obj) or False

        class WeakRefableObj:
            def __init__(self):
                self.appModule = SimpleNamespace(appName="shellexperiencehost")
                self.name = "Nearby Sharing"
                self.role = nvda_mocks.controlTypes.Role.LISTITEM
                self.UIAAutomationId = ""
                self.windowHandle = 1705536
                self.parent = SimpleNamespace(
                    appModule=self.appModule,
                    role=nvda_mocks.controlTypes.Role.LIST,
                    windowHandle=1705536,
                    parent=None,
                    children=[],
                )
                self.children = []

        item = WeakRefableObj()
        nvda_mocks.api._focus = item
        app_mod_obj = shellexperiencehost.AppModule(14228, "shellexperiencehost")
        try:
            # Unrelated notification text must NOT call isModernRunDialog
            self.assertFalse(shellexperiencehost.shouldSuppressSuggestionAnnouncement(item, "Loading apps"))
            self.assertEqual(len(calls), 0)

            # After gainFocus marks item as non-suggestion, even matching text skips tree check
            app_mod_obj.event_gainFocus(item, lambda: None)
            self.assertEqual(len(calls), 1)

            next_calls = []
            app_mod_obj.event_UIA_notification(item, lambda: next_calls.append(True), displayString="Nearby Sharing")
            app_mod_obj.event_liveRegionChange(item, lambda: next_calls.append(True))
            self.assertEqual(len(calls), 1)
            self.assertEqual(len(next_calls), 2)
        finally:
            shellexperiencehost.isModernRunDialog = orig_check
            app_mod_obj.terminate()


if __name__ == "__main__":
    unittest.main()
