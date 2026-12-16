"""Récupération du texte à lire dans l'application active.

1. UI Automation (accessibilité Windows) : sélection, suite du document, mot sous le
   pointeur. Ne touche pas au presse-papiers.
2. Repli : Ctrl+C simulé, puis rétablissement du presse-papiers (sélection seule).

À appeler depuis un fil dédié : une application figée peut faire attendre UI Automation.
"""

import ctypes
import logging
import sys
import time
from dataclasses import dataclass

from lecteur.text import MAX_CHARS

log = logging.getLogger("lecteur.capture")

IS_WINDOWS = sys.platform == "win32"


class Mode:
    SELECTION = "selection"            # la sélection seule
    FROM_SELECTION = "from_selection"  # de la sélection à la fin du document
    FROM_HERE = "from_here"            # de la sélection, sinon du pointeur, à la fin


@dataclass
class Capture:
    text: str
    source: str       # "uia", "presse-papiers" ou ""
    note: str = ""    # explication si on a dû se rabattre sur moins que demandé


def capture(mode: str) -> Capture:
    if not IS_WINDOWS:
        return Capture("", "", "La capture de texte ne fonctionne que sous Windows.")
    try:
        result = _capture_uia(mode)
        if result and result.text.strip():
            return result
    except Exception:
        log.exception("UI Automation a échoué")

    text = _copy_selection()
    if text:
        note = "" if mode == Mode.SELECTION else \
            "Cette application ne donne pas accès à la suite du texte : lecture de la sélection seule."
        return Capture(text, "presse-papiers", note)
    if mode == Mode.FROM_HERE:
        return Capture("", "", "Aucun texte sélectionné ni lisible sous le pointeur.")
    return Capture("", "", "Aucun texte sélectionné.")


# ------------------------------------------------------------------ UI Automation

def _capture_uia(mode: str) -> Capture | None:
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        start = time.perf_counter()
        result = None

        focused = auto.GetFocusedControl()
        pattern = _find_text_pattern(focused)
        if pattern is not None:
            selection = _non_empty_selection(pattern)
            if selection is not None:
                if mode == Mode.SELECTION:
                    result = Capture(selection.GetText(MAX_CHARS), "uia")
                else:
                    rng = selection.Clone()
                    rng.MoveEndpointByRange(auto.TextPatternRangeEndpoint.End, pattern.DocumentRange,
                                            auto.TextPatternRangeEndpoint.End, waitTime=0)
                    result = Capture(rng.GetText(MAX_CHARS), "uia")

        if result is None and mode == Mode.FROM_HERE:
            x, y = auto.GetCursorPos()
            under = auto.ControlFromPoint(x, y)
            p2 = _find_text_pattern(under)
            if p2 is not None:
                point = p2.RangeFromPoint(x, y)
                if point is not None:
                    point.ExpandToEnclosingUnit(auto.TextUnit.Word, waitTime=0)
                    point.MoveEndpointByRange(auto.TextPatternRangeEndpoint.End, p2.DocumentRange,
                                              auto.TextPatternRangeEndpoint.End, waitTime=0)
                    result = Capture(point.GetText(MAX_CHARS), "uia")

        log.info("UIA %s : %s caractères en %.0f ms", mode,
                 len(result.text) if result else 0, (time.perf_counter() - start) * 1000)
        return result


def _find_text_pattern(control, max_depth: int = 12):
    """Remonte depuis un élément jusqu'au premier ancêtre qui expose son texte."""
    import uiautomation as auto

    depth = 0
    while control is not None and depth < max_depth:
        try:
            pattern = control.GetPattern(auto.PatternId.TextPattern)
            if pattern is not None:
                return pattern
            control = control.GetParentControl()
        except Exception:
            return None
        depth += 1
    return None


def _non_empty_selection(pattern):
    try:
        ranges = pattern.GetSelection()
    except Exception:
        return None
    for rng in ranges or []:
        try:
            if rng.GetText(1).strip():
                return rng
        except Exception:
            continue
    return None


# ------------------------------------------------------------------ repli presse-papiers

VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x10, 0x11, 0x12, 0x5B, 0x5C
KEYEVENTF_KEYUP = 0x0002


def _copy_selection() -> str:
    import pyperclip

    user32 = ctypes.windll.user32
    deadline = time.time() + 1.5  # attendre que les touches du raccourci soient relâchées
    while time.time() < deadline and any(
            user32.GetAsyncKeyState(k) & 0x8000 for k in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)):
        time.sleep(0.02)
    try:
        old = pyperclip.paste()
    except Exception:
        old = None
    try:
        pyperclip.copy("")
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(ord("C"), 0, 0, 0)
        user32.keybd_event(ord("C"), 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        text = ""
        for _ in range(25):
            time.sleep(0.04)
            try:
                text = pyperclip.paste()
            except Exception:
                text = ""
            if text:
                break
        return text.strip()
    finally:
        if old:
            try:
                pyperclip.copy(old)
            except Exception:
                pass
