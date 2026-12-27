# -*- coding: UTF-8 -*-
import os
import sys
import unittest
from types import ModuleType, SimpleNamespace

tests_dir = os.path.dirname(__file__)
addon_dir = os.path.join(tests_dir, "..", "addon")
sys.path.insert(0, addon_dir)
sys.path.insert(0, tests_dir)

import nvda_mocks
nvda_mocks.install_mocks()

from globalPlugins.win11_access import winui_search
from appModules import shellexperiencehost


class Dynamic_FindXamlEditableTextEditableTextWithAutoSelectDetectionUIA:
    """Mimics NVDA's real dynamic class for the WinUI 3 Search edit box."""
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


class _DummyState:
    SELECTED = 1 << 1


class TestWinUISearch(unittest.TestCase):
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
        winui_search.resetState()
        self._orig_callLater = nvda_mocks.core.callLater
        self._orig_state = getattr(nvda_mocks.controlTypes, "State", None)
        nvda_mocks.controlTypes.State = _DummyState
        self._spoken = []
        self._speech_mod = ModuleType("speech")
        self._speech_mod.speak = lambda seq: self._spoken.append(list(seq))
        sys.modules["speech"] = self._speech_mod

    def tearDown(self):
        nvda_mocks.core.callLater = self._orig_callLater
        if self._orig_state is None:
            if hasattr(nvda_mocks.controlTypes, "State"):
                delattr(nvda_mocks.controlTypes, "State")
        else:
            nvda_mocks.controlTypes.State = self._orig_state
        sys.modules.pop("speech", None)
        winui_search.resetState()

    def _make_winui_search_tree(
        self,
        item_name="dk_Numerical.docx, \u200eNov\u200e \u200e2 \u2022 Word",
        hwnd=394518,
        position_info=None,
    ):
        app_mod = SimpleNamespace(appName="shellhost")
        nvda_mocks.winUser._window_texts[hwnd] = ""
        root = SimpleNamespace(
            appModule=app_mod,
            name="",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=hwnd,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName=""),
            parent=None,
            children=[],
        )
        edit_box = Dynamic_FindXamlEditableTextEditableTextWithAutoSelectDetectionUIA(
            appModule=app_mod,
            name="Search",
            role=nvda_mocks.controlTypes.Role.EDITABLETEXT,
            UIAAutomationId="",
            windowHandle=hwnd,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName="Search"),
            parent=root,
            children=[],
        )
        list_container = SimpleNamespace(
            appModule=app_mod,
            name="",
            role=nvda_mocks.controlTypes.Role.LIST,
            UIAAutomationId="",
            windowHandle=hwnd,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName=""),
            parent=root,
            children=[],
        )
        item = SimpleNamespace(
            appModule=app_mod,
            name=item_name,
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=hwnd,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName=item_name),
            positionInfo=position_info or {"indexInGroup": 1, "similarItemsInGroup": 9},
            states={_DummyState.SELECTED},
            parent=list_container,
            children=[],
        )
        list_container.children = [item]
        edit_box.controllerFor = [list_container]
        root.children = [edit_box, list_container]
        return app_mod, root, edit_box, list_container, item

    def _make_run_dialog_tree(self):
        app_mod = SimpleNamespace(appName="shellhost")
        nvda_mocks.winUser._window_texts[9001] = "Run Dialog"
        fg = SimpleNamespace(
            appModule=app_mod,
            name="Run Dialog",
            role=nvda_mocks.controlTypes.Role.WINDOW,
            UIAAutomationId="",
            windowHandle=9001,
            parent=None,
            children=[],
        )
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
        item = SimpleNamespace(
            appModule=app_mod,
            name="notepad, C:\\Windows\\notepad.exe",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=9001,
            parent=list_container,
            children=[],
        )
        list_container.children = [item]
        fg.children = [combo, list_container]
        return app_mod, fg, combo, list_container, item

    def test_isPlaceholderItemName(self):
        self.assertTrue(winui_search.isPlaceholderItemName("RunUX.Palettes.ViewModels.PaletteItemViewModel"))
        self.assertTrue(winui_search.isPlaceholderItemName("  runux.palettes.viewmodels.paletteitemviewmodel  "))
        self.assertTrue(winui_search.isPlaceholderItemName("RunUX.Palettes.ViewModels.OtherViewModel"))
        self.assertFalse(winui_search.isPlaceholderItemName("JAWS 2027, App"))
        self.assertFalse(winui_search.isPlaceholderItemName("dk_Numerical.docx, \u200eNov\u200e \u200e2 \u2022 Word"))
        self.assertFalse(winui_search.isPlaceholderItemName("Expanded"))
        self.assertFalse(winui_search.isPlaceholderItemName(""))

    def test_edit_box_and_result_item_detection(self):
        _, root, edit_box, _, item = self._make_winui_search_tree()
        nvda_mocks.api._focus = edit_box

        self.assertTrue(winui_search.isWinUISearchEditBox(edit_box))
        self.assertTrue(winui_search.isWinUISearchWindow(root))
        self.assertTrue(winui_search.isWinUISearchResultItem(item))

        # Old Windows Search must NEVER match
        for old_app in ("searchhost", "searchui", "startmenuexperiencehost"):
            old_edit = SimpleNamespace(
                appModule=SimpleNamespace(appName=old_app),
                name="Search",
                role=nvda_mocks.controlTypes.Role.EDITABLETEXT,
                windowHandle=5001,
            )
            old_item = SimpleNamespace(
                appModule=SimpleNamespace(appName=old_app),
                name="dk_Numerical.docx, \u200eNov\u200e \u200e2 \u2022 Word",
                role=nvda_mocks.controlTypes.Role.LISTITEM,
                windowHandle=5001,
            )
            self.assertFalse(winui_search.isWinUISearchEditBox(old_edit))
            self.assertFalse(winui_search.isWinUISearchResultItem(old_item))
            self.assertFalse(winui_search.shouldSuppressNotification(old_item, "Expanded"))

        # Modern Run Dialog must NEVER match
        _, run_fg, run_combo, _, run_item = self._make_run_dialog_tree()
        self.assertFalse(winui_search.isWinUISearchEditBox(run_combo, isRunDialogFn=shellexperiencehost.isModernRunDialog))
        self.assertFalse(winui_search.isWinUISearchWindow(run_fg, isRunDialogFn=shellexperiencehost.isModernRunDialog))
        self.assertFalse(winui_search.isWinUISearchResultItem(run_item, isRunDialogFn=shellexperiencehost.isModernRunDialog))

    def test_suppresses_expanded_notification_and_live_region_in_winui_search(self):
        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        app_mod, root, edit_box, _, doc_item = self._make_winui_search_tree()
        nvda_mocks.api._focus = edit_box

        called = []
        # 1. Focus on Search edit box (real log scenario where hasFocus=False on doc item)
        app_mod_obj.event_UIA_notification(root, lambda: called.append(True), displayString="Expanded")
        self.assertEqual(len(called), 0)

        app_mod_obj.event_liveRegionChange(
            SimpleNamespace(appModule=app_mod, name="Expanded", windowHandle=394518),
            lambda: called.append(True),
        )
        self.assertEqual(len(called), 0)

        # Case-insensitive & trimmed
        app_mod_obj.event_UIA_notification(root, lambda: called.append(True), displayString="  expanded  ")
        self.assertEqual(len(called), 0)

        # 2. Focus moved to the document result item via Tab
        nvda_mocks.api._focus = doc_item
        app_mod_obj.event_UIA_notification(doc_item, lambda: called.append(True), displayString="Expanded")
        self.assertEqual(len(called), 0)

        # 3. Other notifications are NOT suppressed
        app_mod_obj.event_UIA_notification(root, lambda: called.append(True), displayString="No results found")
        self.assertEqual(len(called), 1)

        # 4. Focus on a button/expander inside WinUI Search -> NOT suppressed
        expander_btn = SimpleNamespace(
            appModule=app_mod,
            name="More options",
            role=nvda_mocks.controlTypes.Role.BUTTON,
            windowHandle=394518,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName="More options"),
            parent=root,
        )
        nvda_mocks.api._focus = expander_btn
        app_mod_obj.event_UIA_notification(expander_btn, lambda: called.append(True), displayString="Expanded")
        self.assertEqual(len(called), 2)

        # 5. Notification from another ShellHost window (different hwnd) -> NOT suppressed
        nvda_mocks.api._focus = edit_box
        other_obj = SimpleNamespace(
            appModule=SimpleNamespace(appName="shellhost"),
            name="Expanded",
            windowHandle=999999,
        )
        app_mod_obj.event_UIA_notification(other_obj, lambda: called.append(True), displayString="Expanded")
        self.assertEqual(len(called), 3)

        # 6. Modern Run dialog -> NOT suppressed
        _, run_fg, run_combo, _, run_item = self._make_run_dialog_tree()
        nvda_mocks.api._foreground = run_fg
        nvda_mocks.api._focus = run_item
        app_mod_obj.event_UIA_notification(run_fg, lambda: called.append(True), displayString="Expanded")
        self.assertEqual(len(called), 4)

        app_mod_obj.terminate()

    def test_placeholder_resolved_immediately_from_fresh_uia_name(self):
        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
            position_info={"indexInGroup": 1, "similarItemsInGroup": 7},
        )
        # Cached obj.name is stale placeholder, while uncached CurrentName already has the real name!
        item.UIAElement.CurrentName = "JAWS 2027, App"
        nvda_mocks.api._focus = edit_box

        called = []
        app_mod_obj.event_UIA_elementSelected(item, lambda: called.append(True))
        self.assertEqual(len(called), 0)
        self.assertEqual(self._spoken, [["JAWS 2027, App", "1 of 7"]])
        app_mod_obj.terminate()

    def test_placeholder_resolved_immediately_from_child_text_elements(self):
        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        app_mod, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
            position_info={"indexInGroup": 1, "similarItemsInGroup": 10},
        )
        child1 = SimpleNamespace(
            appModule=app_mod,
            name="Unigram",
            role=nvda_mocks.controlTypes.Role.STATICTEXT,
            children=[],
        )
        child_dup = SimpleNamespace(
            appModule=app_mod,
            name="Unigram",
            role=nvda_mocks.controlTypes.Role.STATICTEXT,
            children=[],
        )
        child_exp = SimpleNamespace(
            appModule=app_mod,
            name="Expanded",
            role=nvda_mocks.controlTypes.Role.STATICTEXT,
            children=[],
        )
        child2 = SimpleNamespace(
            appModule=app_mod,
            name="App",
            role=nvda_mocks.controlTypes.Role.STATICTEXT,
            children=[],
        )
        item.children = [child1, child_dup, child_exp, child2]
        nvda_mocks.api._focus = edit_box

        called = []
        app_mod_obj.event_UIA_elementSelected(item, lambda: called.append(True))
        self.assertEqual(len(called), 0)
        self.assertEqual(self._spoken, [["Unigram, App", "1 of 10"]])
        app_mod_obj.terminate()

    def test_placeholder_deferred_retry_resolves_after_async_binding(self):
        pending = []
        nvda_mocks.core.callLater = lambda delay, fn, *args, **kwargs: pending.append((delay, fn, args, kwargs))

        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
            position_info={"indexInGroup": 1, "similarItemsInGroup": 10},
        )
        nvda_mocks.api._focus = edit_box

        called = []
        app_mod_obj.event_UIA_elementSelected(item, lambda: called.append(True))
        self.assertEqual(len(called), 0)
        self.assertEqual(self._spoken, [])
        self.assertEqual(len(pending), 1)
        self.assertTrue(winui_search.hasPendingPlaceholder())

        # Simulate XAML finishing data binding before the retry fires
        item.name = "NVDA, App"
        item.UIAElement.CurrentName = "NVDA, App"
        _, fn, args, kwargs = pending.pop(0)
        fn(*args, **kwargs)

        self.assertEqual(self._spoken, [["NVDA, App", "1 of 10"]])
        self.assertFalse(winui_search.hasPendingPlaceholder())
        app_mod_obj.terminate()

    def test_placeholder_deferred_retry_cancelled_by_new_gesture(self):
        pending = []
        nvda_mocks.core.callLater = lambda delay, fn, *args, **kwargs: pending.append((delay, fn, args, kwargs))

        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
        )
        nvda_mocks.api._focus = edit_box

        app_mod_obj.event_UIA_elementSelected(item, lambda: None)
        self.assertEqual(len(pending), 1)

        # User types another letter before retry fires -> cancels stale pending result
        nvda_mocks.inputCore.decide_executeGesture.decide(
            SimpleNamespace(vkCode=65, mainKeyName="a", modifierNames=())
        )
        self.assertFalse(winui_search.hasPendingPlaceholder())

        item.name = "Stale Result, App"
        item.UIAElement.CurrentName = "Stale Result, App"
        _, fn, args, kwargs = pending.pop(0)
        fn(*args, **kwargs)

        self.assertEqual(self._spoken, [])
        app_mod_obj.terminate()

    def test_placeholder_resolved_immediately_by_nameChange(self):
        pending = []
        nvda_mocks.core.callLater = lambda delay, fn, *args, **kwargs: pending.append((delay, fn, args, kwargs))

        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
            position_info={"indexInGroup": 1, "similarItemsInGroup": 7},
        )
        nvda_mocks.api._focus = edit_box

        app_mod_obj.event_UIA_elementSelected(item, lambda: None)
        self.assertTrue(winui_search.hasPendingPlaceholder())

        # XAML fires nameChange with real name before the retry timer runs
        item.name = "JAWS 2027, App"
        item.UIAElement.CurrentName = "JAWS 2027, App"
        app_mod_obj.event_nameChange(item, lambda: None)

        self.assertEqual(self._spoken, [["JAWS 2027, App", "1 of 7"]])
        self.assertFalse(winui_search.hasPendingPlaceholder())

        # Later timer tick is now a no-op (no duplicate speech!)
        _, fn, args, kwargs = pending.pop(0)
        fn(*args, **kwargs)
        self.assertEqual(len(self._spoken), 1)
        app_mod_obj.terminate()

    def test_placeholder_retry_falls_back_to_replaced_selected_sibling(self):
        pending = []
        nvda_mocks.core.callLater = lambda delay, fn, *args, **kwargs: pending.append((delay, fn, args, kwargs))

        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        app_mod, _, edit_box, list_container, old_item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
        )
        nvda_mocks.api._focus = edit_box

        app_mod_obj.event_UIA_elementSelected(old_item, lambda: None)

        # Simulate XAML replacing old_item with a fresh bound item in list_container
        new_item = SimpleNamespace(
            appModule=app_mod,
            name="NVDA, App",
            role=nvda_mocks.controlTypes.Role.LISTITEM,
            UIAAutomationId="",
            windowHandle=394518,
            windowClassName="InputSiteWindowClass",
            UIAElement=SimpleNamespace(CurrentFrameworkId="XAML", CurrentName="NVDA, App"),
            positionInfo={"indexInGroup": 1, "similarItemsInGroup": 5},
            states={_DummyState.SELECTED},
            parent=list_container,
            children=[],
        )
        list_container.children = [new_item]

        _, fn, args, kwargs = pending.pop(0)
        fn(*args, **kwargs)

        self.assertEqual(self._spoken, [["NVDA, App", "1 of 5"]])
        app_mod_obj.terminate()

    def test_real_item_selection_passes_through_and_cancels_pending_retry(self):
        pending = []
        nvda_mocks.core.callLater = lambda delay, fn, *args, **kwargs: pending.append((delay, fn, args, kwargs))

        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, placeholder_item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
        )
        _, _, _, _, real_item = self._make_winui_search_tree(
            item_name="dk_Numericals.docx, \u200eNov\u200e \u200e4 \u2022 Word",
            position_info={"indexInGroup": 2, "similarItemsInGroup": 9},
        )
        nvda_mocks.api._focus = edit_box

        app_mod_obj.event_UIA_elementSelected(placeholder_item, lambda: None)
        self.assertTrue(winui_search.hasPendingPlaceholder())

        called = []
        app_mod_obj.event_UIA_elementSelected(real_item, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertFalse(winui_search.hasPendingPlaceholder())
        self.assertEqual(self._spoken, [])
        app_mod_obj.terminate()

    def test_placeholder_exhausted_retries_stays_silent(self):
        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        _, _, edit_box, _, item = self._make_winui_search_tree(
            item_name="RunUX.Palettes.ViewModels.PaletteItemViewModel",
        )
        nvda_mocks.api._focus = edit_box

        called = []
        app_mod_obj.event_UIA_elementSelected(item, lambda: called.append(True))
        self.assertEqual(len(called), 0)
        self.assertEqual(self._spoken, [])
        self.assertFalse(winui_search.hasPendingPlaceholder())
        app_mod_obj.terminate()

    def test_placeholder_notification_and_live_region_suppressed(self):
        app_mod_obj = shellexperiencehost.AppModule(3448, "shellhost")
        app_mod, root, edit_box, _, _ = self._make_winui_search_tree()
        nvda_mocks.api._focus = edit_box

        called = []
        app_mod_obj.event_UIA_notification(
            root,
            lambda: called.append(True),
            displayString="RunUX.Palettes.ViewModels.PaletteItemViewModel",
        )
        app_mod_obj.event_liveRegionChange(
            SimpleNamespace(
                appModule=app_mod,
                name="RunUX.Palettes.ViewModels.PaletteItemViewModel 1 of 9",
                windowHandle=394518,
            ),
            lambda: called.append(True),
        )
        self.assertEqual(len(called), 0)
        app_mod_obj.terminate()

    def test_resolveRealItemName_uses_bounded_firstChild_traversal(self):
        class CountingChild:
            def __init__(self, name, role, next_obj=None, first_child=None):
                self.name = name
                self.role = role
                self.next = next_obj
                self._first_child = first_child

            @property
            def firstChild(self):
                return self._first_child

            @property
            def children(self):
                raise AssertionError(".children should not be materialized when firstChild exists")

        class TrackingItem:
            role = nvda_mocks.controlTypes.Role.LISTITEM
            name = "RunUX.Palettes.ViewModels.PaletteItemViewModel"
            UIAElement = None

            @property
            def firstChild(self):
                return c1

            @property
            def children(self):
                raise AssertionError(".children should not be materialized when firstChild exists")

        c2 = CountingChild("App", nvda_mocks.controlTypes.Role.STATICTEXT)
        c1 = CountingChild("NVDA", nvda_mocks.controlTypes.Role.STATICTEXT, next_obj=c2)
        self.assertEqual(winui_search.resolveRealItemName(TrackingItem()), "NVDA, App")


if __name__ == "__main__":
    unittest.main()
