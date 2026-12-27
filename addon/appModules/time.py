# -*- coding: UTF-8 -*-
# time.py
# NVDA App Module for Windows 11 Clock (Time.exe)
# Part of win11_access add-on.
# Author: Bibek Sharma Dhakal
#
# Enhancements for Windows 11 Clock:
# - Alarms section: When focus lands on the "Change power settings" link,
#   automatically announces the warning text positioned above it (e.g. explaining
#   that alarms only ring when the PC is awake), so users do not miss this info.

import time as _time
import controlTypes
import ui
from logHandler import log
import NVDAObjects.UIA
import appModuleHandler

try:
    from nvdaBuiltin.appModules.time import AppModule as BuiltInAppModule
except ImportError:
    BuiltInAppModule = appModuleHandler.AppModule

LINK_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "LINK", None),
        getattr(controlTypes.Role, "BUTTON", None),
    )
    if r is not None
)

TEXT_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "STATICTEXT", None),
        getattr(controlTypes.Role, "LABEL", None),
        getattr(controlTypes.Role, "TEXT", None),
    )
    if r is not None
)

INTERACTIVE_SKIP_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "BUTTON", None),
        getattr(controlTypes.Role, "TOGGLEBUTTON", None),
        getattr(controlTypes.Role, "SWITCH", None),
        getattr(controlTypes.Role, "CHECKBOX", None),
        getattr(controlTypes.Role, "COMBOBOX", None),
        getattr(controlTypes.Role, "EDITABLETEXT", None),
        getattr(controlTypes.Role, "LIST", None),
        getattr(controlTypes.Role, "LISTITEM", None),
        getattr(controlTypes.Role, "SLIDER", None),
        getattr(controlTypes.Role, "SPINBUTTON", None),
        getattr(controlTypes.Role, "MENUITEM", None),
        getattr(controlTypes.Role, "LINK", None),
    )
    if r is not None
)

CONTAINER_STOP_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "WINDOW", None),
        getattr(controlTypes.Role, "LIST", None),
        getattr(controlTypes.Role, "LISTITEM", None),
    )
    if r is not None
)

_MISSING = object()


def _getAutomationIdLower(obj):
    """Safely extracts the lowercase UIA AutomationId from an object."""
    try:
        if isinstance(obj, getattr(NVDAObjects.UIA, "UIA", ())) or hasattr(obj, "UIAAutomationId"):
            return (getattr(obj, "UIAAutomationId", "") or "").strip().lower()
    except Exception:
        pass
    return ""


def isChangePowerSettingsLink(obj):
    """
    Checks whether `obj` is the "Change power settings" link/button in the
    Alarms section of Windows 11 Clock.
    """
    if not obj:
        return False
    try:
        if getattr(obj, "role", None) not in LINK_ROLES:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name == "change power settings":
            return True
        if "powersettings" in autoId or "power_settings" in autoId:
            return True
    except Exception:
        pass

    return False


def _getElementText(el):
    for attr in ("name", "displayText", "value"):
        try:
            val = getattr(el, attr, "")
            if isinstance(val, str):
                cleaned = val.strip()
                if cleaned:
                    return cleaned
        except Exception:
            pass
    return None


def _isTextElement(el):
    role = getattr(el, "role", None)
    if role in TEXT_ROLES:
        return True
    if role is None:
        try:
            if not getattr(el, "children", None) and getattr(el, "firstChild", None) is None:
                return True
        except Exception:
            pass
    return False


def _isSkippableContextText(text, controlName):
    cleaned = (text or "").strip()
    if not cleaned:
        return True
    if controlName and cleaned.lower() == controlName.strip().lower():
        return True
    return False


def _isDescriptiveText(text):
    return len(text.split()) >= 4 or len(text) >= 25


def _getChildrenList(el, limit=25):
    """
    Returns up to `limit` direct children using firstChild/next traversal when
    available, avoiding full UIA .children materialization on large containers.
    """
    try:
        firstChild = getattr(el, "firstChild", _MISSING)
    except Exception:
        return []

    if firstChild is not _MISSING:
        result = []
        curr = firstChild
        visited = set()
        while curr is not None and len(result) < limit:
            currId = id(curr)
            if currId in visited:
                break
            visited.add(currId)
            result.append(curr)
            try:
                curr = curr.next
            except Exception:
                break
        return result

    try:
        children = getattr(el, "children", None) or ()
        return list(children[:limit])
    except Exception:
        return []


def _collectPrecedingSiblings(node, maxSiblings=15):
    """
    Returns preceding siblings of `node` ordered from closest above to farthest above.
    """
    siblings = []
    seen = {id(node)}

    try:
        curr = getattr(node, "previous", None)
        count = 0
        while curr is not None and count < maxSiblings:
            currId = id(curr)
            if currId in seen:
                break
            seen.add(currId)
            siblings.append(curr)
            curr = getattr(curr, "previous", None)
            count += 1
    except Exception:
        pass

    try:
        parent = getattr(node, "parent", None)
        if parent is not None:
            children = _getChildrenList(parent)
            nodeIdx = None
            for idx, child in enumerate(children):
                if child is node or child == node:
                    nodeIdx = idx
                    break
            if nodeIdx is not None and nodeIdx > 0:
                for sib in reversed(children[:nodeIdx]):
                    sibId = id(sib)
                    if sibId not in seen:
                        seen.add(sibId)
                        siblings.append(sib)
                        if len(siblings) >= maxSiblings:
                            break
    except Exception:
        pass

    return siblings


def _collectTextCandidatesFromElement(el, controlName, maxDepth=3):
    candidates = []
    visited = set()

    def _walk(curr, depth):
        currId = id(curr)
        if currId in visited:
            return
        visited.add(currId)

        if _isTextElement(curr):
            text = _getElementText(curr)
            if text and not _isSkippableContextText(text, controlName):
                candidates.append(text)
            return

        if depth >= maxDepth:
            return

        if getattr(curr, "role", None) in INTERACTIVE_SKIP_ROLES:
            return

        for child in reversed(_getChildrenList(curr)):
            _walk(child, depth + 1)

    _walk(el, 0)
    return candidates


def findTextAboveControl(obj):
    """
    Locates the descriptive static text positioned above a control in Windows Clock
    (such as the warning above the "Change power settings" link in Alarms).
    """
    if not obj:
        return None

    controlName = (getattr(obj, "name", "") or "").strip()
    fallbackCandidate = None
    curr = obj

    for level in range(3):
        for sib in _collectPrecedingSiblings(curr):
            for text in _collectTextCandidatesFromElement(sib, controlName):
                if _isDescriptiveText(text):
                    return text
                if level < 2 and fallbackCandidate is None:
                    fallbackCandidate = text

        parent = getattr(curr, "parent", None)
        if fallbackCandidate is not None:
            return fallbackCandidate
        if not parent or getattr(parent, "role", None) in CONTAINER_STOP_ROLES:
            break
        curr = parent

    return fallbackCandidate


class AppModule(BuiltInAppModule):
    """
    App module for Windows 11 Clock (Time.exe).
    Announces the descriptive warning text above the "Change power settings" link
    in the Alarms section when the link receives focus.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._lastAnnouncedText = None
        self._lastAnnouncedTime = 0.0

    def event_gainFocus(self, obj, nextHandler):
        if hasattr(super(), "event_gainFocus"):
            super().event_gainFocus(obj, nextHandler)
        else:
            nextHandler()

        try:
            if isChangePowerSettingsLink(obj):
                contextText = findTextAboveControl(obj)
                now = _time.time()
                if contextText:
                    objName = (getattr(obj, "name", "") or "").strip()
                    objDesc = (getattr(obj, "description", "") or "").strip()
                    if contextText not in objName and contextText not in objDesc:
                        if (
                            contextText != self._lastAnnouncedText
                            or (now - self._lastAnnouncedTime) > 1.0
                        ):
                            self._lastAnnouncedText = contextText
                            self._lastAnnouncedTime = now
                            ui.message(contextText)
                else:
                    self._lastAnnouncedText = None
            else:
                self._lastAnnouncedText = None
        except Exception as e:
            log.error(f"win11_access: Error in time (Windows Clock) event_gainFocus: {e}")
