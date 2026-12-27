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

from appModules import time as clock_module


class TestWindowsClock(unittest.TestCase):
    def setUp(self):
        nvda_mocks.ui.messages.clear()
        self.appMod = clock_module.AppModule(202, "time")

    def test_isChangePowerSettingsLink(self):
        Role = nvda_mocks.controlTypes.Role

        link = SimpleNamespace(role=Role.LINK, name="Change power settings", UIAAutomationId="")
        self.assertTrue(clock_module.isChangePowerSettingsLink(link))

        btn = SimpleNamespace(role=Role.BUTTON, name="  change power settings  ", UIAAutomationId="")
        self.assertTrue(clock_module.isChangePowerSettingsLink(btn))

        localized = SimpleNamespace(
            role=Role.LINK,
            name="Cambiar configuración de energía",
            UIAAutomationId="PowerSettingsLink",
        )
        self.assertTrue(clock_module.isChangePowerSettingsLink(localized))

        other_link = SimpleNamespace(role=Role.LINK, name="Learn more", UIAAutomationId="")
        self.assertFalse(clock_module.isChangePowerSettingsLink(other_link))

        static_txt = SimpleNamespace(role=Role.STATICTEXT, name="Change power settings", UIAAutomationId="")
        self.assertFalse(clock_module.isChangePowerSettingsLink(static_txt))

    def test_announces_warning_text_above_link_in_infobar(self):
        Role = nvda_mocks.controlTypes.Role
        warning = "Notifications will only show if the PC is awake."
        t_warning = SimpleNamespace(role=Role.STATICTEXT, name=warning, children=[])
        link = SimpleNamespace(
            role=Role.LINK,
            name="Change power settings",
            description="",
            previous=None,
        )
        info_bar = SimpleNamespace(role=Role.GROUPING, children=[t_warning, link], parent=None)
        link.parent = info_bar

        order = []
        self.appMod.event_gainFocus(link, lambda: order.append("nextHandler"))
        self.assertEqual(order, ["nextHandler"])
        self.assertEqual(nvda_mocks.ui.messages, [warning])

    def test_announces_warning_text_from_nested_previous_panel(self):
        Role = nvda_mocks.controlTypes.Role
        warning = "Alarms will only ring when the computer is awake."
        t_warning = SimpleNamespace(role=Role.STATICTEXT, name=warning, children=[])
        text_panel = SimpleNamespace(role=Role.PANE, children=[t_warning])
        link = SimpleNamespace(
            role=Role.LINK,
            name="Change power settings",
            description="",
            previous=None,
        )
        action_panel = SimpleNamespace(role=Role.PANE, children=[link], previous=text_panel)
        link.parent = action_panel
        container = SimpleNamespace(role=Role.GROUPING, children=[text_panel, action_panel], parent=None)
        text_panel.parent = container
        action_panel.parent = container

        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [warning])

    def test_does_not_leak_across_listitem_or_window_boundary(self):
        Role = nvda_mocks.controlTypes.Role
        prev_card_text = SimpleNamespace(
            role=Role.STATICTEXT,
            name="Unrelated alarm item description text here.",
            children=[],
        )
        prev_card = SimpleNamespace(role=Role.LISTITEM, children=[prev_card_text])
        link = SimpleNamespace(
            role=Role.LINK,
            name="Change power settings",
            description="",
            previous=None,
        )
        curr_card = SimpleNamespace(role=Role.LISTITEM, children=[link], previous=prev_card)
        link.parent = curr_card
        lst = SimpleNamespace(role=Role.LIST, children=[prev_card, curr_card], parent=None)
        prev_card.parent = lst
        curr_card.parent = lst

        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [])

    def test_duplicate_focus_suppressed_and_reannounced_after_moving_away(self):
        Role = nvda_mocks.controlTypes.Role
        warning = "Notifications will only show if the PC is awake."
        t_warning = SimpleNamespace(role=Role.STATICTEXT, name=warning, children=[])
        link = SimpleNamespace(
            role=Role.LINK,
            name="Change power settings",
            description="",
            previous=t_warning,
            parent=None,
        )
        other_btn = SimpleNamespace(role=Role.BUTTON, name="Add an alarm", description="", parent=None)

        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [warning])

        # Immediate duplicate focus is suppressed
        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [warning])

        # Moving away and returning announces again
        self.appMod.event_gainFocus(other_btn, lambda: None)
        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [warning, warning])

    def test_does_not_duplicate_if_already_in_description(self):
        Role = nvda_mocks.controlTypes.Role
        warning = "Notifications will only show if the PC is awake."
        t_warning = SimpleNamespace(role=Role.STATICTEXT, name=warning, children=[])
        link = SimpleNamespace(
            role=Role.LINK,
            name="Change power settings",
            description=warning,
            previous=t_warning,
            parent=None,
        )

        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [])

    def test_unrelated_controls_when_link_absent_do_nothing(self):
        Role = nvda_mocks.controlTypes.Role
        add_btn = SimpleNamespace(
            role=Role.BUTTON,
            name="Add an alarm",
            description="",
            previous=SimpleNamespace(role=Role.STATICTEXT, name="You don't have any alarms.", children=[]),
            parent=None,
        )

        called = []
        self.appMod.event_gainFocus(add_btn, lambda: called.append(True))
        self.assertEqual(len(called), 1)
        self.assertEqual(nvda_mocks.ui.messages, [])

    def test_uses_bounded_firstChild_traversal(self):
        Role = nvda_mocks.controlTypes.Role
        warning = "Notifications will only show if the PC is awake."

        class GuardedNode:
            def __init__(self, role, name="", next_obj=None, first_child=None, parent=None, previous=None):
                self.role = role
                self.name = name
                self.description = ""
                self.next = next_obj
                self._first_child = first_child
                self.parent = parent
                self.previous = previous

            @property
            def firstChild(self):
                return self._first_child

            @property
            def children(self):
                raise AssertionError(".children should not be materialized when firstChild exists")

        link = GuardedNode(Role.LINK, name="Change power settings")
        t_warning = GuardedNode(Role.STATICTEXT, name=warning, next_obj=link)
        link.previous = t_warning
        parent = GuardedNode(Role.GROUPING, first_child=t_warning)
        t_warning.parent = parent
        link.parent = parent

        self.appMod.event_gainFocus(link, lambda: None)
        self.assertEqual(nvda_mocks.ui.messages, [warning])


if __name__ == "__main__":
    unittest.main()
