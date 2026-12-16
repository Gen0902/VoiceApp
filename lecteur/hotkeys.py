"""Raccourcis globaux via RegisterHotKey.

Windows ne prévient l'app que pour ces combinaisons précises : l'app ne voit jamais
les autres touches tapées (contrairement à un crochet clavier).
"""

import ctypes
import logging
import re
import sys
import threading

log = logging.getLogger("lecteur.hotkeys")

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012


def parse(combo: str) -> tuple[int, int]:
    mods, vk = MOD_NOREPEAT, None
    for part in combo.lower().replace(" ", "").split("+"):
        if part in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif part == "alt":
            mods |= MOD_ALT
        elif part == "shift":
            mods |= MOD_SHIFT
        elif part in ("win", "windows"):
            mods |= MOD_WIN
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif re.fullmatch(r"f([1-9]|1[0-2])", part):
            vk = 0x6F + int(part[1:])
        elif part == "space":
            vk = 0x20
        else:
            raise ValueError(f"touche inconnue : {part}")
    if vk is None:
        raise ValueError(f"raccourci incomplet : {combo}")
    return mods, vk


def pretty(combo: str) -> str:
    return "+".join(p.capitalize() if len(p) > 1 else p.upper() for p in combo.split("+"))


class HotkeyThread(threading.Thread):
    """bindings : {nom: "ctrl+alt+k"}. on_hotkey(nom) est appelé depuis ce fil."""

    def __init__(self, bindings: dict, on_hotkey, on_error):
        super().__init__(name="raccourcis", daemon=True)
        self.bindings = bindings
        self.on_hotkey = on_hotkey
        self.on_error = on_error
        self._thread_id = None

    def run(self):
        if sys.platform != "win32":
            return
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        ids = {}
        for i, (name, combo) in enumerate(self.bindings.items(), start=1):
            try:
                mods, vk = parse(combo)
            except ValueError as e:
                self.on_error(f"Raccourci ignoré ({e}).")
                continue
            if user32.RegisterHotKey(None, i, mods, vk):
                ids[i] = name
            else:
                self.on_error(f"{pretty(combo)} est déjà utilisé par une autre application.")
        log.info("Raccourcis actifs : %s", list(ids.values()))
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in ids:
                try:
                    self.on_hotkey(ids[msg.wParam])
                except Exception:
                    log.exception("Raccourci")
        for i in ids:
            user32.UnregisterHotKey(None, i)

    def stop(self):
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
