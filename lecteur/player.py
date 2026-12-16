"""Lecture : file de synthèse (un fil) + lecture audio (un fil), annulables.

Chaque lecture a un numéro de session. Arrêter ou relancer incrémente ce numéro :
les fils de l'ancienne session le voient et s'arrêtent d'eux-mêmes.
"""

import logging
import os
import queue
import shutil
import tempfile
import threading
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from PySide6.QtCore import QObject, Signal

from lecteur.engines import SYNTHS, EngineError, synth_edge
from lecteur.text import clean_text, split_text

log = logging.getLogger("lecteur.player")

AHEAD = 3  # morceaux préparés d'avance au maximum


class State:
    IDLE = "idle"
    LOADING = "loading"
    PLAYING = "playing"
    PAUSED = "paused"
    ERROR = "error"


class Reader(QObject):
    state_changed = Signal(str)
    progress = Signal(int, int)       # morceau en cours (1..n), total
    now_reading = Signal(str)         # texte du morceau en cours
    message = Signal(str, bool)       # texte, est-ce une erreur

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.session = 0
        self.state = State.IDLE
        self._paused = False
        self._mixer_ready = False
        self._lock = threading.Lock()
        self.tmp_dir = tempfile.mkdtemp(prefix="lecteur_vocal_")

    # ------------------------------------------------------------- commandes

    def read(self, text: str) -> None:
        chunks = split_text(clean_text(text))
        if not chunks:
            self.message.emit("Rien à lire dans ce texte.", True)
            return
        if not self._ensure_mixer():
            return
        with self._lock:
            self._stop_locked()
            self.session += 1
            sid = self.session
        cfg = self.config.snapshot()
        log.info("Lecture : %d morceaux, %d caractères, moteur %s",
                 len(chunks), sum(map(len, chunks)), cfg["engine"])
        self._set_state(State.LOADING)
        q: queue.Queue = queue.Queue(maxsize=AHEAD)
        threading.Thread(target=self._produce, args=(sid, chunks, cfg, q),
                         name="synthese", daemon=True).start()
        threading.Thread(target=self._play, args=(sid, len(chunks), q),
                         name="lecture", daemon=True).start()

    def toggle_pause(self) -> None:
        import pygame
        with self._lock:
            if self.state == State.PLAYING:
                pygame.mixer.music.pause()
                self._paused = True
                self._set_state(State.PAUSED)
            elif self.state == State.PAUSED:
                pygame.mixer.music.unpause()
                self._paused = False
                self._set_state(State.PLAYING)

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()
        self._set_state(State.IDLE)

    def shutdown(self) -> None:
        self.stop()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @property
    def active(self) -> bool:
        return self.state in (State.LOADING, State.PLAYING, State.PAUSED)

    # ------------------------------------------------------------- interne

    def _stop_locked(self) -> None:
        self.session += 1
        self._paused = False
        if self._mixer_ready:
            try:
                import pygame
                pygame.mixer.music.stop()
            except Exception:
                pass

    def _ensure_mixer(self) -> bool:
        if self._mixer_ready:
            return True
        try:
            import pygame
            pygame.mixer.init()
            self._mixer_ready = True
            return True
        except Exception as e:
            log.exception("Audio indisponible")
            self.message.emit(f"Sortie audio indisponible : {e}", True)
            self._set_state(State.ERROR)
            return False

    def _set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.state_changed.emit(state)

    def _put(self, sid, q, item) -> bool:
        while sid == self.session:
            try:
                q.put(item, timeout=0.2)
                return True
            except queue.Full:
                pass
        return False

    def _produce(self, sid, chunks, cfg, q) -> None:
        engine = cfg["engine"]
        synth = SYNTHS.get(engine, synth_edge)
        for i, chunk in enumerate(chunks):
            if sid != self.session:
                return
            base = os.path.join(self.tmp_dir, f"{sid}_{i}")
            try:
                path = synth(chunk, cfg, base)
            except Exception as e:
                msg = str(e) if isinstance(e, EngineError) else f"{engine} : {e}"
                log.warning("Synthèse échouée : %s", msg)
                if engine != "edge" and cfg.get("fallback_to_edge"):
                    try:
                        path = synth_edge(chunk, cfg, base)
                        self.message.emit(f"{msg} Lecture avec Edge à la place.", True)
                        engine, synth = "edge", synth_edge  # le reste de cette lecture passe par Edge
                    except Exception as e2:
                        log.warning("Repli Edge échoué : %s", e2)
                        self._fail(sid, q, f"{msg} Edge indisponible aussi.")
                        return
                else:
                    self._fail(sid, q, msg)
                    return
            if not self._put(sid, q, (path, chunk)):
                _remove(path)
                return
        self._put(sid, q, None)

    def _fail(self, sid, q, msg) -> None:
        self.message.emit(msg, True)
        self._put(sid, q, ("error", msg))

    def _play(self, sid, total, q) -> None:
        import pygame
        music = pygame.mixer.music
        index = 0
        while sid == self.session:
            try:
                item = q.get(timeout=0.2)
            except queue.Empty:
                continue
            if item is None:
                break
            if item[0] == "error":
                if sid == self.session:
                    self._set_state(State.ERROR)
                return
            path, chunk = item
            if sid != self.session:
                _remove(path)
                break
            index += 1
            self.progress.emit(index, total)
            self.now_reading.emit(chunk)
            try:
                with self._lock:
                    if sid != self.session:
                        _remove(path)
                        break
                    music.load(path)
                    music.play()
                    if self._paused:
                        music.pause()
                    else:
                        self._set_state(State.PLAYING)
                while sid == self.session and (music.get_busy() or self._paused):
                    time.sleep(0.05)
                with self._lock:
                    if sid == self.session:
                        music.unload()
            except Exception as e:
                log.exception("Lecture audio")
                self.message.emit(f"Erreur de lecture audio : {e}", True)
            _remove(path)
        if sid == self.session:
            self._set_state(State.IDLE)


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
