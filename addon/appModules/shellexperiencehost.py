# -*- coding: UTF-8 -*-
# shellexperiencehost.py
# NVDA App Module for Windows Shell Experience Host / Shell Host (ShellExperienceHost.exe, ShellHost.exe)
# Part of win11_access add-on.
# Author: Bibek Sharma Dhakal
#
# Enhancements for Windows 11 Modern WinUI Run Dialog (hosted in ShellHost.exe):
# 1. Suppresses the redundant short command/program name announcement (via UIA notification
#    or live region change) that interrupts the full suggestion list item text and path
#    when navigating the Run dialog suggestions list.
# 2. Suppresses repetitive "list" focusEntered announcements when navigating items in the
#    suggestions list with Up/Down, PageUp/PageDown, and Home/End.

import time
import api
import controlTypes
import inputCore
import keyboardHandler
import winUser
from logHandler import log
import NVDAObjects.UIA
import appModuleHandler

try:
    from nvdaBuiltin.appModules.shellexperiencehost import AppModule as BuiltInAppModule
except ImportError:
    BuiltInAppModule = appModuleHandler.AppModule

SHELLHOST_APP_NAMES = {
    "shellhost",
    "shellexperiencehost",
}

RUN_DIALOG_IDENTIFIERS = (
    "rundialog",
    "run dialog",
    "run_dialog",
)

SUGGESTION_SEPARATORS = (",", "\n", "\r", "\t", " - ")

LIST_NAV_VK_CODES = (
    getattr(winUser, "VK_UP", 0x26),
    getattr(winUser, "VK_DOWN", 0x28),
    getattr(winUser, "VK_PRIOR", 0x21),
    getattr(winUser, "VK_NEXT", 0x22),
    getattr(winUser, "VK_HOME", 0x24),
    getattr(winUser, "VK_END", 0x23),
)

LIST_NAV_KEY_NAMES = {
    "uparrow",
    "downarrow",
    "up",
    "down",
    "pageup",
    "pagedown",
    "prior",
    "next",
    "home",
    "end",
}

_lastListNavTime = 0.0
_gestureHookRefCount = 0


def _onDecideExecuteGesture(gesture):
    """Tracks whether the current gesture is Up/Down, PageUp/PageDown, or Home/End."""
    global _lastListNavTime
    try:
        vk = getattr(gesture, "vkCode", None)
        mainKeyName = (getattr(gesture, "mainKeyName", "") or "").lower()
        modifiers = getattr(gesture, "modifierNames", None) or ()
        if not modifiers and (vk in LIST_NAV_VK_CODES or mainKeyName in LIST_NAV_KEY_NAMES):
            _lastListNavTime = time.time()
        else:
            _lastListNavTime = 0.0
    except Exception:
        pass
    return True


def _registerGestureHook():
    global _gestureHookRefCount
    if _gestureHookRefCount == 0:
        try:
            inputCore.decide_executeGesture.register(_onDecideExecuteGesture)
        except Exception as e:
            log.error(f"win11_access: Failed to register Run dialog gesture hook: {e}")
    _gestureHookRefCount += 1


def _unregisterGestureHook():
    global _gestureHookRefCount
    if _gestureHookRefCount > 0:
        _gestureHookRefCount -= 1
        if _gestureHookRefCount == 0:
            try:
                inputCore.decide_executeGesture.unregister(_onDecideExecuteGesture)
            except Exception as e:
                log.error(f"win11_access: Failed to unregister Run dialog gesture hook: {e}")


def isListNavigationKey():
    """Returns True if the current transition was triggered by Up/Down, PageUp/PageDown, or Home/End."""
    if (time.time() - _lastListNavTime) < 0.8:
        return True

    lastPass = getattr(keyboardHandler, "lastPassThroughKeyDown", None)
    if lastPass and isinstance(lastPass, tuple) and len(lastPass) >= 1:
        if lastPass[0] in LIST_NAV_VK_CODES:
            return True

    try:
        for vk in LIST_NAV_VK_CODES:
            if winUser.getKeyState(vk) & 0x8000:
                return True
    except Exception:
        pass

    return False


def isShellHostApp(obj):
    """Checks whether the object belongs to ShellHost or ShellExperienceHost."""
    if not obj:
        return False
    try:
        appModule = getattr(obj, "appModule", None)
        appName = (getattr(appModule, "appName", None) or "").lower()
        return appName in SHELLHOST_APP_NAMES
    except Exception:
        return False


def _textHasRunDialogIdentifier(text):
    if not text or not isinstance(text, str):
        return False
    textLower = text.strip().lower()
    return any(ident in textLower for ident in RUN_DIALOG_IDENTIFIERS)


def _hasRunDialogIdentifier(obj):
    """Checks whether an object's name, AutomationId, or window title identifies the modern Run dialog."""
    if not obj:
        return False
    try:
        name = getattr(obj, "name", "") or ""
        if _textHasRunDialogIdentifier(name):
            return True
    except Exception:
        pass

    try:
        uiaCls = getattr(NVDAObjects.UIA, "UIA", ())
        if isinstance(obj, uiaCls) or hasattr(obj, "UIAAutomationId"):
            autoId = getattr(obj, "UIAAutomationId", "") or ""
            if _textHasRunDialogIdentifier(autoId):
                return True
    except Exception:
        pass

    try:
        hwnd = getattr(obj, "windowHandle", None)
        if hwnd:
            if _textHasRunDialogIdentifier(winUser.getWindowText(hwnd) or ""):
                return True
            rootHwnd = winUser.getAncestor(hwnd, winUser.GA_ROOT)
            if rootHwnd and rootHwnd != hwnd:
                if _textHasRunDialogIdentifier(winUser.getWindowText(rootHwnd) or ""):
                    return True
    except Exception:
        pass

    return False


def _findRunDialogInShallowTree(root, maxDepth=3, maxNodes=30):
    """Shallow breadth-first check for a RunDialog identifier in a container's immediate subtree."""
    if not root:
        return False
    queue = [(root, 0)]
    visited = set()
    nodesChecked = 0

    while queue and nodesChecked < maxNodes:
        curr, depth = queue.pop(0)
        currId = id(curr)
        if currId in visited:
            continue
        visited.add(currId)
        nodesChecked += 1

        if _hasRunDialogIdentifier(curr):
            return True

        if depth < maxDepth:
            try:
                for child in getattr(curr, "children", []) or []:
                    queue.append((child, depth + 1))
            except Exception:
                pass

    return False


def isModernRunDialog(obj):
    """
    Determines whether the object is inside the Windows 11 modern WinUI Run dialog.
    Returns False for classic Run dialog (explorer.exe) and other shellhost UIs
    such as Quick Settings or Notification Center.
    """
    if not obj or not isShellHostApp(obj):
        return False

    topAncestor = obj
    curr = obj
    visited = set()
    for _ in range(12):
        if not curr or id(curr) in visited:
            break
        visited.add(id(curr))
        if _hasRunDialogIdentifier(curr):
            return True
        topAncestor = curr
        curr = getattr(curr, "parent", None)

    try:
        fg = api.getForegroundObject()
        if fg:
            if _hasRunDialogIdentifier(fg):
                return True
            if isShellHostApp(fg) and _findRunDialogInShallowTree(fg, maxDepth=3, maxNodes=30):
                return True
    except Exception:
        pass

    if topAncestor is not None and _findRunDialogInShallowTree(topAncestor, maxDepth=3, maxNodes=30):
        return True

    return False


def isRunDialogSuggestionItem(obj):
    """
    Checks whether obj is a focused/focusable suggestion list item inside the
    Windows 11 modern Run dialog's suggestions list.
    """
    if not obj or not isShellHostApp(obj):
        return False

    try:
        if getattr(obj, "role", None) != controlTypes.Role.LISTITEM:
            return False

        parent = getattr(obj, "parent", None)
        if parent is not None:
            parentRole = getattr(parent, "role", None)
            if parentRole not in (None, controlTypes.Role.LIST):
                return False

        return isModernRunDialog(obj)
    except Exception:
        return False


def isRunDialogSuggestionsList(obj):
    """
    Checks whether obj is the suggestions list container inside the
    Windows 11 modern Run dialog.
    """
    if not obj or not isShellHostApp(obj):
        return False

    try:
        if getattr(obj, "role", None) != controlTypes.Role.LIST:
            return False
        return isModernRunDialog(obj)
    except Exception:
        return False


def isRedundantSuggestionAnnouncement(text, focusObj):
    """
    Checks whether an incoming announcement string (such as 'notepad') duplicates
    the command/program name portion of the currently focused suggestion list item
    (such as 'notepad, C:\\Program Files\\...\\Notepad.exe').
    """
    if not text or not isinstance(text, str) or not focusObj:
        return False

    textClean = text.strip()
    if not textClean:
        return False

    try:
        focusName = (getattr(focusObj, "name", "") or "").strip()
    except Exception:
        return False

    if not focusName:
        return False

    textLower = textClean.lower()
    focusLower = focusName.lower()

    if textLower == focusLower:
        return True

    firstPart = focusLower.split(",", 1)[0].strip()
    if firstPart == textLower:
        return True

    if any(focusLower.startswith(textLower + sep) for sep in SUGGESTION_SEPARATORS):
        return True

    return False


def shouldSuppressSuggestionAnnouncement(obj, text):
    """
    Returns True only when:
    1. Current focus is on a suggestion list item in the Windows 11 modern Run dialog, AND
    2. The incoming announcement text is the redundant short command/program name.
    """
    if not text or not isinstance(text, str) or not text.strip():
        return False

    try:
        focus = api.getFocusObject()
    except Exception:
        return False

    if not isRunDialogSuggestionItem(focus):
        return False

    return isRedundantSuggestionAnnouncement(text, focus)


class AppModule(BuiltInAppModule):
    """
    App module for Windows Shell Host / Shell Experience Host.
    Preserves all built-in functionality, suppresses redundant command-name
    announcements, and suppresses repetitive 'list' announcements when navigating
    the Windows 11 modern Run dialog suggestions list.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._lastFocusIsSuggestion = None
        _registerGestureHook()

    def terminate(self):
        _unregisterGestureHook()
        if hasattr(super(), "terminate"):
            super().terminate()

    def event_foreground(self, obj, nextHandler):
        self._lastFocusIsSuggestion = False
        if hasattr(super(), "event_foreground"):
            super().event_foreground(obj, nextHandler)
        else:
            nextHandler()

    def event_gainFocus(self, obj, nextHandler):
        try:
            self._lastFocusIsSuggestion = isRunDialogSuggestionItem(obj)
        except Exception:
            self._lastFocusIsSuggestion = False
        if hasattr(super(), "event_gainFocus"):
            super().event_gainFocus(obj, nextHandler)
        else:
            nextHandler()

    def event_focusEntered(self, obj, nextHandler):
        try:
            if (
                self._lastFocusIsSuggestion is not False
                and isRunDialogSuggestionsList(obj)
                and isListNavigationKey()
            ):
                log.debug("win11_access: Suppressed repetitive 'list' announcement in Run dialog suggestions")
                return
        except Exception as e:
            log.error(f"win11_access: Error in shellexperiencehost event_focusEntered: {e}")

        if hasattr(super(), "event_focusEntered"):
            super().event_focusEntered(obj, nextHandler)
        else:
            nextHandler()

    def event_UIA_notification(
        self,
        obj,
        nextHandler,
        notificationKind=None,
        notificationProcessing=None,
        displayString=None,
        activityId=None,
        **kwargs,
    ):
        try:
            if shouldSuppressSuggestionAnnouncement(obj, displayString):
                log.debug(
                    f"win11_access: Suppressed redundant Run dialog UIA notification: {displayString!r}"
                )
                return
        except Exception as e:
            log.error(f"win11_access: Error in shellexperiencehost event_UIA_notification: {e}")

        if hasattr(super(), "event_UIA_notification"):
            super().event_UIA_notification(
                obj,
                nextHandler,
                notificationKind=notificationKind,
                notificationProcessing=notificationProcessing,
                displayString=displayString,
                activityId=activityId,
                **kwargs,
            )
        else:
            nextHandler()

    def event_liveRegionChange(self, obj, nextHandler, **kwargs):
        try:
            text = getattr(obj, "name", "") or ""
            if shouldSuppressSuggestionAnnouncement(obj, text):
                log.debug(
                    f"win11_access: Suppressed redundant Run dialog liveRegionChange: {text!r}"
                )
                return
        except Exception as e:
            log.error(f"win11_access: Error in shellexperiencehost event_liveRegionChange: {e}")

        if hasattr(super(), "event_liveRegionChange"):
            super().event_liveRegionChange(obj, nextHandler, **kwargs)
        else:
            nextHandler()
