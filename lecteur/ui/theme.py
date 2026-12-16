"""Couleurs, style et icônes dessinées (aucun fichier image à embarquer)."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

BG = "#F7F5F0"
CARD = "#FFFFFF"
TEXT = "#1F1E1D"
MUTED = "#6F6D66"
BORDER = "#E6E3DA"
ACCENT = "#D97757"
ACCENT_DARK = "#B95E3F"
ACCENT_SOFT = "#FBEDE7"
ERROR = "#C0392B"
OK = "#3C8D5A"

STATE_LABELS = {
    "idle": "Prêt",
    "loading": "Préparation…",
    "playing": "Lecture",
    "paused": "En pause",
    "error": "Erreur",
}

STATE_COLORS = {
    "idle": MUTED,
    "loading": ACCENT,
    "playing": ACCENT,
    "paused": MUTED,
    "error": ERROR,
}

_STYLESHEET = """
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 10pt; color: {TEXT}; }}
QWidget#Root {{ background: {BG}; }}
QFrame#Card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#Title {{ font-size: 15pt; font-weight: 600; }}
QLabel#Section {{ font-size: 10.5pt; font-weight: 600; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Now {{ color: {TEXT}; font-size: 10.5pt; }}
QLabel#Pill {{ border-radius: 10px; padding: 2px 10px; font-weight: 600; }}
QPushButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #B5B2AA; }}
QPushButton#Primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {ACCENT_DARK}; }}
QPushButton#Danger {{ color: {ERROR}; }}
QPlainTextEdit, QLineEdit, QComboBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{arrow}"); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{ border: 1px solid {BORDER}; selection-background-color: {ACCENT_SOFT}; outline: none; }}
QProgressBar {{ background: {BORDER}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: white; border: 2px solid {ACCENT}; width: 12px; height: 12px;
    margin: -6px 0; border-radius: 8px;
}}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDER}; background: white; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{check}"); }}
QCheckBox {{ spacing: 8px; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent; border: none; padding: 8px 14px; color: {MUTED}; font-weight: 600;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #CFCBC0; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QToolTip {{ background: {TEXT}; color: white; border: none; padding: 4px 8px; border-radius: 4px; }}
"""


def stylesheet() -> str:
    """Feuille de style, avec les petites images (flèche, coche) générées à la volée."""
    import os
    from lecteur.config import DATA_DIR

    folder = os.path.join(DATA_DIR, "assets")
    os.makedirs(folder, exist_ok=True)
    arrow = os.path.join(folder, "arrow.png")
    check = os.path.join(folder, "check.png")

    pm = QPixmap(20, 20)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(MUTED), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(5, 8), QPointF(10, 13), QPointF(15, 8)])
    p.end()
    pm.save(arrow)

    pm = QPixmap(32, 32)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("white"), 4.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(8, 17), QPointF(14, 23), QPointF(24, 10)])
    p.end()
    pm.save(check)

    return _STYLESHEET.format(arrow=arrow.replace("\\", "/"), check=check.replace("\\", "/"),
                              **{k: v for k, v in globals().items() if k.isupper()})


def draw_icon(p: QPainter, kind: str, rect: QRectF, color: QColor, phase: float = 0.0) -> None:
    """Dessine une icône simple dans rect. phase (0..1) anime 'waves' et 'spinner'."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    c = rect.center()
    s = min(rect.width(), rect.height())
    pen = QPen(color, max(1.6, s * 0.09), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if kind == "play":
        path = QPainterPath()
        path.moveTo(c.x() - s * 0.22, c.y() - s * 0.30)
        path.lineTo(c.x() + s * 0.30, c.y())
        path.lineTo(c.x() - s * 0.22, c.y() + s * 0.30)
        path.closeSubpath()
        p.setPen(QPen(color, s * 0.06, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(color)
        p.drawPath(path)
    elif kind == "pause":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        w, h = s * 0.14, s * 0.56
        p.drawRoundedRect(QRectF(c.x() - s * 0.20, c.y() - h / 2, w, h), w / 3, w / 3)
        p.drawRoundedRect(QRectF(c.x() + s * 0.06, c.y() - h / 2, w, h), w / 3, w / 3)
    elif kind == "stop":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        k = s * 0.46
        p.drawRoundedRect(QRectF(c.x() - k / 2, c.y() - k / 2, k, k), s * 0.08, s * 0.08)
    elif kind == "from_here":  # curseur de texte suivi d'une flèche de lecture
        p.drawLine(QPointF(c.x() - s * 0.28, c.y() - s * 0.30), QPointF(c.x() - s * 0.28, c.y() + s * 0.30))
        path = QPainterPath()
        path.moveTo(c.x() - s * 0.08, c.y() - s * 0.24)
        path.lineTo(c.x() + s * 0.32, c.y())
        path.lineTo(c.x() - s * 0.08, c.y() + s * 0.24)
        path.closeSubpath()
        p.setBrush(color)
        p.setPen(QPen(color, s * 0.05, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
    elif kind == "selection":  # lignes de texte dont une surlignée
        p.setPen(Qt.NoPen)
        hl = QColor(color)
        hl.setAlpha(70)
        p.setBrush(hl)
        p.drawRoundedRect(QRectF(c.x() - s * 0.34, c.y() - s * 0.10, s * 0.68, s * 0.20), 2, 2)
        p.setPen(pen)
        for dy, w in ((-0.25, 0.60), (0.0, 0.60), (0.25, 0.40)):
            y = c.y() + s * dy
            p.drawLine(QPointF(c.x() - s * 0.30, y), QPointF(c.x() - s * 0.30 + s * w, y))
    elif kind == "window":
        r = QRectF(c.x() - s * 0.32, c.y() - s * 0.26, s * 0.64, s * 0.52)
        p.drawRoundedRect(r, s * 0.08, s * 0.08)
        p.drawLine(QPointF(r.left(), r.top() + s * 0.16), QPointF(r.right(), r.top() + s * 0.16))
    elif kind == "speaker":
        path = QPainterPath()
        path.moveTo(c.x() - s * 0.32, c.y() - s * 0.10)
        path.lineTo(c.x() - s * 0.16, c.y() - s * 0.10)
        path.lineTo(c.x() + s * 0.02, c.y() - s * 0.28)
        path.lineTo(c.x() + s * 0.02, c.y() + s * 0.28)
        path.lineTo(c.x() - s * 0.16, c.y() + s * 0.10)
        path.lineTo(c.x() - s * 0.32, c.y() + s * 0.10)
        path.closeSubpath()
        p.setBrush(color)
        p.setPen(QPen(color, s * 0.05, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        for r in (0.16, 0.30):
            p.drawArc(QRectF(c.x() + s * 0.02 - s * r, c.y() - s * r, 2 * s * r, 2 * s * r), -45 * 16, 90 * 16)
    elif kind == "waves":  # barres d'égaliseur animées
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        w = s * 0.11
        for i, off in enumerate((-0.27, -0.09, 0.09, 0.27)):
            h = s * (0.22 + 0.34 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase + i * 0.23))))
            p.drawRoundedRect(QRectF(c.x() + s * off - w / 2, c.y() - h / 2, w, h), w / 2, w / 2)
    elif kind == "spinner":
        r = s * 0.28
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), int(-phase * 360 * 16), 260 * 16)
    elif kind == "alert":
        p.drawLine(QPointF(c.x(), c.y() - s * 0.28), QPointF(c.x(), c.y() + s * 0.06))
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(c.x(), c.y() + s * 0.24), s * 0.055, s * 0.055)
    p.restore()


def app_icon(size: int = 64, state: str = "idle") -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ERROR if state == "error" else ACCENT))
    p.drawEllipse(QRectF(2, 2, size - 4, size - 4))
    kind = {"playing": "waves", "paused": "pause", "loading": "spinner", "error": "alert"}.get(state, "speaker")
    draw_icon(p, kind, QRectF(size * 0.2, size * 0.2, size * 0.6, size * 0.6), QColor("white"), 0.15)
    p.end()
    return QIcon(pm)
