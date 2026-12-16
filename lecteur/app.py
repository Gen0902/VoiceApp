"""Point d'entrée : assemble la lecture, la capture, les raccourcis et l'interface."""

import getpass
import logging
import sys
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from lecteur import APP_NAME, __version__
from lecteur.capture import Capture, Mode, capture
from lecteur.config import Config, setup_logging
from lecteur.hotkeys import HotkeyThread
from lecteur.player import Reader, State
from lecteur.ui import theme
from lecteur.ui.bubble import Bubble
from lecteur.ui.window import MainWindow

log = logging.getLogger("lecteur")

HOTKEY_MODES = {"from_here": Mode.FROM_HERE, "selection": Mode.SELECTION}


class Controller(QObject):
    captured = Signal(object, str)   # Capture, mode
    hotkey = Signal(str)             # émis depuis le fil des raccourcis
    hotkey_error = Signal(str)

    def __init__(self, app: QApplication, background: bool):
        super().__init__()
        self.app = app
        self.config = Config()
        self.reader = Reader(self.config)
        self._capturing = False

        self.window = MainWindow(self.config)
        self.bubble = Bubble()
        self.tray = self._build_tray()

        # Lecture -> interface
        self.reader.state_changed.connect(self._on_state)
        self.reader.progress.connect(self.window.set_progress)
        self.reader.now_reading.connect(self.window.set_now)
        self.reader.message.connect(self.notify)

        # Interface -> actions
        self.window.read_text.connect(self.reader.read)
        self.window.pause_clicked.connect(self.reader.toggle_pause)
        self.window.stop_clicked.connect(self.reader.stop)
        self.window.quit_clicked.connect(self.quit)
        self.window.bubble_toggled.connect(self.set_bubble_visible)
        self.window.closed_to_tray.connect(self._on_window_closed)
        self.bubble.main_clicked.connect(self._on_bubble_click)
        self.bubble.action.connect(self._on_bubble_action)
        self.bubble.moved.connect(lambda x, y: self.config.set("bubble_pos", [x, y]))

        # Capture et raccourcis (signaux venant d'autres fils)
        self.captured.connect(self._on_captured)
        self.hotkey.connect(self._on_hotkey)
        self.hotkey_error.connect(lambda m: self.notify(m, True))
        self.hotkeys = HotkeyThread(self.config.get("hotkeys"), self.hotkey.emit, self.hotkey_error.emit)
        self.hotkeys.start()

        self.bubble.place(self.config.get("bubble_pos"))
        self.set_bubble_visible(self.config.get("show_bubble"))
        self.tray.show()
        if not background:
            self.window.show()
        log.info("%s %s démarré", APP_NAME, __version__)

    # ------------------------------------------------------------- barre des tâches

    def _build_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(theme.app_icon(), self)
        tray.setToolTip(APP_NAME)
        menu = QMenu()
        menu.addAction("Ouvrir Lecteur vocal", self.window.bring_to_front)
        self.bubble_action = QAction("Afficher la bulle", menu, checkable=True)
        self.bubble_action.toggled.connect(self.set_bubble_visible)
        menu.addAction(self.bubble_action)
        menu.addSeparator()
        menu.addAction("Pause / reprise", self.reader.toggle_pause)
        menu.addAction("Arrêter", self.reader.stop)
        menu.addSeparator()
        menu.addAction("Quitter", self.quit)
        tray.setContextMenu(menu)
        self._tray_menu = menu  # garder une référence
        tray.activated.connect(self._on_tray_activated)
        return tray

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.window.bring_to_front()

    def _on_window_closed(self):
        if self.config.get("first_close_hint"):
            self.tray.showMessage(APP_NAME, "L'app tourne toujours. Rouvrez-la depuis la bulle "
                                  "ou cette icône. Pour quitter : clic droit > Quitter.",
                                  QSystemTrayIcon.Information, 6000)
            self.config.set("first_close_hint", False)

    # ------------------------------------------------------------- bulle

    def set_bubble_visible(self, visible: bool):
        self.config.set("show_bubble", visible)
        self.bubble.setVisible(visible)
        self.window.set_bubble_checked(visible)
        self.bubble_action.blockSignals(True)
        self.bubble_action.setChecked(visible)
        self.bubble_action.blockSignals(False)

    def _on_bubble_click(self):
        state = self.reader.state
        if state in (State.PLAYING, State.PAUSED):
            self.reader.toggle_pause()
        elif state == State.LOADING:
            self.reader.stop()
        else:
            self.request(Mode.FROM_SELECTION)

    def _on_bubble_action(self, name: str):
        if name == "from_here":
            self.request(Mode.FROM_SELECTION)  # le pointeur est sur la bulle : on part de la sélection
        elif name == "selection":
            self.request(Mode.SELECTION)
        elif name == "pause":
            self.reader.toggle_pause()
        elif name == "stop":
            self.reader.stop()
        elif name == "open":
            self.bubble.collapse_now()
            self.window.bring_to_front()

    # ------------------------------------------------------------- capture

    def _on_hotkey(self, name: str):
        if name in HOTKEY_MODES:
            self.request(HOTKEY_MODES[name])
        elif name == "pause":
            self.reader.toggle_pause()
        elif name == "stop":
            self.reader.stop()

    def request(self, mode: str):
        if self._capturing:
            return
        self._capturing = True
        if not self.reader.active:
            self.bubble.set_state("loading")
        threading.Thread(target=self._capture_worker, args=(mode,), name="capture", daemon=True).start()

    def _capture_worker(self, mode: str):
        try:
            result = capture(mode)
        except Exception as e:
            log.exception("Capture")
            result = Capture("", "", f"Impossible de récupérer le texte : {e}")
        self.captured.emit(result, mode)

    def _on_captured(self, result: Capture, mode: str):
        self._capturing = False
        if result.note:
            self.notify(result.note, not result.text)
        if result.text:
            self.reader.read(result.text)
        else:
            self._on_state(self.reader.state)

    # ------------------------------------------------------------- état et messages

    def _on_state(self, state: str):
        self.bubble.set_state(state)
        self.window.set_state(state)
        self.tray.setIcon(theme.app_icon(state=state))
        self.tray.setToolTip(f"{APP_NAME} : {theme.STATE_LABELS[state]}")

    def notify(self, text: str, error: bool = False):
        log.info("Message : %s", text)
        self.window.show_message(text, error)
        if not self.window.isVisible():
            self.tray.showMessage(APP_NAME, text,
                                  QSystemTrayIcon.Warning if error else QSystemTrayIcon.Information, 5000)

    def quit(self):
        log.info("Arrêt")
        self.reader.shutdown()
        self.hotkeys.stop()
        self.tray.hide()
        self.bubble.close()
        self.app.quit()


# ------------------------------------------------------------------ instance unique

def _instance_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return f"LecteurVocal-{user}"


def _already_running() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(_instance_name())
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def _listen(controller: Controller) -> QLocalServer:
    QLocalServer.removeServer(_instance_name())
    server = QLocalServer(controller)
    server.listen(_instance_name())
    server.newConnection.connect(lambda: (server.nextPendingConnection(), controller.window.bring_to_front()))
    return server


def main():
    setup_logging()

    def excepthook(exc_type, exc, tb):
        log.critical("Erreur non gérée", exc_info=(exc_type, exc, tb))
    sys.excepthook = excepthook

    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LecteurVocal")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(theme.app_icon())

    if _already_running():
        log.info("Déjà lancé : fenêtre existante ramenée au premier plan")
        return

    controller = Controller(app, background="--background" in sys.argv)
    _listen(controller)  # le serveur a le contrôleur pour parent : il reste en vie
    sys.exit(app.exec())
