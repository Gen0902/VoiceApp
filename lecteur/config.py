"""Réglages (JSON dans %APPDATA%) et clés API (coffre Windows via keyring)."""

import copy
import json
import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler

log = logging.getLogger("lecteur")

if sys.platform == "win32":
    DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "LecteurVocal")
else:  # développement / tests hors Windows
    DATA_DIR = os.path.join(os.path.expanduser("~"), ".lecteur-vocal")

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
LOG_PATH = os.path.join(DATA_DIR, "app.log")
KEYRING_SERVICE = "LecteurVocal"

DEFAULTS = {
    "engine": "edge",
    "speed": 1.0,
    "fallback_to_edge": True,
    "show_bubble": True,
    "bubble_pos": None,          # [x, y] ou None (coin bas droit)
    "first_close_hint": True,    # explique une fois que fermer la fenêtre ne quitte pas
    "voices": {
        "edge": "fr-FR-VivienneMultilingualNeural",
        "gemini": "Kore",
        "elevenlabs": "21m00Tcm4TlvDq8ikWAM",
    },
    "gemini_model": "gemini-3.8-flash-tts",
    "elevenlabs_model": "eleven_multilingual_v2",
    "language": "fr-FR",
    "hotkeys": {
        "from_here": "ctrl+alt+k",
        "selection": "ctrl+alt+l",
        "pause": "ctrl+alt+p",
        "stop": "ctrl+alt+s",
    },
}

ENGINES = {
    "edge": "Edge (gratuit)",
    "gemini": "Gemini",
    "elevenlabs": "ElevenLabs",
}

VOICE_SUGGESTIONS = {
    "edge": [
        "fr-FR-VivienneMultilingualNeural",
        "fr-FR-RemyMultilingualNeural",
        "fr-FR-DeniseNeural",
        "fr-FR-HenriNeural",
        "fr-FR-EloiseNeural",
        "fr-CA-SylvieNeural",
        "fr-BE-CharlineNeural",
        "fr-CH-ArianeNeural",
    ],
    "gemini": ["Kore", "Aoede", "Leda", "Zephyr", "Puck", "Charon", "Orus", "Gacrux"],
    "elevenlabs": ["21m00Tcm4TlvDq8ikWAM"],
}


def setup_logging() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    handler = RotatingFileHandler(LOG_PATH, maxBytes=512_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s"))
    root = logging.getLogger("lecteur")
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr:
        root.addHandler(logging.StreamHandler())


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if k not in out:
            continue  # on ignore les clés inconnues ou obsolètes
        if isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _merge(out[k], v)
        elif out[k] is None or v is None or isinstance(v, type(out[k])) or (
                isinstance(out[k], float) and isinstance(v, int)):
            out[k] = v
    return out


class Config:
    """Réglages partagés, sûrs entre fils, enregistrés à chaque modification."""

    def __init__(self):
        self._lock = threading.RLock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                return _merge(DEFAULTS, json.load(f))
        except FileNotFoundError:
            pass
        except Exception:
            log.exception("config.json illisible, réglages par défaut")
            try:
                os.replace(CONFIG_PATH, CONFIG_PATH + ".abime")
            except OSError:
                pass
        return copy.deepcopy(DEFAULTS)

    def save(self) -> None:
        with self._lock:
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = CONFIG_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, CONFIG_PATH)  # écriture atomique

    def get(self, key, default=None):
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def set(self, key, value) -> None:
        with self._lock:
            self._data[key] = value
            self.save()

    def voice(self, engine: str | None = None) -> str:
        engine = engine or self.get("engine")
        return self.get("voices").get(engine) or DEFAULTS["voices"][engine]

    def set_voice(self, engine: str, voice: str) -> None:
        with self._lock:
            self._data["voices"][engine] = voice
            self.save()

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)


# ------------------------------------------------------------------ clés API

def get_api_key(engine: str) -> str:
    try:
        import keyring
        return keyring.get_password(KEYRING_SERVICE, engine) or ""
    except Exception:
        log.exception("Lecture de la clé %s impossible", engine)
        return ""


def set_api_key(engine: str, key: str) -> bool:
    try:
        import keyring
        if key:
            keyring.set_password(KEYRING_SERVICE, engine, key)
        else:
            try:
                keyring.delete_password(KEYRING_SERVICE, engine)
            except Exception:
                pass
        return True
    except Exception:
        log.exception("Enregistrement de la clé %s impossible", engine)
        return False
