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
#
# Enhancements for Windows 11 New WinUI 3 Search (hosted in ShellHost.exe):
# Delegates to globalPlugins.win11_access.winui_search without affecting old
# Windows Search (SearchHost.exe, SearchUI.exe, StartMenuExperienceHost.exe) or
# other ShellHost UIs.

from collections import deque
import time
import weakref
import api
import controlTypes
import inputCore
import keyboardHandler
import winUser
from logHandler import log
import NVDAObjects.UIA
import appModuleHandler

try:
    from globalPlugins.win11_access import winui_search
except ImportError:
    winui_search = None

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

# Short-lived per-(appName, rootHwnd, rootWindowText) cache for isModernRunDialog results
# so navigating lists in non-RunDialog WinUI windows (Share, Quick Settings, etc.)
# avoids repeated cross-process UIA tree walks.
_runDialogHwndCache = {}
_RUN_DIALOG_CACHE_TTL_NEGATIVE = 3.0
_RUN_DIALOG_CACHE_TTL_POSITIVE = 5.0

_SKIP_DESCEND_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "LIST", None),
        getattr(controlTypes.Role, "LISTITEM", None),
        getattr(controlTypes.Role, "TABLE", None),
        getattr(controlTypes.Role, "TABLEROW", None),
        getattr(controlTypes.Role, "DATAGRID", None),
        getattr(controlTypes.Role, "DATAITEM", None),
        getattr(controlTypes.Role, "TREE", None),
        getattr(controlTypes.Role, "TREEITEM", None),
        getattr(controlTypes.Role, "MENU", None),
        getattr(controlTypes.Role, "POPUPMENU", None),
        getattr(controlTypes.Role, "MENUITEM", None),
    )
    if r is not None
)


def _clearRunDialogCache():
    """Clears cached Run dialog detection results."""
    _runDialogHwndCache.clear()


def _getAppNameLower(obj):
    if not obj:
        return ""
    try:
        appModule = getattr(obj, "appModule", None)
        return (getattr(appModule, "appName", None) or "").lower()
    except Exception:
        return ""


def _getRootHwnd(obj):
    try:
        hwnd = getattr(obj, "windowHandle", None)
        if not hwnd:
            return None
        rootHwnd = winUser.getAncestor(hwnd, winUser.GA_ROOT)
        return rootHwnd or hwnd
    except Exception:
        return None


def _getWindowTextSafe(hwnd):
    if not hwnd:
        return ""
    try:
        return winUser.getWindowText(hwnd) or ""
    except Exception:
        return ""


_MISSING = object()


def _iterChildrenLimited(curr, limit=12):
    """
    Yields up to `limit` direct children using firstChild/next traversal when available,
    avoiding full UIA .children list materialization on large WinUI containers.
    Falls back to .children[:limit] for objects without a firstChild attribute (e.g. mocks).
    """
    try:
        firstChild = getattr(curr, "firstChild", _MISSING)
    except Exception:
        return

    if firstChild is not _MISSING:
        child = firstChild
        count = 0
        seen = set()
        while child is not None and count < limit:
            cid = id(child)
            if cid in seen:
                break
            seen.add(cid)
            yield child
            count += 1
            if count >= limit:
                break
            try:
                child = child.next
            except Exception:
                break
        return

    try:
        children = getattr(curr, "children", None) or ()
    except Exception:
        return
    for child in children[:limit]:
        yield child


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
    if winui_search is not None:
        try:
            winui_search.onGesture()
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


def _hasRunDialogIdentifier(obj, checkedHwnds=None, uiaCls=None, checkHwnd=True):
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
        if uiaCls is None:
            uiaCls = getattr(NVDAObjects.UIA, "UIA", ())
        if isinstance(obj, uiaCls) or hasattr(obj, "UIAAutomationId"):
            autoId = getattr(obj, "UIAAutomationId", "") or ""
            if _textHasRunDialogIdentifier(autoId):
                return True
    except Exception:
        pass

    if checkHwnd:
        try:
            hwnd = getattr(obj, "windowHandle", None)
            if hwnd and (checkedHwnds is None or hwnd not in checkedHwnds):
                if checkedHwnds is not None:
                    checkedHwnds.add(hwnd)
                if _textHasRunDialogIdentifier(_getWindowTextSafe(hwnd)):
                    return True
                rootHwnd = winUser.getAncestor(hwnd, winUser.GA_ROOT)
                if rootHwnd and rootHwnd != hwnd and (checkedHwnds is None or rootHwnd not in checkedHwnds):
                    if checkedHwnds is not None:
                        checkedHwnds.add(rootHwnd)
                    if _textHasRunDialogIdentifier(_getWindowTextSafe(rootHwnd)):
                        return True
        except Exception:
            pass

    return False


def _findRunDialogInShallowTree(root, maxDepth=3, maxNodes=24, maxChildren=12, checkedHwnds=None, uiaCls=None):
    """Shallow breadth-first check for a RunDialog identifier in a container's immediate subtree."""
    if not root:
        return False
    if uiaCls is None:
        uiaCls = getattr(NVDAObjects.UIA, "UIA", ())
    if checkedHwnds is None:
        checkedHwnds = set()

    queue = deque([(root, 0)])
    visited = set()
    nodesChecked = 0

    while queue and nodesChecked < maxNodes:
        curr, depth = queue.popleft()
        currId = id(curr)
        if currId in visited:
            continue
        visited.add(currId)
        nodesChecked += 1

        if _hasRunDialogIdentifier(curr, checkedHwnds=checkedHwnds, uiaCls=uiaCls, checkHwnd=False):
            return True

        if depth < maxDepth:
            try:
                role = getattr(curr, "role", None)
            except Exception:
                role = None
            if role in _SKIP_DESCEND_ROLES:
                continue
            for child in _iterChildrenLimited(curr, limit=maxChildren):
                queue.append((child, depth + 1))

    return False


def isModernRunDialog(obj):
    """
    Determines whether the object is inside the Windows 11 modern WinUI Run dialog.
    Returns False for classic Run dialog (explorer.exe) and other shellhost UIs
    such as Quick Settings, Notification Center, or the Windows Share dialog.
    """
    if not obj:
        return False

    appName = _getAppNameLower(obj)
    if appName not in SHELLHOST_APP_NAMES:
        return False

    rootHwnd = _getRootHwnd(obj)
    rootWindowText = _getWindowTextSafe(rootHwnd) if rootHwnd else ""
    cacheKey = (appName, rootHwnd, rootWindowText) if rootHwnd else None
    now = time.time()

    if cacheKey is not None:
        cached = _runDialogHwndCache.get(cacheKey)
        if cached is not None:
            cachedResult, cachedTime = cached
            ttl = _RUN_DIALOG_CACHE_TTL_POSITIVE if cachedResult else _RUN_DIALOG_CACHE_TTL_NEGATIVE
            if (now - cachedTime) < ttl:
                return cachedResult

    # Fast title match avoids any UIA tree traversal for English Run Dialog titles
    if rootWindowText and _textHasRunDialogIdentifier(rootWindowText):
        if cacheKey is not None:
            _runDialogHwndCache[cacheKey] = (True, now)
        return True

    uiaCls = getattr(NVDAObjects.UIA, "UIA", ())
    checkedHwnds = set()
    if rootHwnd:
        checkedHwnds.add(rootHwnd)

    topAncestor = obj
    curr = obj
    visited = set()
    for _ in range(12):
        if not curr or id(curr) in visited:
            break
        # Never climb out of ShellHost/ShellExperienceHost or into another window (e.g. Desktop)
        if curr is not obj:
            if not isShellHostApp(curr):
                break
            if rootHwnd:
                currRootHwnd = _getRootHwnd(curr)
                if currRootHwnd and currRootHwnd != rootHwnd:
                    break
        visited.add(id(curr))
        if _hasRunDialogIdentifier(curr, checkedHwnds=checkedHwnds, uiaCls=uiaCls, checkHwnd=True):
            if cacheKey is not None:
                _runDialogHwndCache[cacheKey] = (True, now)
            return True
        topAncestor = curr
        try:
            curr = getattr(curr, "parent", None)
        except Exception:
            break

    fgRootHwnd = None
    try:
        fg = api.getForegroundObject()
        if fg and isShellHostApp(fg):
            fgRootHwnd = _getRootHwnd(fg)
            if fgRootHwnd == rootHwnd or not rootHwnd:
                if _hasRunDialogIdentifier(fg, checkedHwnds=checkedHwnds, uiaCls=uiaCls, checkHwnd=True):
                    if cacheKey is not None:
                        _runDialogHwndCache[cacheKey] = (True, now)
                    return True
                if _findRunDialogInShallowTree(
                    fg, maxDepth=3, maxNodes=24, maxChildren=12, checkedHwnds=checkedHwnds, uiaCls=uiaCls
                ):
                    if cacheKey is not None:
                        _runDialogHwndCache[cacheKey] = (True, now)
                    return True
    except Exception:
        pass

    # Only walk topAncestor if it was not already covered by the foreground walk
    alreadyWalkedFg = fgRootHwnd is not None and (fgRootHwnd == rootHwnd or topAncestor is fg)
    if topAncestor is not None and not alreadyWalkedFg:
        if _findRunDialogInShallowTree(
            topAncestor, maxDepth=3, maxNodes=24, maxChildren=12, checkedHwnds=checkedHwnds, uiaCls=uiaCls
        ):
            if cacheKey is not None:
                _runDialogHwndCache[cacheKey] = (True, now)
            return True

    if cacheKey is not None:
        _runDialogHwndCache[cacheKey] = (False, now)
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
    1. The incoming announcement text is non-empty,
    2. Current focus is a LISTITEM in ShellHost/ShellExperienceHost whose name matches
       the redundant short command/program name, AND
    3. It is inside the Windows 11 modern Run dialog's suggestions list.
    """
    if not text or not isinstance(text, str) or not text.strip():
        return False

    try:
        focus = api.getFocusObject()
    except Exception:
        return False

    if not focus or not isShellHostApp(focus):
        return False

    try:
        if getattr(focus, "role", None) != controlTypes.Role.LISTITEM:
            return False
    except Exception:
        return False

    # Cheap string match first to avoid any Run dialog tree check on unrelated announcements
    if not isRedundantSuggestionAnnouncement(text, focus):
        return False

    return isRunDialogSuggestionItem(focus)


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
        self._lastFocusRef = None
        _registerGestureHook()

    def terminate(self):
        self._lastFocusRef = None
        _clearRunDialogCache()
        if winui_search is not None:
            try:
                winui_search.resetState()
            except Exception:
                pass
        _unregisterGestureHook()
        if hasattr(super(), "terminate"):
            super().terminate()

    def _setLastFocusRef(self, obj):
        try:
            self._lastFocusRef = weakref.ref(obj) if obj is not None else None
        except TypeError:
            self._lastFocusRef = None

    def _isKnownNonSuggestionFocus(self):
        if self._lastFocusIsSuggestion is not False or self._lastFocusRef is None:
            return False
        lastFocus = self._lastFocusRef()
        if lastFocus is None:
            return False
        try:
            return api.getFocusObject() is lastFocus
        except Exception:
            return False

    def event_foreground(self, obj, nextHandler):
        self._lastFocusIsSuggestion = False
        self._lastFocusRef = None
        _clearRunDialogCache()
        if winui_search is not None:
            try:
                winui_search.clearCache()
                winui_search.cancelPendingAnnouncement()
            except Exception:
                pass
        if hasattr(super(), "event_foreground"):
            super().event_foreground(obj, nextHandler)
        else:
            nextHandler()

    def event_gainFocus(self, obj, nextHandler):
        if winui_search is not None:
            try:
                if winui_search.handleElementSelected(obj, isRunDialogFn=isModernRunDialog):
                    self._lastFocusIsSuggestion = False
                    self._setLastFocusRef(obj)
                    winui_search.onFocusChanged(obj)
                    return
            except Exception as e:
                log.error(f"win11_access: Error in winui_search gainFocus handler: {e}")

        if hasattr(super(), "event_gainFocus"):
            super().event_gainFocus(obj, nextHandler)
        else:
            nextHandler()
        try:
            self._lastFocusIsSuggestion = isRunDialogSuggestionItem(obj)
            self._setLastFocusRef(obj)
        except Exception:
            self._lastFocusIsSuggestion = False
            self._lastFocusRef = None
        if winui_search is not None:
            try:
                winui_search.onFocusChanged(obj)
            except Exception:
                pass

    def event_UIA_elementSelected(self, obj, nextHandler):
        if winui_search is not None:
            try:
                if winui_search.handleElementSelected(obj, nextHandler=nextHandler, isRunDialogFn=isModernRunDialog):
                    return
            except Exception as e:
                log.error(f"win11_access: Error in winui_search event_UIA_elementSelected: {e}")

        if hasattr(super(), "event_UIA_elementSelected"):
            super().event_UIA_elementSelected(obj, nextHandler)
        else:
            nextHandler()

    def event_selection(self, obj, nextHandler):
        if winui_search is not None:
            try:
                if winui_search.handleElementSelected(obj, nextHandler=nextHandler, isRunDialogFn=isModernRunDialog):
                    return
            except Exception as e:
                log.error(f"win11_access: Error in winui_search event_selection: {e}")

        if hasattr(super(), "event_selection"):
            super().event_selection(obj, nextHandler)
        else:
            nextHandler()

    def event_nameChange(self, obj, nextHandler):
        if winui_search is not None and winui_search.hasPendingPlaceholder():
            try:
                winui_search.handleNameChange(obj)
            except Exception as e:
                log.error(f"win11_access: Error in winui_search event_nameChange: {e}")

        if hasattr(super(), "event_nameChange"):
            super().event_nameChange(obj, nextHandler)
        else:
            nextHandler()

    def event_focusEntered(self, obj, nextHandler):
        try:
            if (
                self._lastFocusIsSuggestion is not False
                and getattr(obj, "role", None) == controlTypes.Role.LIST
                and isListNavigationKey()
                and isRunDialogSuggestionsList(obj)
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
            if displayString and winui_search is not None:
                if winui_search.shouldSuppressNotification(obj, displayString, isRunDialogFn=isModernRunDialog):
                    log.debug(
                        f"win11_access: Suppressed WinUI 3 Search UIA notification: {displayString!r}"
                    )
                    return
            if (
                displayString
                and not self._isKnownNonSuggestionFocus()
                and shouldSuppressSuggestionAnnouncement(obj, displayString)
            ):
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
            if text and winui_search is not None:
                if winui_search.shouldSuppressLiveRegionChange(obj, text, isRunDialogFn=isModernRunDialog):
                    log.debug(
                        f"win11_access: Suppressed WinUI 3 Search liveRegionChange: {text!r}"
                    )
                    return
            if not self._isKnownNonSuggestionFocus():
                if text and shouldSuppressSuggestionAnnouncement(obj, text):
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
