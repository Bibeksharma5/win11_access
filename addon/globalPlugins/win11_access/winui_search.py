# -*- coding: UTF-8 -*-
# winui_search.py
# Enhancements for the new WinUI 3-based Windows 11 Search (hosted in ShellHost.exe).
# Part of win11_access add-on.
# Author: Bibek Sharma Dhakal
#
# Does NOT affect classic/old Windows Search (SearchHost.exe, SearchUI.exe,
# StartMenuExperienceHost.exe), the modern Run dialog, or other ShellHost UIs.
#
# Enhancements:
# 1. Replaces the raw ViewModel placeholder announcement
#    ("RunUX.Palettes.ViewModels.PaletteItemViewModel  1 of N") when typing in
#    the search box with the actual result item name and position info.
# 2. Suppresses the repetitive "Expanded" UIA notification / live region
#    announcement emitted after navigating to document results (e.g. PDF, DOCX).

from collections import deque
import time
import weakref
import api
import controlTypes
import core
from logHandler import log
import NVDAObjects.UIA

try:
    import winUser
except ImportError:
    winUser = None

SHELLHOST_APP_NAMES = {
    "shellhost",
    "shellexperiencehost",
}

RUN_DIALOG_IDENTIFIERS = (
    "rundialog",
    "run dialog",
    "run_dialog",
)

# Exact placeholder emitted by WinUI 3 Search while virtualized ListViewItem
# AutomationProperties.Name has not yet bound away from the C# ViewModel type name.
PLACEHOLDER_EXACT_MARKERS = (
    "runux.palettes.viewmodels.paletteitemviewmodel",
)

# Notifications / live region strings to suppress inside WinUI 3 Search when
# focus is on the Search edit box or a search result item.
SUPPRESSED_NOTIFICATIONS = {
    "expanded",
}

# Confirmed from NVDA 2026.3.3 debug log for the WinUI 3 Search edit box:
# <NVDAObjects.Dynamic_FindXamlEditableTextEditableTextWithAutoSelectDetectionUIA>
SEARCH_EDIT_CLASS_MARKERS = (
    "findxamleditabletext",
)

SEARCH_RESULT_BULLET = " \u2022 "
INPUT_SITE_WINDOW_CLASS = "inputsitewindowclass"

# Short bounded retry schedule (ms) when XAML has not finished binding the
# result item's Name or child TextBlocks at the moment UIA_elementSelected fires.
_RETRY_DELAYS_MS = (80, 140, 220)

_winUISearchHwndCache = {}
_CACHE_TTL_POSITIVE = 5.0
_CACHE_TTL_NEGATIVE = 3.0

_gestureSeq = 0
_pendingRetryId = 0
_pendingGestureSeq = -1
_pendingObjRef = None
_pendingObjFallback = None
_pendingRootHwnd = None
_pendingIsRunDialogFn = None

_MISSING = object()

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

_TEXT_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "STATICTEXT", None),
        getattr(controlTypes.Role, "LABEL", None),
        getattr(controlTypes.Role, "TEXT", None),
    )
    if r is not None
)


def clearCache():
    """Clears cached WinUI 3 Search window detection results."""
    _winUISearchHwndCache.clear()


def cancelPendingAnnouncement():
    """Cancels any pending deferred announcement for a placeholder search result."""
    global _pendingRetryId, _pendingGestureSeq, _pendingObjRef, _pendingObjFallback
    global _pendingRootHwnd, _pendingIsRunDialogFn
    _pendingRetryId = 0
    _pendingGestureSeq = -1
    _pendingObjRef = None
    _pendingObjFallback = None
    _pendingRootHwnd = None
    _pendingIsRunDialogFn = None


def hasPendingPlaceholder():
    """Fast O(1) check indicating whether a placeholder resolution retry is active."""
    return _pendingRetryId != 0


def onGesture():
    """Records a new user input gesture and invalidates any stale pending retry."""
    global _gestureSeq
    _gestureSeq += 1
    if _pendingRetryId != 0:
        cancelPendingAnnouncement()


def onFocusChanged(obj):
    """Cancels any pending placeholder retry if focus moves outside WinUI 3 Search."""
    if _pendingRetryId == 0:
        return
    if not obj or not isShellHostApp(obj):
        cancelPendingAnnouncement()
        return
    rootHwnd = _getRootHwnd(obj)
    if _pendingRootHwnd and rootHwnd and rootHwnd != _pendingRootHwnd:
        cancelPendingAnnouncement()
        return
    role = getattr(obj, "role", None)
    if role not in (
        getattr(controlTypes.Role, "EDITABLETEXT", None),
        getattr(controlTypes.Role, "LISTITEM", None),
        getattr(controlTypes.Role, "LIST", None),
    ):
        cancelPendingAnnouncement()


def resetState():
    """Resets module cache and pending state (used on terminate and in tests)."""
    global _gestureSeq
    _gestureSeq = 0
    cancelPendingAnnouncement()
    clearCache()


def _getAppNameLower(obj):
    if not obj:
        return ""
    try:
        appModule = getattr(obj, "appModule", None)
        return (getattr(appModule, "appName", None) or "").lower()
    except Exception:
        return ""


def isShellHostApp(obj):
    """Returns True only for ShellHost / ShellExperienceHost processes."""
    return _getAppNameLower(obj) in SHELLHOST_APP_NAMES


def _getRootHwnd(obj):
    if not obj:
        return None
    try:
        hwnd = getattr(obj, "windowHandle", None)
        if not hwnd:
            return None
        if winUser and hasattr(winUser, "getAncestor"):
            rootHwnd = winUser.getAncestor(hwnd, getattr(winUser, "GA_ROOT", 2))
            return rootHwnd or hwnd
        return hwnd
    except Exception:
        return None


def _getWindowClassName(obj):
    if not obj:
        return ""
    try:
        return (getattr(obj, "windowClassName", None) or "").strip().lower()
    except Exception:
        return ""


def _getUIAFrameworkId(obj):
    if not obj:
        return ""
    try:
        elem = getattr(obj, "UIAElement", None)
        if elem is not None:
            fw = getattr(elem, "CurrentFrameworkId", None) or getattr(elem, "CachedFrameworkId", None)
            if fw:
                return str(fw).strip().upper()
    except Exception:
        pass
    try:
        fw = getattr(obj, "UIAFrameworkId", None) or getattr(obj, "frameworkID", None)
        if fw:
            return str(fw).strip().upper()
    except Exception:
        pass
    return ""


def _getFreshUIAName(obj):
    """
    Attempts to read the uncached UIA CurrentName to avoid stale ViewModel
    placeholder strings cached during an event cycle.
    Falls back to obj.name.
    """
    if not obj:
        return ""
    try:
        elem = getattr(obj, "UIAElement", None)
        if elem is not None:
            currentName = getattr(elem, "CurrentName", None)
            if currentName is not None:
                return str(currentName)
    except Exception:
        pass
    try:
        return getattr(obj, "name", "") or ""
    except Exception:
        return ""


def _iterChildrenLimited(curr, limit=10):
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


def _isRunDialogText(text):
    if not text or not isinstance(text, str):
        return False
    lower = text.strip().lower()
    return any(ident in lower for ident in RUN_DIALOG_IDENTIFIERS)


def _isRunDialog(obj, focus=None, isRunDialogFn=None):
    target = focus or obj
    if not target:
        return False
    if isRunDialogFn is not None:
        try:
            if isRunDialogFn(target):
                return True
        except Exception:
            pass
    try:
        hwnd = _getRootHwnd(target)
        if hwnd and winUser and hasattr(winUser, "getWindowText"):
            if _isRunDialogText(winUser.getWindowText(hwnd)):
                return True
    except Exception:
        pass
    try:
        if _isRunDialogText(getattr(target, "name", "") or ""):
            return True
    except Exception:
        pass
    try:
        uiaCls = getattr(NVDAObjects.UIA, "UIA", ())
        if isinstance(target, uiaCls) or hasattr(target, "UIAAutomationId"):
            if _isRunDialogText(getattr(target, "UIAAutomationId", "") or ""):
                return True
    except Exception:
        pass
    return False


def isPlaceholderItemName(text):
    """
    Returns True if `text` is the raw WinUI 3 Search ViewModel placeholder string
    (e.g. 'RunUX.Palettes.ViewModels.PaletteItemViewModel').
    """
    if not text or not isinstance(text, str):
        return False
    lower = text.strip().lower()
    if not lower:
        return False
    if any(marker in lower for marker in PLACEHOLDER_EXACT_MARKERS):
        return True
    if lower.startswith("runux.") and "viewmodel" in lower:
        return True
    return False


def isSuppressedNotificationText(text):
    """Returns True if `text` is the repetitive 'Expanded' announcement."""
    if not text or not isinstance(text, str):
        return False
    return text.strip().lower() in SUPPRESSED_NOTIFICATIONS


def _hasSearchEditClassMarker(obj):
    try:
        for cls in type(obj).__mro__:
            clsName = (getattr(cls, "__name__", "") or "").lower()
            if any(marker in clsName for marker in SEARCH_EDIT_CLASS_MARKERS):
                return True
    except Exception:
        pass
    return False


def isWinUISearchEditBox(obj, isRunDialogFn=None):
    """
    Returns True if `obj` is the edit box of the new WinUI 3 Windows 11 Search
    (hosted in ShellHost.exe).
    """
    if not obj or not isShellHostApp(obj):
        return False
    try:
        if getattr(obj, "role", None) != controlTypes.Role.EDITABLETEXT:
            return False
    except Exception:
        return False

    if _isRunDialog(obj, isRunDialogFn=isRunDialogFn):
        return False

    # Strongest match: exact NVDA dynamic class marker from WinUI 3 Search
    if _hasSearchEditClassMarker(obj):
        return True

    # Secondary match: XAML editable text named "Search" inside InputSiteWindowClass
    winClass = _getWindowClassName(obj)
    if winClass and winClass != INPUT_SITE_WINDOW_CLASS:
        return False

    fw = _getUIAFrameworkId(obj)
    if fw and fw != "XAML":
        return False

    try:
        name = (getattr(obj, "name", "") or "").strip().lower()
    except Exception:
        name = ""

    return name == "search"


def _findSearchEditInShallowTree(root, maxDepth=3, maxNodes=24, maxChildren=12, isRunDialogFn=None):
    """Shallow BFS looking for a WinUI 3 Search edit box without descending into lists."""
    if not root:
        return False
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

        if isWinUISearchEditBox(curr, isRunDialogFn=isRunDialogFn):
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


def isWinUISearchWindow(obj, isRunDialogFn=None):
    """
    Determines whether `obj` belongs to the new WinUI 3 Windows 11 Search window.
    Strictly excludes old Windows Search, the modern Run dialog, and other
    ShellHost windows (Quick Settings, Notification Center, Share).
    """
    if not obj:
        return False

    appName = _getAppNameLower(obj)
    if appName not in SHELLHOST_APP_NAMES:
        return False

    if _isRunDialog(obj, isRunDialogFn=isRunDialogFn):
        return False

    if isWinUISearchEditBox(obj, isRunDialogFn=isRunDialogFn):
        return True

    rootHwnd = _getRootHwnd(obj)
    cacheKey = (appName, rootHwnd) if rootHwnd else None
    now = time.time()

    if cacheKey is not None:
        cached = _winUISearchHwndCache.get(cacheKey)
        if cached is not None:
            cachedResult, cachedTime = cached
            ttl = _CACHE_TTL_POSITIVE if cachedResult else _CACHE_TTL_NEGATIVE
            if (now - cachedTime) < ttl:
                return cachedResult

    # Check focused object first — cheapest path when typing/arrowing from Search edit box
    try:
        focus = api.getFocusObject()
        if focus and isShellHostApp(focus):
            focusRoot = _getRootHwnd(focus)
            if (not rootHwnd or not focusRoot or focusRoot == rootHwnd) and isWinUISearchEditBox(
                focus, isRunDialogFn=isRunDialogFn
            ):
                if cacheKey is not None:
                    _winUISearchHwndCache[cacheKey] = (True, now)
                return True
    except Exception:
        pass

    # Walk up within the same ShellHost window
    topAncestor = obj
    curr = obj
    visited = set()
    for _ in range(12):
        if not curr or id(curr) in visited:
            break
        if curr is not obj:
            if not isShellHostApp(curr):
                break
            if rootHwnd:
                currRoot = _getRootHwnd(curr)
                if currRoot and currRoot != rootHwnd:
                    break
        visited.add(id(curr))
        if _isRunDialog(curr, isRunDialogFn=isRunDialogFn):
            if cacheKey is not None:
                _winUISearchHwndCache[cacheKey] = (False, now)
            return False
        if isWinUISearchEditBox(curr, isRunDialogFn=isRunDialogFn):
            if cacheKey is not None:
                _winUISearchHwndCache[cacheKey] = (True, now)
            return True
        topAncestor = curr
        try:
            curr = getattr(curr, "parent", None)
        except Exception:
            break

    # Shallow check from the top ancestor of this window
    found = False
    if topAncestor is not None:
        found = _findSearchEditInShallowTree(
            topAncestor, maxDepth=3, maxNodes=24, maxChildren=12, isRunDialogFn=isRunDialogFn
        )

    if cacheKey is not None:
        _winUISearchHwndCache[cacheKey] = (found, now)
    return found


def isWinUISearchResultItem(obj, isRunDialogFn=None):
    """
    Returns True if `obj` is a search result list item inside the new WinUI 3
    Windows 11 Search results list.
    """
    if not obj or not isShellHostApp(obj):
        return False
    try:
        if getattr(obj, "role", None) != controlTypes.Role.LISTITEM:
            return False
    except Exception:
        return False

    name = _getFreshUIAName(obj)
    if isPlaceholderItemName(name):
        return not _isRunDialog(obj, isRunDialogFn=isRunDialogFn)

    winClass = _getWindowClassName(obj)
    if winClass and winClass != INPUT_SITE_WINDOW_CLASS:
        return False

    fw = _getUIAFrameworkId(obj)
    if fw and fw != "XAML":
        return False

    try:
        parent = getattr(obj, "parent", None)
        if parent is not None:
            parentRole = getattr(parent, "role", None)
            if parentRole not in (None, controlTypes.Role.LIST):
                return False
    except Exception:
        pass

    if _isRunDialog(obj, isRunDialogFn=isRunDialogFn):
        return False

    if SEARCH_RESULT_BULLET in name:
        return True

    return isWinUISearchWindow(obj, isRunDialogFn=isRunDialogFn)


def _isUsableItemText(text):
    if not text or not isinstance(text, str):
        return False
    cleaned = text.strip()
    if not cleaned:
        return False
    if isPlaceholderItemName(cleaned):
        return False
    if cleaned.lower() in SUPPRESSED_NOTIFICATIONS:
        return False
    return True


def resolveRealItemName(obj, maxDepth=4, maxNodes=20, maxChildren=10):
    """
    Attempts to resolve the real human-readable display name for a WinUI 3 Search
    result item whose cached name was the RunUX ViewModel placeholder.

    1. Re-queries fresh uncached UIA CurrentName first (O(1), no tree walk).
    2. Falls back to a small bounded BFS over the item's child text elements.
    """
    if not obj:
        return None

    fresh = _getFreshUIAName(obj)
    if _isUsableItemText(fresh):
        return fresh.strip()

    # Bounded BFS collecting meaningful text labels inside the ListViewItem
    parts = []
    seenTexts = set()
    queue = deque([(obj, 0)])
    visited = set()
    nodesChecked = 0

    while queue and nodesChecked < maxNodes:
        curr, depth = queue.popleft()
        currId = id(curr)
        if currId in visited:
            continue
        visited.add(currId)
        nodesChecked += 1

        if curr is not obj:
            try:
                role = getattr(curr, "role", None)
            except Exception:
                role = None

            if role in _TEXT_ROLES:
                text = _getFreshUIAName(curr)
                if _isUsableItemText(text):
                    cleaned = text.strip()
                    key = cleaned.lower()
                    if key not in seenTexts:
                        seenTexts.add(key)
                        parts.append(cleaned)
                continue

        if depth < maxDepth:
            children = list(_iterChildrenLimited(curr, limit=maxChildren))
            if children:
                for child in children:
                    queue.append((child, depth + 1))
            elif curr is not obj:
                # Leaf child with no explicit text role may still carry a readable name
                text = _getFreshUIAName(curr)
                if _isUsableItemText(text):
                    cleaned = text.strip()
                    key = cleaned.lower()
                    if key not in seenTexts:
                        seenTexts.add(key)
                        parts.append(cleaned)

    if parts:
        return ", ".join(parts)
    return None


def formatPositionInfo(obj):
    """Formats an object's positionInfo as 'X of Y' to match NVDA's announcement."""
    if not obj:
        return None
    try:
        pos = getattr(obj, "positionInfo", None)
        if not pos or not isinstance(pos, dict):
            return None
        idx = pos.get("indexInGroup")
        total = pos.get("similarItemsInGroup")
        if idx is not None and total:
            return f"{idx} of {total}"
    except Exception:
        pass
    return None


def _announceResolvedItem(realName, posText=None):
    """Speaks the resolved item name and positionInfo via NVDA speech/braille."""
    parts = [realName]
    if posText:
        parts.append(posText)

    spoken = False
    try:
        import speech
        if hasattr(speech, "speak"):
            speech.speak(parts)
            spoken = True
    except Exception:
        pass

    try:
        import braille
        handler = getattr(braille, "handler", None)
        if handler and hasattr(handler, "message"):
            handler.message("  ".join(parts))
    except Exception:
        pass

    if not spoken:
        try:
            import ui
            ui.message("  ".join(parts))
        except Exception:
            pass


def _isSelectedState(obj):
    stateEnum = getattr(controlTypes, "State", None)
    selectedFlag = getattr(stateEnum, "SELECTED", None) if stateEnum is not None else None
    if selectedFlag is None:
        return False
    try:
        states = getattr(obj, "states", None)
        return bool(states and selectedFlag in states)
    except Exception:
        return False


def _getPendingObj():
    if _pendingObjRef is not None:
        try:
            return _pendingObjRef()
        except Exception:
            return None
    return _pendingObjFallback


def _findCandidateFromContainer(origObj):
    """
    If the original ListViewItem was recycled/replaced during async XAML binding,
    checks the parent list (or focused search box's controllerFor list) for the
    currently selected item (or first item).
    """
    containers = []
    if origObj is not None:
        try:
            parent = getattr(origObj, "parent", None)
            if parent is not None and getattr(parent, "role", None) == controlTypes.Role.LIST:
                containers.append(parent)
        except Exception:
            pass

    if not containers:
        try:
            focus = api.getFocusObject()
            if focus and isWinUISearchEditBox(focus):
                ctrlFor = getattr(focus, "controllerFor", None) or ()
                for ctrl in list(ctrlFor)[:3]:
                    if getattr(ctrl, "role", None) == controlTypes.Role.LIST:
                        containers.append(ctrl)
        except Exception:
            pass

    listItemRole = getattr(controlTypes.Role, "LISTITEM", None)
    for container in containers:
        firstItem = None
        for child in _iterChildrenLimited(container, limit=6):
            if listItemRole is not None and getattr(child, "role", None) != listItemRole:
                continue
            if firstItem is None:
                firstItem = child
            if _isSelectedState(child):
                return child
        if firstItem is not None:
            return firstItem
    return None


def _retryPendingSelection(retryId, gestureSeq, attemptIndex):
    """Deferred callback attempting to resolve a placeholder item's real name."""
    global _pendingRetryId
    if retryId != _pendingRetryId or gestureSeq != _gestureSeq:
        return

    try:
        focus = api.getFocusObject()
        if not focus or not isShellHostApp(focus):
            cancelPendingAnnouncement()
            return
        if _pendingRootHwnd:
            focusRoot = _getRootHwnd(focus)
            if focusRoot and focusRoot != _pendingRootHwnd:
                cancelPendingAnnouncement()
                return
    except Exception:
        cancelPendingAnnouncement()
        return

    origObj = _getPendingObj()
    targetObj = origObj
    realName = resolveRealItemName(origObj) if origObj is not None else None

    if not realName:
        candidate = _findCandidateFromContainer(origObj)
        if candidate is not None and candidate is not origObj:
            realName = resolveRealItemName(candidate)
            if realName:
                targetObj = candidate

    if realName:
        posText = formatPositionInfo(targetObj) or formatPositionInfo(origObj)
        cancelPendingAnnouncement()
        log.debug(f"win11_access: Resolved WinUI 3 Search placeholder to {realName!r} ({posText!r})")
        _announceResolvedItem(realName, posText)
        return

    nextAttempt = attemptIndex + 1
    if nextAttempt < len(_RETRY_DELAYS_MS):
        try:
            core.callLater(_RETRY_DELAYS_MS[nextAttempt], _retryPendingSelection, retryId, gestureSeq, nextAttempt)
        except Exception:
            cancelPendingAnnouncement()
    else:
        log.debug("win11_access: Exhausted retries resolving WinUI 3 Search placeholder")
        cancelPendingAnnouncement()


def _schedulePendingRetry(obj, isRunDialogFn=None):
    global _pendingRetryId, _pendingGestureSeq, _pendingObjRef, _pendingObjFallback
    global _pendingRootHwnd, _pendingIsRunDialogFn

    # Use a monotonic non-zero retry id so concurrent/stale timers always self-cancel
    newId = (time.monotonic_ns() or 1)
    if newId == _pendingRetryId:
        newId += 1

    _pendingRetryId = newId
    _pendingGestureSeq = _gestureSeq
    _pendingRootHwnd = _getRootHwnd(obj)
    _pendingIsRunDialogFn = isRunDialogFn

    try:
        _pendingObjRef = weakref.ref(obj)
        _pendingObjFallback = None
    except TypeError:
        _pendingObjRef = None
        _pendingObjFallback = obj

    try:
        core.callLater(_RETRY_DELAYS_MS[0], _retryPendingSelection, newId, _pendingGestureSeq, 0)
    except Exception as e:
        log.error(f"win11_access: Failed to schedule WinUI 3 Search retry: {e}")
        cancelPendingAnnouncement()


def shouldSuppressNotification(obj, text, isRunDialogFn=None):
    """
    Returns True if an incoming UIA_notification inside ShellHost should be
    suppressed for the new WinUI 3 Windows 11 Search:
    - 'Expanded' emitted after selecting a document result (e.g. PDF, DOCX)
    - Raw RunUX PaletteItemViewModel placeholder text
    """
    if not text or not isinstance(text, str):
        return False
    cleaned = text.strip()
    if not cleaned:
        return False

    isExpanded = isSuppressedNotificationText(cleaned)
    isPlaceholder = not isExpanded and isPlaceholderItemName(cleaned)
    if not isExpanded and not isPlaceholder:
        return False

    if obj is not None and not isShellHostApp(obj):
        return False

    if isPlaceholder:
        return not _isRunDialog(obj, isRunDialogFn=isRunDialogFn)

    # isExpanded == True: only suppress when focus is inside WinUI 3 Search
    # (on the Search edit box or a search result list item) and not in Run Dialog
    try:
        focus = api.getFocusObject()
    except Exception:
        return False

    if not focus or not isShellHostApp(focus):
        return False

    if _isRunDialog(obj, focus=focus, isRunDialogFn=isRunDialogFn):
        return False

    focusRoot = _getRootHwnd(focus)
    objRoot = _getRootHwnd(obj)
    if focusRoot and objRoot and focusRoot != objRoot:
        return False

    if isWinUISearchEditBox(focus, isRunDialogFn=isRunDialogFn):
        return True

    if isWinUISearchResultItem(focus, isRunDialogFn=isRunDialogFn):
        return True

    return False


def shouldSuppressLiveRegionChange(obj, text, isRunDialogFn=None):
    """
    Returns True if an incoming liveRegionChange inside ShellHost should be
    suppressed for the new WinUI 3 Windows 11 Search.
    """
    return shouldSuppressNotification(obj, text, isRunDialogFn=isRunDialogFn)


def handleElementSelected(obj, nextHandler=None, isRunDialogFn=None):
    """
    Intercepts UIA_elementSelected / selection / gainFocus on a WinUI 3 Search
    result item whose name is still the raw ViewModel placeholder
    ('RunUX.Palettes.ViewModels.PaletteItemViewModel').

    Returns True if handled (caller must NOT call nextHandler), or False to let
    NVDA proceed normally.
    """
    if not obj or not isShellHostApp(obj):
        return False

    try:
        if getattr(obj, "role", None) != controlTypes.Role.LISTITEM:
            return False
    except Exception:
        return False

    # Check NVDA's cached obj.name first so we catch stale ViewModel placeholders
    # even when uncached UIAElement.CurrentName has already updated.
    try:
        cachedName = getattr(obj, "name", "") or ""
    except Exception:
        cachedName = ""

    if not isPlaceholderItemName(cachedName):
        # A real item was selected — cancel any stale pending placeholder retry
        if _pendingRetryId != 0:
            cancelPendingAnnouncement()
        return False

    if _isRunDialog(obj, isRunDialogFn=isRunDialogFn):
        return False

    # Try immediate resolution (fresh CurrentName already checked above; now child walk)
    realName = resolveRealItemName(obj)
    if realName:
        posText = formatPositionInfo(obj)
        cancelPendingAnnouncement()
        log.debug(f"win11_access: Immediately resolved WinUI 3 Search placeholder to {realName!r} ({posText!r})")
        _announceResolvedItem(realName, posText)
        return True

    # Still placeholder — suppress the raw ViewModel name and retry briefly
    log.debug("win11_access: Suppressed placeholder RunUX item name; scheduling resolution retry")
    _schedulePendingRetry(obj, isRunDialogFn=isRunDialogFn)
    return True


def handleNameChange(obj):
    """
    Fast path when a pending placeholder retry is active and XAML updates the
    item's name via UIA nameChange: resolves and speaks immediately without
    waiting for the next timer tick.
    """
    if _pendingRetryId == 0 or not obj:
        return False
    if not isShellHostApp(obj):
        return False

    origObj = _getPendingObj()
    isSameObj = obj is origObj
    if not isSameObj:
        rootHwnd = _getRootHwnd(obj)
        if not (_pendingRootHwnd and rootHwnd and rootHwnd == _pendingRootHwnd):
            return False
        try:
            if getattr(obj, "role", None) != controlTypes.Role.LISTITEM:
                return False
        except Exception:
            return False
        if not _isSelectedState(obj):
            return False

    fresh = _getFreshUIAName(obj)
    if not _isUsableItemText(fresh):
        return False

    realName = fresh.strip()
    posText = formatPositionInfo(obj) or formatPositionInfo(origObj)
    cancelPendingAnnouncement()
    log.debug(f"win11_access: Resolved WinUI 3 Search placeholder via nameChange to {realName!r} ({posText!r})")
    _announceResolvedItem(realName, posText)
    return True
