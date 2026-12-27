# -*- coding: UTF-8 -*-
# systemsettings.py
# NVDA App Module for Windows 11 Settings (SystemSettings.exe)
# Part of win11_access add-on.
# Author: Bibek Sharma Dhakal
#
# Enhancements for Windows 11 Settings:
# 1. Apps -> Installed apps: Announces the number of apps found (e.g. "137 apps found")
#    when focusing the drive filter combo box.
# 2. Apps -> Installed apps: Announces the application size (e.g. "350 MB") when
#    navigating the installed applications list.
# 3. System -> Clipboard: Announces the descriptive text above the "Clipboard history"
#    toggle switch when focusing the toggle switch.
# 4. System -> Bluetooth & devices: Announces the status/descriptive text above the
#    "Bluetooth" toggle switch when focusing the toggle switch.
# 5. Windows Update: Announces the update name/text above the "Download and install" link
#    when an optional or feature update is available and the link receives focus.
# 6. Accessibility -> Narrator: Announces the descriptive text above the
#    "Keyboard shortcut for Narrator" toggle switch when it receives focus.
# 7. Accessibility -> Keyboard: Announces the descriptive text above the
#    "On-screen keyboard" toggle switch when it receives focus.

import re
import time
import controlTypes
import ui
from logHandler import log
import NVDAObjects.UIA
import appModuleHandler

try:
    from nvdaBuiltin.appModules.systemsettings import AppModule as BuiltInAppModule
except ImportError:
    BuiltInAppModule = appModuleHandler.AppModule

# Regex pattern to match "X apps found" (supporting various localized variants)
APPS_FOUND_PATTERN = re.compile(
    r"\b(\d+\s+(?:apps?|applications?|Programme?|éléments?|elementos|aplicaciones|applicazioni)\s*(?:found|trouvés?|trouvées?|gefunden|encontrados?|encontradas?|trovati|trovate)?)\b",
    re.IGNORECASE,
)

# Regex pattern for standalone app storage size strings (e.g. "350 MB", "1.25 GB", "45 KB", "100 bytes")
SIZE_REGEX = re.compile(
    r"^\s*(\d+(?:[\.,]\d+)?\s*(?:bytes?|byte|B|KB|MB|GB|TB|PB|Ko|Mo|Go|To|КБ|МБ|ГБ|ТБ))\s*$",
    re.IGNORECASE,
)

# Regex pattern for size embedded within other text (e.g. "Size: 350 MB")
EMBEDDED_SIZE_REGEX = re.compile(
    r"\b(\d+(?:[\.,]\d+)?\s*(?:bytes?|byte|KB|MB|GB|TB|PB|Ko|Mo|Go|To|КБ|МБ|ГБ|ТБ))\b",
    re.IGNORECASE,
)

# Regex pattern for standalone numeric or duration labels (e.g. "30 mins")
DURATION_OR_NUMBER_REGEX = re.compile(
    r"^\s*\d+(?:\s*(?:mins?|minutes?|hrs?|hours?|secs?|seconds?))?\s*$",
    re.IGNORECASE,
)

TEXT_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "STATICTEXT", None),
        getattr(controlTypes.Role, "LABEL", None),
        getattr(controlTypes.Role, "TEXT", None),
    )
    if r is not None
)

TOGGLE_ROLES = tuple(
    r for r in (
        getattr(controlTypes.Role, "TOGGLEBUTTON", None),
        getattr(controlTypes.Role, "SWITCH", None),
        getattr(controlTypes.Role, "CHECKBOX", None),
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


def isSettingsApp(obj):
    """Checks whether the object belongs to Windows Settings (SystemSettings.exe)."""
    if not obj:
        return False
    try:
        appModule = getattr(obj, "appModule", None)
        appName = (getattr(appModule, "appName", None) or "").lower()
        if appName == "systemsettings":
            return True
        # If in an app module, the object belongs to this app
        return True
    except Exception:
        return True


def isDriveFilterComboBox(obj):
    """
    Checks whether the object is the drive filter combo box in Installed apps.
    Usually named "Filter by drive", "All drives", "Drive", or has automation ID
    containing "drive" or "filter".
    """
    try:
        if getattr(obj, "role", None) != controlTypes.Role.COMBOBOX:
            return False

        name = (getattr(obj, "name", "") or "").lower()
        autoId = ""
        if isinstance(obj, getattr(NVDAObjects.UIA, "UIA", tuple())):
            try:
                autoId = (getattr(obj, "UIAAutomationId", "") or "").lower()
            except Exception:
                autoId = ""

        if any(k in name for k in ("drive", "drives", "all drives")):
            return True
        if any(k in autoId for k in ("drive", "filterbydrive", "drivefilter")):
            return True
        if "filter" in name and "sort" not in name:
            return True
    except Exception:
        pass

    return False


def findAppsFoundText(obj):
    """
    Locates the "X apps found" text element located near the drive filter combo box.
    Inspects previous siblings, parent siblings, and nearby containers.
    """
    # 1. Check previous element directly
    try:
        prev = getattr(obj, "previous", None)
        if prev:
            pname = getattr(prev, "name", "") or ""
            m = APPS_FOUND_PATTERN.search(pname)
            if m:
                return m.group(1).strip()
    except Exception:
        pass

    # 2. Check siblings in the same container
    try:
        parent = getattr(obj, "parent", None)
        if parent:
            for sibling in getattr(parent, "children", []) or []:
                if sibling != obj:
                    sname = getattr(sibling, "name", "") or ""
                    m = APPS_FOUND_PATTERN.search(sname)
                    if m:
                        return m.group(1).strip()

            # 3. Check previous container (the header row above filter controls)
            prevParent = getattr(parent, "previous", None)
            if prevParent:
                ppname = getattr(prevParent, "name", "") or ""
                m = APPS_FOUND_PATTERN.search(ppname)
                if m:
                    return m.group(1).strip()
                for child in getattr(prevParent, "children", []) or []:
                    cname = getattr(child, "name", "") or ""
                    m = APPS_FOUND_PATTERN.search(cname)
                    if m:
                        return m.group(1).strip()

            # 4. Check grandparent level siblings/children
            grandParent = getattr(parent, "parent", None)
            if grandParent:
                for uncle in getattr(grandParent, "children", []) or []:
                    if uncle != parent:
                        uname = getattr(uncle, "name", "") or ""
                        m = APPS_FOUND_PATTERN.search(uname)
                        if m:
                            return m.group(1).strip()
                        for child in getattr(uncle, "children", []) or []:
                            cname = getattr(child, "name", "") or ""
                            m = APPS_FOUND_PATTERN.search(cname)
                            if m:
                                return m.group(1).strip()
    except Exception:
        pass

    return None


def extractAppSize(obj):
    """
    Extracts the application size (e.g. "350 MB", "1.25 GB") from an installed app list item.
    Inspects descendants via breadth-first search as well as firstChild/next navigation.
    """
    if not obj:
        return None

    # Strategy 1: Breadth-first search of children and grandchildren up to depth 3
    queue = [(obj, 0)]
    visited = set()
    while queue:
        curr, depth = queue.pop(0)
        currId = id(curr)
        if currId in visited:
            continue
        visited.add(currId)

        if depth > 0:
            for attr in ("name", "value", "description", "displayText"):
                try:
                    val = getattr(curr, attr, "") or ""
                    if isinstance(val, str) and val.strip():
                        valClean = val.strip()
                        m = SIZE_REGEX.match(valClean)
                        if m:
                            return m.group(1).strip()
                        m = EMBEDDED_SIZE_REGEX.search(valClean)
                        if m:
                            return m.group(1).strip()
                except Exception:
                    pass

        if depth < 3:
            try:
                for child in getattr(curr, "children", []) or []:
                    queue.append((child, depth + 1))
            except Exception:
                pass

    # Strategy 2: Walk firstChild and next siblings
    try:
        curr = getattr(obj, "firstChild", None)
        count = 0
        while curr and count < 25:
            for attr in ("name", "value", "description", "displayText"):
                try:
                    val = getattr(curr, attr, "") or ""
                    if isinstance(val, str) and val.strip():
                        valClean = val.strip()
                        m = SIZE_REGEX.match(valClean) or EMBEDDED_SIZE_REGEX.search(valClean)
                        if m:
                            return m.group(1).strip()
                except Exception:
                    pass

            # Also check child of this column/cell
            try:
                cellChild = getattr(curr, "firstChild", None)
                if cellChild:
                    for attr in ("name", "value", "description", "displayText"):
                        val = getattr(cellChild, attr, "") or ""
                        if isinstance(val, str) and val.strip():
                            valClean = val.strip()
                            m = SIZE_REGEX.match(valClean) or EMBEDDED_SIZE_REGEX.search(valClean)
                            if m:
                                return m.group(1).strip()
            except Exception:
                pass

            curr = getattr(curr, "next", None)
            count += 1
    except Exception:
        pass

    return None


class InstalledAppItemOverlay(NVDAObjects.UIA.UIA):
    """
    Overlay class for installed app items in Windows 11 Settings.
    Appends the application size to the object's name so NVDA speaks and brailles
    it automatically while navigating the list.
    """

    _appSize = None

    def _get_name(self):
        try:
            baseName = super()._get_name() or ""
        except Exception:
            baseName = getattr(self, "_name", "") or ""

        try:
            if self._appSize is None:
                self._appSize = extractAppSize(self) or ""
            if self._appSize and self._appSize not in baseName:
                return f"{baseName}, {self._appSize}"
        except Exception:
            pass

        return baseName

    def _get_description(self):
        try:
            baseDesc = super()._get_description() or ""
        except Exception:
            baseDesc = getattr(self, "_description", "") or ""

        try:
            if self._appSize is None:
                self._appSize = extractAppSize(self) or ""
            baseName = getattr(self, "name", "") or ""
            if self._appSize and self._appSize not in baseDesc and self._appSize not in baseName:
                if baseDesc:
                    return f"{baseDesc}, {self._appSize}"
                return self._appSize
        except Exception:
            pass

        return baseDesc


def isInstalledAppListItem(obj):
    """
    Checks whether the object represents an item in the Windows 11 installed apps list.
    Safely uses valid NVDA controlTypes.Role enum values.
    """
    try:
        role = getattr(obj, "role", None)
        validRoles = (
            controlTypes.Role.LISTITEM,
            controlTypes.Role.DATAITEM,
            getattr(controlTypes.Role, "TABLEROW", None),
        )
        if role not in validRoles:
            return False

        # Check parent/ancestor
        parent = getattr(obj, "parent", None)
        if parent:
            parentRole = getattr(parent, "role", None)
            parentAutoId = ""
            if isinstance(parent, getattr(NVDAObjects.UIA, "UIA", tuple())):
                try:
                    parentAutoId = (getattr(parent, "UIAAutomationId", "") or "").lower()
                except Exception:
                    parentAutoId = ""

            validParentRoles = (
                controlTypes.Role.LIST,
                controlTypes.Role.TABLE,
                controlTypes.Role.DATAGRID,
                getattr(controlTypes.Role, "TABLEBODY", None),
            )
            if parentRole in validParentRoles:
                if not parentAutoId or any(k in parentAutoId for k in ("app", "install", "features", "list")):
                    return True

        # If size can be extracted, it is definitely an installed app item
        if extractAppSize(obj):
            return True

    except Exception:
        pass

    return False


def _getAutomationIdLower(obj):
    """Safely extracts the lowercase UIA AutomationId from an object."""
    try:
        if isinstance(obj, getattr(NVDAObjects.UIA, "UIA", tuple())) or hasattr(obj, "UIAAutomationId"):
            return (getattr(obj, "UIAAutomationId", "") or "").strip().lower()
    except Exception:
        pass
    return ""


def isClipboardHistoryToggle(obj):
    """
    Checks whether the object is the "Clipboard history" toggle switch in
    Windows 11 Settings -> System -> Clipboard.
    """
    if not obj:
        return False
    try:
        role = getattr(obj, "role", None)
        if role not in TOGGLE_ROLES:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name == "clipboard history":
            return True
        if (
            "clipboard" in autoId
            and "history" in autoId
            and not any(excluded in autoId for excluded in ("clear", "sync", "across"))
        ):
            return True
    except Exception:
        pass

    return False


def isBluetoothToggle(obj):
    """
    Checks whether the object is the "Bluetooth" toggle switch in
    Windows 11 Settings -> Bluetooth & devices.
    """
    if not obj:
        return False
    try:
        role = getattr(obj, "role", None)
        if role not in TOGGLE_ROLES:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name == "bluetooth":
            return True
        if (
            "bluetooth" in autoId
            and any(k in autoId for k in ("toggle", "switch", "enable"))
            and not any(excluded in autoId for excluded in ("swift", "pair", "airplane"))
        ):
            return True
    except Exception:
        pass

    return False


def isDownloadAndInstallLink(obj):
    """
    Checks whether the object is the "Download and install" link/button in
    Windows 11 Settings -> Windows Update.
    """
    if not obj:
        return False
    try:
        role = getattr(obj, "role", None)
        linkRoles = tuple(
            r for r in (
                getattr(controlTypes.Role, "LINK", None),
                getattr(controlTypes.Role, "BUTTON", None),
            )
            if r is not None
        )
        if role not in linkRoles:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name in ("download and install", "download & install"):
            return True
        if "downloadandinstall" in autoId:
            return True
    except Exception:
        pass

    return False


def isNarratorShortcutToggle(obj):
    """
    Checks whether the object is the "Keyboard shortcut for Narrator" toggle switch
    in Windows 11 Settings -> Accessibility -> Narrator.
    """
    if not obj:
        return False
    try:
        role = getattr(obj, "role", None)
        if role not in TOGGLE_ROLES:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name == "keyboard shortcut for narrator":
            return True
        if "narrator" in autoId and "shortcut" in autoId:
            return True
    except Exception:
        pass

    return False


def isOnScreenKeyboardToggle(obj):
    """
    Checks whether the object is the "On-screen keyboard" toggle switch
    in Windows 11 Settings -> Accessibility -> Keyboard.
    """
    if not obj:
        return False
    try:
        role = getattr(obj, "role", None)
        if role not in TOGGLE_ROLES:
            return False

        name = (getattr(obj, "name", "") or "").strip().lower()
        autoId = _getAutomationIdLower(obj)

        if name in ("on-screen keyboard", "on screen keyboard"):
            return True
        if "onscreenkeyboard" in autoId or "on_screen_keyboard" in autoId:
            return True
    except Exception:
        pass

    return False


def isControlWithContextTextAbove(obj):
    """Checks whether obj is a Settings control whose preceding description text should be spoken."""
    return (
        isClipboardHistoryToggle(obj)
        or isBluetoothToggle(obj)
        or isDownloadAndInstallLink(obj)
        or isNarratorShortcutToggle(obj)
        or isOnScreenKeyboardToggle(obj)
    )


def _getElementText(el):
    """Extracts the first non-empty text value from a UI element."""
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
    """Checks whether el represents a static text / label element."""
    role = getattr(el, "role", None)
    if role in TEXT_ROLES:
        return True
    # Allow minimal mock leaf objects that omit role
    if role is None:
        try:
            if not getattr(el, "children", None) and getattr(el, "firstChild", None) is None:
                return True
        except Exception:
            pass
    return False


def _isSkippableContextText(text, controlName):
    """Returns True if text is empty or simply duplicates the focused control's name."""
    cleaned = (text or "").strip()
    if not cleaned:
        return True
    if controlName and cleaned.lower() == controlName.strip().lower():
        return True
    return False


def _isDescriptiveText(text):
    """Heuristic check for multi-word descriptive text rather than short labels."""
    return len(text.split()) >= 4 or len(text) >= 25


def _getChildrenList(el):
    """Returns children list of el, falling back to firstChild/next traversal."""
    try:
        children = getattr(el, "children", None)
        if children:
            return list(children)
    except Exception:
        pass

    result = []
    try:
        curr = getattr(el, "firstChild", None)
        visited = set()
        while curr and len(result) < 25:
            currId = id(curr)
            if currId in visited:
                break
            visited.add(currId)
            result.append(curr)
            curr = getattr(curr, "next", None)
    except Exception:
        pass
    return result


def _collectPrecedingSiblings(node, maxSiblings=15):
    """
    Returns preceding siblings of node ordered from closest above to farthest above.
    Supports both .previous linked-list navigation and .parent.children indexing.
    """
    siblings = []
    seen = {id(node)}

    try:
        curr = getattr(node, "previous", None)
        count = 0
        while curr and count < maxSiblings:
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
        if parent:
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
    """
    Extracts candidate text strings from a preceding element and its non-interactive
    descendants, ordered from closest to the control upward.
    """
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
    Locates the descriptive static text positioned above a Settings control
    (such as the description above "Clipboard history" or "Bluetooth").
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
                if (
                    level < 2
                    and fallbackCandidate is None
                    and not DURATION_OR_NUMBER_REGEX.match(text)
                ):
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
    App module for Windows Settings (SystemSettings.exe).
    Enhancements for Windows 11 Settings:
    - Automatically announces 'X apps found' when focusing the drive filter combo box.
    - Automatically announces application size while navigating the installed apps list.
    - Announces the descriptive text above "Clipboard history" in System > Clipboard.
    - Announces the status/descriptive text above "Bluetooth" in Bluetooth & devices.
    - Announces the update text above "Download and install" in Windows Update.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._lastAnnouncedAppsFound = None
        self._lastAnnouncedTime = 0.0
        self._lastAnnouncedContextText = None
        self._lastAnnouncedContextTime = 0.0

    def chooseNVDAObjectOverlayClasses(self, obj, clsList):
        """Applies InstalledAppItemOverlay to installed app items."""
        if hasattr(super(), "chooseNVDAObjectOverlayClasses"):
            super().chooseNVDAObjectOverlayClasses(obj, clsList)
        try:
            if isinstance(obj, getattr(NVDAObjects.UIA, "UIA", tuple())):
                if isInstalledAppListItem(obj):
                    clsList.insert(0, InstalledAppItemOverlay)
        except Exception as e:
            log.error(f"win11_access: Error in systemsettings chooseNVDAObjectOverlayClasses: {e}")

    def event_gainFocus(self, obj, nextHandler):
        """
        Handles focus gain in Windows Settings:
        - If focused control is drive filter combo box, announces 'X apps found'.
        - If focused control is an installed app item, ensures app size is announced.
        - If focused control is "Clipboard history", "Bluetooth", or "Download and install",
          announces the descriptive/status text positioned above it.
        """
        if hasattr(super(), "event_gainFocus"):
            super().event_gainFocus(obj, nextHandler)
        else:
            nextHandler()

        try:
            if isDriveFilterComboBox(obj):
                self._lastAnnouncedContextText = None
                appsCountText = findAppsFoundText(obj)
                now = time.time()
                if appsCountText:
                    if appsCountText != self._lastAnnouncedAppsFound or (now - self._lastAnnouncedTime) > 1.0:
                        self._lastAnnouncedAppsFound = appsCountText
                        self._lastAnnouncedTime = now
                        ui.message(appsCountText)
            elif isInstalledAppListItem(obj):
                self._lastAnnouncedContextText = None
                # Fallback announcement: If overlay wasn't applied or name doesn't contain size yet, speak it
                size = extractAppSize(obj)
                if size:
                    baseName = getattr(obj, "name", "") or ""
                    if size not in baseName:
                        ui.message(size)
            elif isControlWithContextTextAbove(obj):
                contextText = findTextAboveControl(obj)
                now = time.time()
                if contextText:
                    objName = (getattr(obj, "name", "") or "").strip()
                    objDesc = (getattr(obj, "description", "") or "").strip()
                    if contextText not in objName and contextText not in objDesc:
                        if (
                            contextText != self._lastAnnouncedContextText
                            or (now - self._lastAnnouncedContextTime) > 1.0
                        ):
                            self._lastAnnouncedContextText = contextText
                            self._lastAnnouncedContextTime = now
                            ui.message(contextText)
                else:
                    self._lastAnnouncedContextText = None
            else:
                self._lastAnnouncedContextText = None
        except Exception as e:
            log.error(f"win11_access: Error in systemsettings event_gainFocus: {e}")


# Module-level convenience functions for backwards compatibility and direct invocation
_moduleInstance = None

def _getModuleInstance():
    global _moduleInstance
    if _moduleInstance is None:
        _moduleInstance = AppModule(0, "systemsettings")
    return _moduleInstance

def chooseNVDAObjectOverlayClasses(obj, clsList):
    _getModuleInstance().chooseNVDAObjectOverlayClasses(obj, clsList)

def handleGainFocus(obj, nextHandler):
    _getModuleInstance().event_gainFocus(obj, nextHandler)
