"""Fenêtre principale : état, lecture d'un texte collé, réglages.

Fermer la fenêtre la masque seulement ; l'app continue dans la barre des tâches.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSlider,
                               QTabWidget, QVBoxLayout, QWidget)

from lecteur import APP_NAME, __version__, winutil
from lecteur.config import ENGINES, VOICE_SUGGESTIONS, get_api_key, set_api_key
from lecteur.hotkeys import pretty
from lecteur.text import excerpt
from lecteur.ui import theme

HOTKEY_LABELS = {
    "from_here": "Lire à partir d'ici (sélection ou mot sous le pointeur)",
    "selection": "Lire la sélection seule",
    "pause": "Pause / reprise",
    "stop": "Arrêter",
}


def _card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame(objectName="Card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(10)
    return frame, lay


def _scrollable(page: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(page)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
    return area


def _label(text: str, name: str = "") -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    lbl.setWordWrap(True)
    return lbl


class MainWindow(QWidget):
    read_text = Signal(str)
    pause_clicked = Signal()
    stop_clicked = Signal()
    quit_clicked = Signal()
    bubble_toggled = Signal(bool)
    closed_to_tray = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.setObjectName("Root")
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(theme.app_icon())
        self.setStyleSheet(theme.stylesheet())
        self.resize(460, 640)
        self.setMinimumWidth(400)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        # En-tête
        head = QHBoxLayout()
        head.addWidget(_label(APP_NAME, "Title"))
        head.addStretch()
        self.pill = QLabel(objectName="Pill")
        head.addWidget(self.pill)
        root.addLayout(head)

        tabs = QTabWidget()
        tabs.addTab(self._build_reading(), "Lecture")
        tabs.addTab(_scrollable(self._build_settings()), "Réglages")
        root.addWidget(tabs, 1)

        # Pied
        foot = QHBoxLayout()
        foot.addWidget(_label("Fermer la fenêtre laisse l'app tourner.", "Muted"), 1)
        quit_btn = QPushButton("Quitter l'app", objectName="Danger")
        quit_btn.clicked.connect(self.quit_clicked)
        foot.addWidget(quit_btn)
        root.addLayout(foot)

        self.set_state("idle")

    # ------------------------------------------------------------- onglet Lecture

    def _build_reading(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card, c = _card()
        c.addWidget(_label("En cours", "Section"))
        self.now = _label("Sélectionnez un texte n'importe où, puis cliquez sur la bulle.", "Now")
        self.now.setMinimumHeight(66)
        self.now.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        c.addWidget(self.now)
        self.bar = QProgressBar(textVisible=False)
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        c.addWidget(self.bar)
        row = QHBoxLayout()
        self.progress_lbl = _label("", "Muted")
        row.addWidget(self.progress_lbl, 1)
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self.pause_clicked)
        self.stop_btn = QPushButton("Arrêter")
        self.stop_btn.clicked.connect(self.stop_clicked)
        row.addWidget(self.pause_btn)
        row.addWidget(self.stop_btn)
        c.addLayout(row)
        self.message = _label("", "Muted")
        self.message.hide()
        c.addWidget(self.message)
        lay.addWidget(card)

        card, c = _card()
        c.addWidget(_label("Lire un texte", "Section"))
        self.input = QPlainTextEdit(placeholderText="Collez un texte ici…")
        self.input.setMinimumHeight(110)
        c.addWidget(self.input)
        row = QHBoxLayout()
        row.addStretch()
        read_btn = QPushButton("Lire", objectName="Primary")
        read_btn.clicked.connect(self._read_input)
        row.addWidget(read_btn)
        c.addLayout(row)
        lay.addWidget(card)

        lay.addStretch()
        return page

    def _read_input(self):
        text = self.input.toPlainText().strip()
        if text:
            self.read_text.emit(text)

    # ------------------------------------------------------------- onglet Réglages

    def _build_settings(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card, c = _card()
        c.addWidget(_label("Voix", "Section"))
        form = QFormLayout()
        form.setVerticalSpacing(10)

        self.engine = QComboBox()
        for key, label in ENGINES.items():
            self.engine.addItem(label, key)
        self.engine.setCurrentIndex(list(ENGINES).index(self.config.get("engine")))
        self.engine.currentIndexChanged.connect(self._engine_changed)
        form.addRow("Moteur", self.engine)

        self.voice = QComboBox(editable=True)
        self.voice.setInsertPolicy(QComboBox.NoInsert)
        self.voice.lineEdit().editingFinished.connect(self._voice_changed)
        self.voice.activated.connect(self._voice_changed)
        form.addRow("Voix", self.voice)

        speed_row = QHBoxLayout()
        self.speed = QSlider(Qt.Horizontal)
        self.speed.setRange(70, 150)
        self.speed.setSingleStep(5)
        self.speed.setPageStep(10)
        self.speed.setValue(int(round(self.config.get("speed") * 100)))
        self.speed_lbl = QLabel()
        self.speed_lbl.setMinimumWidth(40)
        self.speed.valueChanged.connect(self._speed_changed)
        speed_row.addWidget(self.speed, 1)
        speed_row.addWidget(self.speed_lbl)
        form.addRow("Vitesse", speed_row)

        self.key_lbl = QLabel("Clé API")
        self.api_key = QLineEdit(echoMode=QLineEdit.Password, placeholderText="Collez votre clé")
        self.api_key.editingFinished.connect(self._key_changed)
        form.addRow(self.key_lbl, self.api_key)
        c.addLayout(form)

        self.key_hint = _label("", "Muted")
        c.addWidget(self.key_hint)
        self.fallback = QCheckBox("Si ce moteur échoue, lire avec Edge")
        self.fallback.setChecked(self.config.get("fallback_to_edge"))
        self.fallback.toggled.connect(lambda v: self.config.set("fallback_to_edge", v))
        c.addWidget(self.fallback)
        lay.addWidget(card)

        card, c = _card()
        c.addWidget(_label("Application", "Section"))
        self.show_bubble = QCheckBox("Afficher la bulle flottante")
        self.show_bubble.setChecked(self.config.get("show_bubble"))
        self.show_bubble.toggled.connect(self.bubble_toggled)
        c.addWidget(self.show_bubble)
        self.startup = QCheckBox("Démarrer avec Windows")
        self.startup.setChecked(winutil.startup_enabled())
        self.startup.setEnabled(winutil.IS_WINDOWS)
        self.startup.toggled.connect(self._startup_changed)
        c.addWidget(self.startup)
        lay.addWidget(card)

        card, c = _card()
        c.addWidget(_label("Raccourcis", "Section"))
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)
        for name, combo in self.config.get("hotkeys").items():
            key = QLabel(pretty(combo))
            key.setStyleSheet(f"font-weight:600; color:{theme.ACCENT_DARK};")
            form.addRow(key, _label(HOTKEY_LABELS.get(name, name), "Muted"))
        c.addLayout(form)
        lay.addWidget(card)
        lay.addWidget(_label(f"Version {__version__}", "Muted"))
        lay.addStretch()

        self._speed_changed(self.speed.value(), save=False)
        self._engine_changed(save=False)
        return page

    def _engine_changed(self, *_, save=True):
        engine = self.engine.currentData()
        if save:
            self.config.set("engine", engine)
        self.voice.blockSignals(True)
        self.voice.clear()
        self.voice.addItems(VOICE_SUGGESTIONS[engine])
        self.voice.setEditText(self.config.voice(engine))
        self.voice.blockSignals(False)
        needs_key = engine != "edge"
        self.key_lbl.setVisible(needs_key)
        self.api_key.setVisible(needs_key)
        self.fallback.setVisible(needs_key)
        if needs_key:
            self.api_key.setText(get_api_key(engine))
        self.key_hint.setText({
            "edge": "Gratuit, sans clé. Le texte est envoyé à Microsoft pour la synthèse.",
            "gemini": "Clé sur aistudio.google.com/apikey. Le texte est envoyé à Google. "
                      "Clé gardée dans le coffre de Windows.",
            "elevenlabs": "Clé dans ElevenLabs > Profil > API Keys. Voix : identifiant d'une voix "
                          "de votre bibliothèque. Clé gardée dans le coffre de Windows.",
        }[engine])

    def _voice_changed(self, *_):
        voice = self.voice.currentText().strip()
        if voice:
            self.config.set_voice(self.engine.currentData(), voice)

    def _speed_changed(self, value, save=True):
        self.speed_lbl.setText(f"{value / 100:.2f}×".replace(".", ","))
        if save:
            self.config.set("speed", round(value / 100, 2))

    def _key_changed(self):
        engine = self.engine.currentData()
        if engine != "edge" and self.api_key.text().strip() != get_api_key(engine):
            ok = set_api_key(engine, self.api_key.text().strip())
            if not ok:
                self.show_message("Impossible d'enregistrer la clé dans le coffre de Windows.", True)

    def _startup_changed(self, enabled):
        ok = winutil.set_startup(enabled)
        if ok != enabled:
            self.startup.blockSignals(True)
            self.startup.setChecked(ok)
            self.startup.blockSignals(False)
            self.show_message("Impossible de modifier le démarrage automatique.", True)

    # ------------------------------------------------------------- mises à jour

    def set_state(self, state: str):
        color = QColor(theme.STATE_COLORS[state])
        self.pill.setText(theme.STATE_LABELS[state])
        self.pill.setStyleSheet(
            f"background: rgba({color.red()},{color.green()},{color.blue()},30); color: {color.name()};")
        active = state in ("loading", "playing", "paused")
        self.pause_btn.setEnabled(state in ("playing", "paused"))
        self.pause_btn.setText("Reprendre" if state == "paused" else "Pause")
        self.stop_btn.setEnabled(active)
        if state == "idle":
            self.progress_lbl.setText("")
            self.bar.setRange(0, 1)
            self.bar.setValue(0)
        elif state == "loading":
            self.bar.setRange(0, 0)  # barre indéterminée
            self.message.hide()

    def set_progress(self, index: int, total: int):
        self.bar.setRange(0, total)
        self.bar.setValue(index)
        self.progress_lbl.setText(f"Passage {index} sur {total}")

    def set_now(self, text: str):
        self.now.setText(excerpt(text, 180))

    def show_message(self, text: str, error: bool = False):
        self.message.setText(text)
        self.message.setStyleSheet(f"color:{theme.ERROR if error else theme.MUTED};")
        self.message.setVisible(bool(text))

    def set_bubble_checked(self, visible: bool):
        self.show_bubble.blockSignals(True)
        self.show_bubble.setChecked(visible)
        self.show_bubble.blockSignals(False)

    def bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        e.ignore()
        self.hide()
        self.closed_to_tray.emit()
