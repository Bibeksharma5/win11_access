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

from appModules import systemsettings


class TestSystemSettingsFocusAndClipboard(unittest.TestCase):
    def setUp(self):
        nvda_mocks.ui.messages.clear()
        self.appMod = systemsettings.AppModule(101, "systemsettings")

    def test_isFocusSessionStartButton(self):
        Role = nvda_mocks.controlTypes.Role

        btn = SimpleNamespace(role=Role.BUTTON, name="Start focus session", UIAAutomationId="")
        self.assertTrue(systemsettings.isFocusSessionStartButton(btn))

        btn_alt = SimpleNamespace(role=Role.BUTTON, name="Start a focus session", UIAAutomationId="")
        self.assertTrue(systemsettings.isFocusSessionStartButton(btn_alt))

        btn_auto = SimpleNamespace(
            role=Role.BUTTON,
            name="Iniciar sesión de concentración",
            UIAAutomationId="SystemSettings_Focus_StartSession_Button",
        )
        self.assertTrue(systemsettings.isFocusSessionStartButton(btn_auto))

        other_btn = SimpleNamespace(role=Role.BUTTON, name="Clear clipboard data", UIAAutomationId="")
        self.assertFalse(systemsettings.isFocusSessionStartButton(other_btn))

        static_txt = SimpleNamespace(role=Role.STATICTEXT, name="Start focus session", UIAAutomationId="")
        self.assertFalse(systemsettings.isFocusSessionStartButton(static_txt))

    def test_isClipboardHistoryToggle(self):
        Role = nvda_mocks.controlTypes.Role

        for role in (Role.TOGGLEBUTTON, Role.SWITCH, Role.CHECKBOX):
            toggle = SimpleNamespace(role=role, name="Clipboard history", UIAAutomationId="")
            self.assertTrue(systemsettings.isClipboardHistoryToggle(toggle))

        toggle_auto = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Historial del Portapapeles",
            UIAAutomationId="SystemSettings_Clipboard_History_ToggleSwitch",
        )
        self.assertTrue(systemsettings.isClipboardHistoryToggle(toggle_auto))

        sync_toggle = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Clipboard history across your devices",
            UIAAutomationId="SystemSettings_Clipboard_SyncAcrossDevices_ToggleSwitch",
        )
        self.assertFalse(systemsettings.isClipboardHistoryToggle(sync_toggle))

        plain_btn = SimpleNamespace(role=Role.BUTTON, name="Clipboard history", UIAAutomationId="")
        self.assertFalse(systemsettings.isClipboardHistoryToggle(plain_btn))

    def test_focus_session_announces_text_above_button_via_previous(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Focus sessions help you get your work done by reducing distractions."
        prev = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        btn = SimpleNamespace(
            role=Role.BUTTON,
            name="Start focus session",
            description="",
            previous=prev,
            parent=None,
        )

        called = []
        self.appMod.event_gainFocus(btn, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

    def test_focus_session_skips_duration_and_picks_description_in_container(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Focus sessions help you get more done by minimizing distractions."
        t_desc = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        t_label = SimpleNamespace(role=Role.STATICTEXT, name="Session duration", children=[])
        b_minus = SimpleNamespace(role=Role.BUTTON, name="Decrease", children=[])
        t_mins = SimpleNamespace(role=Role.STATICTEXT, name="30 mins", children=[])
        b_plus = SimpleNamespace(role=Role.BUTTON, name="Increase", children=[])
        btn = SimpleNamespace(
            role=Role.BUTTON,
            name="Start focus session",
            description="",
            previous=None,
        )
        card = SimpleNamespace(
            role=Role.GROUPING,
            children=[t_desc, t_label, b_minus, t_mins, b_plus, btn],
            parent=None,
        )
        btn.parent = card

        called = []
        self.appMod.event_gainFocus(btn, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

    def test_focus_session_nested_action_panel_and_text_panel(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Focus sessions help you get more done by reducing distractions."
        t_heading = SimpleNamespace(role=Role.STATICTEXT, name="Focus", children=[])
        t_desc = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        text_panel = SimpleNamespace(role=Role.PANE, children=[t_heading, t_desc])

        btn = SimpleNamespace(role=Role.BUTTON, name="Start focus session", description="", previous=None)
        action_panel = SimpleNamespace(role=Role.PANE, children=[btn], previous=text_panel)
        btn.parent = action_panel

        card = SimpleNamespace(role=Role.LISTITEM, children=[text_panel, action_panel], parent=None)
        text_panel.parent = card
        action_panel.parent = card

        self.appMod.event_gainFocus(btn, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

    def test_clipboard_history_skips_title_and_announces_description(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Save multiple items to your clipboard to use later. Press the Windows logo key + V to view your clipboard history and paste from it."
        t_title = SimpleNamespace(role=Role.STATICTEXT, name="Clipboard history", children=[])
        t_desc = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        toggle = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Clipboard history",
            description="",
            previous=None,
        )
        card = SimpleNamespace(
            role=Role.LISTITEM,
            children=[t_title, t_desc, toggle],
            parent=None,
        )
        toggle.parent = card

        called = []
        self.appMod.event_gainFocus(toggle, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

    def test_clipboard_history_does_not_leak_from_previous_listitem_card(self):
        Role = nvda_mocks.controlTypes.Role
        prev_card_text = SimpleNamespace(
            role=Role.STATICTEXT,
            name="Unrelated previous setting card description text.",
            children=[],
        )
        prev_card = SimpleNamespace(role=Role.LISTITEM, children=[prev_card_text])
        toggle = SimpleNamespace(
            role=Role.SWITCH,
            name="Clipboard history",
            description="",
            previous=None,
        )
        curr_card = SimpleNamespace(role=Role.LISTITEM, children=[toggle], previous=prev_card)
        toggle.parent = curr_card
        page = SimpleNamespace(role=Role.LIST, children=[prev_card, curr_card], parent=None)
        prev_card.parent = page
        curr_card.parent = page

        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [])

    def test_duplicate_focus_suppressed_and_reannounced_after_moving_away(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Save multiple items to your clipboard to use later."
        t_desc = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        toggle = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Clipboard history",
            description="",
            previous=t_desc,
            parent=None,
        )
        other_btn = SimpleNamespace(role=Role.BUTTON, name="Clear", description="", parent=None)

        # First focus announces
        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

        # Immediate duplicate gainFocus on same control is suppressed
        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [desc])

        # Move focus to another control, then back -> announces again
        self.appMod.event_gainFocus(other_btn, lambda: None)
        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [desc, desc])

    def test_does_not_duplicate_if_already_in_object_description(self):
        Role = nvda_mocks.controlTypes.Role
        desc = "Save multiple items to your clipboard to use later."
        t_desc = SimpleNamespace(role=Role.STATICTEXT, name=desc, children=[])
        toggle = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Clipboard history",
            description=desc,
            previous=t_desc,
            parent=None,
        )

        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [])

    def test_isBluetoothToggle(self):
        Role = nvda_mocks.controlTypes.Role

        for role in (Role.TOGGLEBUTTON, Role.SWITCH, Role.CHECKBOX):
            toggle = SimpleNamespace(role=role, name="Bluetooth", UIAAutomationId="")
            self.assertTrue(systemsettings.isBluetoothToggle(toggle))

        toggle_auto = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Bluetooth (localized)",
            UIAAutomationId="SystemSettings_Connections_Bluetooth_ToggleSwitch",
        )
        self.assertTrue(systemsettings.isBluetoothToggle(toggle_auto))

        swift_pair = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Show notifications to connect using Swift Pair",
            UIAAutomationId="SystemSettings_Bluetooth_SwiftPair_ToggleSwitch",
        )
        self.assertFalse(systemsettings.isBluetoothToggle(swift_pair))

        plain_btn = SimpleNamespace(role=Role.BUTTON, name="Bluetooth", UIAAutomationId="")
        self.assertFalse(systemsettings.isBluetoothToggle(plain_btn))

    def test_bluetooth_toggle_announces_status_text_above(self):
        Role = nvda_mocks.controlTypes.Role
        status_text = "Bluetooth is turned off"
        t_title = SimpleNamespace(role=Role.STATICTEXT, name="Bluetooth", children=[])
        t_status = SimpleNamespace(role=Role.STATICTEXT, name=status_text, children=[])
        toggle = SimpleNamespace(
            role=Role.TOGGLEBUTTON,
            name="Bluetooth",
            description="",
            previous=None,
        )
        card = SimpleNamespace(role=Role.LISTITEM, children=[t_title, t_status, toggle], parent=None)
        toggle.parent = card

        called = []
        self.appMod.event_gainFocus(toggle, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertEqual(nvda_mocks.ui.messages, [status_text])

    def test_bluetooth_short_status_does_not_climb_to_outer_banner(self):
        Role = nvda_mocks.controlTypes.Role
        short_status = "Bluetooth is off"
        outer_banner = SimpleNamespace(
            role=Role.STATICTEXT,
            name="Manage Bluetooth devices and connections from this page.",
            children=[],
        )
        t_title = SimpleNamespace(role=Role.STATICTEXT, name="Bluetooth", children=[])
        t_status = SimpleNamespace(role=Role.STATICTEXT, name=short_status, children=[])
        toggle = SimpleNamespace(
            role=Role.SWITCH,
            name="Bluetooth",
            description="",
            previous=None,
        )
        card = SimpleNamespace(role=Role.GROUPING, children=[t_title, t_status, toggle])
        toggle.parent = card
        page = SimpleNamespace(role=Role.PANE, children=[outer_banner, card], parent=None)
        card.parent = page

        self.appMod.event_gainFocus(toggle, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [short_status])


if __name__ == "__main__":
    unittest.main()
