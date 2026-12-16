"""Bulle flottante : toujours visible, déplaçable, ne prend jamais le focus.

- Clic sur la bulle : lit à partir de la sélection (ou pause / reprise si ça lit).
- Survol : un petit menu d'actions apparaît à côté.
"""

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QWidget

from lecteur import winutil
from lecteur.ui import theme

MAIN = 52
ACTION = 34
MARGIN = 8


class _ActionButton(QWidget):
    clicked = Signal()

    def __init__(self, kind: str, tip: str):
        super().__init__()
        self.kind = kind
        self.setFixedSize(ACTION, ACTION)
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False

    def set_kind(self, kind: str, tip: str | None = None):
        self.kind = kind
        if tip:
            self.setToolTip(tip)
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT_SOFT if self._hover else "#FFFFFF"))
        p.drawEllipse(r)
        color = QColor(theme.ERROR if self.kind == "stop" and self._hover else theme.ACCENT_DARK)
        theme.draw_icon(p, self.kind, r.adjusted(8, 8, -8, -8), color)


class _MainButton(QWidget):
    clicked = Signal()
    drag_started = Signal()
    drag_moved = Signal(QPoint)
    drag_finished = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(MAIN, MAIN)
        self.setCursor(Qt.PointingHandCursor)
        self.state = "idle"
        self.phase = 0.0
        self._press = None
        self._dragging = False
        self._hover = False
        self._timer = QTimer(self, interval=33, timeout=self._tick)

    def set_state(self, state: str):
        self.state = state
        animated = state in ("loading", "playing")
        if animated and not self._timer.isActive():
            self._timer.start()
        elif not animated:
            self._timer.stop()
        self.setToolTip({
            "idle": "Lire à partir de la sélection",
            "loading": "Arrêter",
            "playing": "Mettre en pause",
            "paused": "Reprendre",
            "error": "Lire à partir de la sélection",
        }[state])
        self.update()

    def _tick(self):
        self.phase = (self.phase + 0.03) % 1.0
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.globalPosition().toPoint()
            self._dragging = False

    def mouseMoveEvent(self, e):
        if self._press is None:
            return
        pos = e.globalPosition().toPoint()
        if not self._dragging and (pos - self._press).manhattanLength() > 5:
            self._dragging = True
            self.drag_started.emit()
        if self._dragging:
            self.drag_moved.emit(pos - self._press)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press is None:
            return
        if self._dragging:
            self.drag_finished.emit()
        else:
            self.clicked.emit()
        self._press = None
        self._dragging = False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        base = QColor(theme.ERROR if self.state == "error" else theme.ACCENT)
        if self._hover:
            base = base.darker(108)
        p.setPen(Qt.NoPen)
        p.setBrush(base)
        p.drawEllipse(r)
        if self.state == "paused":  # anneau pour signaler la pause
            p.setPen(QPen(QColor(255, 255, 255, 150), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(4, 4, -4, -4))
        kind = {"loading": "spinner", "playing": "waves", "paused": "play", "error": "alert"}.get(
            self.state, "speaker")
        theme.draw_icon(p, kind, r.adjusted(13, 13, -13, -13), QColor("white"), self.phase)


class Bubble(QWidget):
    main_clicked = Signal()
    action = Signal(str)       # from_here, selection, pause, stop, open
    moved = Signal(int, int)   # nouvelle position du coin haut gauche de la bulle

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)

        self.main = _MainButton()
        self.buttons = {
            "from_here": _ActionButton("from_here", "Lire à partir d'ici (sélection jusqu'à la fin)"),
            "selection": _ActionButton("selection", "Lire la sélection seule"),
            "pause": _ActionButton("pause", "Pause"),
            "stop": _ActionButton("stop", "Arrêter"),
            "open": _ActionButton("window", "Ouvrir Lecteur vocal"),
        }
        self.actions = QWidget()
        lay = QHBoxLayout(self.actions)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(4)
        for name, btn in self.buttons.items():
            lay.addWidget(btn)
            btn.clicked.connect(lambda n=name: self.action.emit(n))
        self.actions.hide()

        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        self.row.setSpacing(0)
        self.row.addWidget(self.main)
        self._actions_left = False
        self._expanded = False
        self._drag_origin = None

        self._open_timer = QTimer(self, singleShot=True, interval=140, timeout=self._expand)
        self._close_timer = QTimer(self, singleShot=True, interval=650, timeout=self._collapse)

        self.main.clicked.connect(self.main_clicked)
        self.main.drag_started.connect(self._on_drag_start)
        self.main.drag_moved.connect(self._on_drag)
        self.main.drag_finished.connect(self._on_drag_end)
        self.set_state("idle")
        self.adjustSize()

    # ------------------------------------------------------------- état

    def set_state(self, state: str):
        self.main.set_state(state)
        if state == "paused":
            self.buttons["pause"].set_kind("play", "Reprendre")
        else:
            self.buttons["pause"].set_kind("pause", "Pause")

    def place(self, pos):
        """pos : [x, y] enregistré, ou None pour le coin bas droit de l'écran."""
        screen = QGuiApplication.primaryScreen().availableGeometry()
        if pos:
            pt = QPoint(int(pos[0]), int(pos[1]))
            if any(s.availableGeometry().contains(pt + QPoint(MAIN // 2, MAIN // 2))
                   for s in QGuiApplication.screens()):
                self.move(pt)
                return
        self.move(screen.right() - self.width() - 24, screen.bottom() - self.height() - 120)

    def showEvent(self, e):
        super().showEvent(e)
        winutil.make_non_activating(int(self.winId()))

    # ------------------------------------------------------------- survol

    def enterEvent(self, e):
        self._close_timer.stop()
        if not self._expanded and self._drag_origin is None:
            self._open_timer.start()

    def leaveEvent(self, e):
        self._open_timer.stop()
        if self._expanded:
            self._close_timer.start()

    def _expand(self):
        if self._expanded:
            return
        screen = self.screen().availableGeometry()
        self._actions_left = self.geometry().center().x() > screen.center().x()
        self.row.removeWidget(self.actions)
        self.row.insertWidget(0 if self._actions_left else 1, self.actions)
        old_w = self.width()
        self.actions.show()
        self.adjustSize()
        if self._actions_left:
            self.move(self.x() - (self.width() - old_w), self.y())
        self._expanded = True
        self.update()

    def _collapse(self):
        if not self._expanded:
            return
        old_w = self.width()
        self.actions.hide()
        self.adjustSize()
        if self._actions_left:
            self.move(self.x() + (old_w - self.width()), self.y())
        self._expanded = False
        self.update()

    def collapse_now(self):
        self._open_timer.stop()
        self._close_timer.stop()
        self._collapse()

    # ------------------------------------------------------------- déplacement

    def _on_drag_start(self):
        self.collapse_now()
        self._drag_origin = self.pos()

    def _on_drag(self, delta: QPoint):
        if self._drag_origin is not None:
            self.move(self._drag_origin + delta)

    def _on_drag_end(self):
        self._drag_origin = None
        self.moved.emit(self.x(), self.y())

    # ------------------------------------------------------------- dessin

    def paintEvent(self, e):
        if not self._expanded:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pill = QRectF(self.rect()).adjusted(MARGIN - 2, MARGIN + 4, -MARGIN + 2, -MARGIN - 4)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
