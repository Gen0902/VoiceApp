"""Moteurs de synthèse : texte -> fichier audio.

Chaque moteur reçoit le texte, les réglages et un chemin sans extension, et renvoie
le chemin du fichier écrit (.mp3 ou .wav).
"""

import asyncio
import base64
import re
import wave

import requests

from lecteur.config import get_api_key

TIMEOUT = 60


class EngineError(RuntimeError):
    """Erreur lisible par l'utilisateur."""


def synth_edge(text: str, cfg: dict, base_path: str) -> str:
    import edge_tts

    pct = int(round((float(cfg["speed"]) - 1) * 100))
    voice = cfg["voices"]["edge"]
    path = base_path + ".mp3"

    async def run():
        await edge_tts.Communicate(text, voice, rate=f"{pct:+d}%").save(path)

    try:
        asyncio.run(run())
    except Exception as e:
        raise EngineError(f"Edge : {e}") from e
    return path


def synth_gemini(text: str, cfg: dict, base_path: str) -> str:
    key = get_api_key("gemini")
    if not key:
        raise EngineError("Gemini : clé API manquante (Réglages).")
    model = cfg["gemini_model"]
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": cfg["voices"]["gemini"]}}}
    if cfg.get("language"):
        speech["languageCode"] = cfg["language"]
    body = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise EngineError(f"Gemini : réseau indisponible ({e.__class__.__name__}).") from e
    if r.status_code != 200:
        raise EngineError(f"Gemini {r.status_code} : {_short_error(r)}")
    try:
        parts = r.json()["candidates"][0]["content"]["parts"]
        inline = next(p.get("inlineData") or p.get("inline_data") for p in parts
                      if p.get("inlineData") or p.get("inline_data"))
    except Exception as e:
        raise EngineError("Gemini : réponse sans audio.") from e

    audio = base64.b64decode(inline["data"])
    mime = inline.get("mimeType") or inline.get("mime_type") or ""
    path = base_path + ".wav"
    if audio[:4] == b"RIFF":
        with open(path, "wb") as f:
            f.write(audio)
    else:  # PCM brut 16 bits mono
        m = re.search(r"rate=(\d+)", mime)
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(m.group(1)) if m else 24000)
            w.writeframes(audio)
    return path


def synth_elevenlabs(text: str, cfg: dict, base_path: str) -> str:
    key = get_api_key("elevenlabs")
    if not key:
        raise EngineError("ElevenLabs : clé API manquante (Réglages).")
    voice_id = cfg["voices"]["elevenlabs"]
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"
    speed = min(1.2, max(0.7, float(cfg["speed"])))
    body = {"text": text, "model_id": cfg["elevenlabs_model"], "voice_settings": {"speed": speed}}
    try:
        r = requests.post(url, json=body, headers={"xi-api-key": key}, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise EngineError(f"ElevenLabs : réseau indisponible ({e.__class__.__name__}).") from e
    if r.status_code != 200:
        raise EngineError(f"ElevenLabs {r.status_code} : {_short_error(r)}")
    path = base_path + ".mp3"
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def _short_error(r) -> str:
    try:
        data = r.json()
        for d in (data.get("error"), data.get("detail")):
            if isinstance(d, dict) and d.get("message"):
                return str(d["message"])[:160]
            if isinstance(d, str):
                return d[:160]
    except Exception:
        pass
    return r.text[:160]


SYNTHS = {"edge": synth_edge, "gemini": synth_gemini, "elevenlabs": synth_elevenlabs}
