"""Adapted from the user-owned console frontend. No old service or config access."""

from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *

_INK = '#3f4756'

_INK_ON = '#2f6fed'

def _stroke(p, width=5.6, color=_INK):
    pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

def _fill(p):
    color = p.pen().color()
    p.setPen(Qt.NoPen)
    p.setBrush(color)

def _icon_home(p):
    path = QPainterPath()
    path.moveTo(12, 31)
    path.lineTo(32, 13)
    path.lineTo(52, 31)
    p.drawPath(path)
    path2 = QPainterPath()
    path2.moveTo(19, 28)
    path2.lineTo(19, 51)
    path2.lineTo(45, 51)
    path2.lineTo(45, 28)
    p.drawPath(path2)
    p.drawLine(QPointF(28, 51), QPointF(28, 39))

def _icon_mic(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(24, 10, 16, 27), 8, 8)
    p.drawPath(path)
    path2 = QPainterPath()
    path2.moveTo(19, 28)
    path2.arcTo(QRectF(19, 19, 26, 26), 180, 180)
    p.drawPath(path2)
    p.drawLine(QPointF(32, 45), QPointF(32, 53))
    p.drawLine(QPointF(24, 53), QPointF(40, 53))

def _icon_palette(p):
    path = QPainterPath()
    path.addEllipse(QRectF(12, 13, 40, 40))
    p.drawPath(path)
    _fill(p)
    for cx, cy in ((32, 23), (22, 35), (42, 35)):
        p.drawEllipse(QPointF(cx, cy), 3.6, 3.6)

def _icon_speaker(p):
    path = QPainterPath()
    path.moveTo(13, 27)
    path.lineTo(22, 27)
    path.lineTo(33, 15)
    path.lineTo(33, 49)
    path.lineTo(22, 37)
    path.lineTo(13, 37)
    path.closeSubpath()
    p.drawPath(path)
    for r in (10, 19):
        path2 = QPainterPath()
        path2.moveTo(39, 32 - r * 0.9)
        path2.arcTo(QRectF(39 - r * 0.7, 32 - r, r * 1.4, r * 2), -60, 120)
        p.drawPath(path2)

def _icon_chip(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(17, 17, 30, 30), 6, 6)
    p.drawPath(path)
    path2 = QPainterPath()
    path2.addRoundedRect(QRectF(27, 27, 10, 10), 2.5, 2.5)
    p.drawPath(path2)
    for a in (24, 32, 40):
        p.drawLine(QPointF(a, 17), QPointF(a, 10))
        p.drawLine(QPointF(a, 47), QPointF(a, 54))
        p.drawLine(QPointF(17, a), QPointF(10, a))
        p.drawLine(QPointF(47, a), QPointF(54, a))

def _icon_person(p):
    path = QPainterPath()
    path.addEllipse(QRectF(23, 11, 18, 18))
    p.drawPath(path)
    path2 = QPainterPath()
    path2.moveTo(14, 53)
    path2.arcTo(QRectF(14, 32, 36, 42), 180, -180)
    p.drawPath(path2)

def _icon_shirt(p):
    path = QPainterPath()
    path.moveTo(24, 14)
    path.lineTo(40, 14)
    path.lineTo(53, 24)
    path.lineTo(46, 33)
    path.lineTo(44, 30)
    path.lineTo(44, 52)
    path.lineTo(20, 52)
    path.lineTo(20, 30)
    path.lineTo(18, 33)
    path.lineTo(11, 24)
    path.closeSubpath()
    p.drawPath(path)

def _icon_bubble(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(12, 11, 40, 29), 9, 9)
    p.drawPath(path)
    path2 = QPainterPath()
    path2.moveTo(22, 38)
    path2.lineTo(20, 51)
    path2.lineTo(32, 39)
    p.drawPath(path2)
    _fill(p)
    for cx in (22, 32, 42):
        p.drawEllipse(QPointF(cx, 25.5), 2.6, 2.6)

def _icon_keys(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(8, 18, 48, 30), 8, 8)
    p.drawPath(path)
    for cx, cy in ((17, 26), (30, 26), (43, 26), (17, 34), (30, 34), (43, 34)):
        p.drawPoint(QPointF(cx, cy))
    p.drawLine(QPointF(22, 42), QPointF(42, 42))

def _icon_qq(p):
    path = QPainterPath()
    path.addRoundedRect(QRectF(9, 12, 35, 24), 8, 8)
    p.drawPath(path)
    p.drawPolyline([QPointF(17, 37), QPointF(16, 44), QPointF(25, 37)])
    path = QPainterPath(QPointF(47, 24))
    path.quadTo(55, 24, 55, 33)
    path.lineTo(55, 40)
    path.quadTo(55, 47, 48, 47)
    path.lineTo(49, 53)
    path.lineTo(40, 47)
    path.lineTo(32, 47)
    path.quadTo(26, 47, 26, 41)
    p.drawPath(path)
    p.drawLine(20, 24, 32, 24)


def _icon_about(p):
    p.drawEllipse(QRectF(11, 11, 42, 42))
    p.drawLine(32, 30, 32, 43)
    p.drawLine(28, 30, 32, 30)
    p.drawLine(28, 43, 37, 43)
    _fill(p)
    p.drawEllipse(QPointF(32, 22), 2.9, 2.9)


def _icon_exit(p):
    p.drawLine(32, 10, 32, 30)
    p.drawArc(QRectF(12, 12, 40, 40), 125 * 16, 290 * 16)


def _icon_replay(p):
    p.drawArc(QRectF(12, 12, 40, 40), 185 * 16, 305 * 16)
    p.drawPolyline([QPointF(10, 13), QPointF(15, 25), QPointF(27, 21)])


def _icon_send(p):
    path = QPainterPath(QPointF(10, 29))
    for x, y in ((53, 10), (40, 53), (29, 35), (10, 29)):
        path.lineTo(x, y)
    p.drawPath(path)
    p.drawLine(29, 35, 51, 12)


def water_mark(size):
    """Small vector brand stamp rendered in logical pixels."""
    pix = QPixmap(size * 3, size * 3)
    pix.setDevicePixelRatio(3)
    pix.fill(Qt.transparent)
    pen = QPainter(pix)
    pen.setRenderHint(QPainter.Antialiasing)
    pen.scale(size / 48, size / 48)
    pen.setPen(Qt.NoPen)
    shape = QPainterPath(QPointF(21, 3))
    shape.cubicTo(18, 12, 5, 19, 5, 29)
    shape.cubicTo(5, 49, 37, 49, 37, 29)
    shape.cubicTo(37, 19, 24, 12, 21, 3)
    wash = QLinearGradient(10, 7, 29, 44)
    wash.setColorAt(0, QColor("#81cffa"))
    wash.setColorAt(1, QColor("#245bdb"))
    pen.fillPath(shape, wash)
    pen.setPen(QPen(QColor("#f1fbff"), 2.4, Qt.SolidLine, Qt.RoundCap))
    pen.drawArc(QRectF(12, 16, 18, 22), 191 * 16, 118 * 16)
    pen.setPen(Qt.NoPen)
    pen.setBrush(QColor("#c89d46"))
    pen.drawPolygon(QPolygonF([QPointF(x, y) for x, y in (
        (37, 4), (39, 10), (45, 12), (39, 14), (37, 20), (35, 14), (29, 12), (35, 10))]))
    pen.end()
    return pix


_ICON_DRAW = {'home': _icon_home, 'mic': _icon_mic, 'palette': _icon_palette,
              'speaker': _icon_speaker, 'chip': _icon_chip,
              'person': _icon_person, 'shirt': _icon_shirt,
              'bubble': _icon_bubble, 'keys': _icon_keys,
              'qq': _icon_qq, 'about': _icon_about, 'exit': _icon_exit,
              'replay': _icon_replay, 'send': _icon_send}

def _gamepad(p):
    p.drawRoundedRect(QRectF(6, 15, 52, 34), 11, 11)
    p.drawLine(15, 32, 29, 32)
    p.drawLine(22, 25, 22, 39)
    p.drawEllipse(QPointF(41, 36), 2, 2)
    p.drawEllipse(QPointF(49, 28), 2, 2)

def _icon_companion(p):
    # Bell silhouette for companion & reminders
    path = QPainterPath(QPointF(16, 42))
    path.lineTo(19, 36)
    path.lineTo(19, 27)
    path.arcTo(QRectF(19, 14, 26, 26), 180, -180)
    path.lineTo(45, 36)
    path.lineTo(48, 42)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(32, 10), QPointF(32, 14))
    p.drawArc(QRectF(26, 42, 12, 10), 180 * 16, 180 * 16)


def _icon_tasks(p):
    # Shield + check for tasks & permissions
    path = QPainterPath(QPointF(32, 10))
    path.lineTo(50, 17)
    path.lineTo(50, 32)
    path.quadTo(50, 46, 32, 54)
    path.quadTo(14, 46, 14, 32)
    path.lineTo(14, 17)
    path.closeSubpath()
    p.drawPath(path)
    p.drawPolyline([QPointF(23, 32), QPointF(30, 39), QPointF(42, 25)])


def _icon_system(p):
    # Activity pulse inside rounded frame for system & diagnostics
    path = QPainterPath()
    path.addRoundedRect(QRectF(10, 14, 44, 36), 8, 8)
    p.drawPath(path)
    p.drawPolyline([
        QPointF(16, 34), QPointF(24, 34), QPointF(28, 23),
        QPointF(35, 42), QPointF(40, 31), QPointF(48, 31),
    ])


_ICON_DRAW["games"] = _gamepad
_ICON_DRAW["companion"] = _icon_companion
_ICON_DRAW["tasks"] = _icon_tasks
_ICON_DRAW["system"] = _icon_system

_INK_SIDE = QColor("#a9c2e8")
_INK_SIDE_ON = QColor("#ffffff")


def brand_emblem(size=40):
    """Fontaine hydro-crest emblem for the sidebar brand header."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#4ea8ff"))
    grad.setColorAt(0.55, QColor("#2563eb"))
    grad.setColorAt(1.0, QColor("#1b3fa8"))
    p.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
    p.setBrush(grad)
    r = size * 0.28
    p.drawRoundedRect(QRectF(1.0, 1.0, size - 2.0, size - 2.0), r, r)

    p.scale(size / 64.0, size / 64.0)
    drop = QPainterPath(QPointF(32, 13))
    drop.cubicTo(QPointF(44, 29), QPointF(47, 36), QPointF(47, 41))
    drop.cubicTo(QPointF(47, 49.5), QPointF(40.3, 55), QPointF(32, 55))
    drop.cubicTo(QPointF(23.7, 55), QPointF(17, 49.5), QPointF(17, 41))
    drop.cubicTo(QPointF(17, 36), QPointF(20, 29), QPointF(32, 13))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 238))
    p.drawPath(drop)

    star = QPainterPath(QPointF(47, 13))
    star.lineTo(48.8, 17.2)
    star.lineTo(53, 19)
    star.lineTo(48.8, 20.8)
    star.lineTo(47, 25)
    star.lineTo(45.2, 20.8)
    star.lineTo(41, 19)
    star.lineTo(45.2, 17.2)
    star.closeSubpath()
    p.setBrush(QColor("#f7da8c"))
    p.drawPath(star)
    p.end()
    return pm


def nav_glyph(name, size=48, dark=False):
    """菜单图标：浅色底用深灰/蓝，深海蓝侧边栏用冰蓝/纯白。"""
    draw = _ICON_DRAW.get(name)
    ico = QIcon()
    normal_c = _INK_SIDE if dark else _INK
    selected_c = _INK_SIDE_ON if dark else _INK_ON
    for mode, color in ((QIcon.Normal, normal_c), (QIcon.Selected, selected_c), (QIcon.Active, selected_c if dark else _INK)):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        if draw is not None:
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing, True)
            _stroke(p, 4.4 * size / 64.0, color)
            p.scale(size / 64.0, size / 64.0)
            draw(p)
            p.end()
        ico.addPixmap(pm, mode, QIcon.Off)
    return ico

QSS = """
QPushButton#segment { background:#e6eefb; color:#335076; border:1px solid transparent; border-radius:9px; font-weight:500; }
QPushButton#segment:hover { background:#dbe8fd; color:#1c4cc7; }
QPushButton#segment:checked { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2d6af0,stop:1 #1f50d4); color:white; font-weight:600; }
QPushButton#segment:focus { border:1px solid #82a8ec; }
QTabWidget#accounts::pane { border:0; background:#fff; }
QTabWidget#accounts QTabBar::tab { color:#3b5274; background:#f0f5fd; border:1px solid transparent;
    border-radius:9px; padding:7px 13px; margin:1px 4px 5px 0px; }
QTabWidget#accounts QTabBar::tab:selected { background:#e5effe; color:#164ebf; border:1px solid #b5cffb; font-weight:600; }
QTabWidget#accounts QTabBar::tab:hover:!selected { background:#e8f0fc; }
QFrame#summaryStrip { background:#eff5ff; border:1px solid #dce8fb; border-radius:10px; }
QTimeEdit { padding:0 8px; min-height:32px; background:#fafcff; border:1px solid #d2dff2; border-radius:9px; }
QWidget { font-family:"Microsoft YaHei UI"; font-size:13px; color:#1c304e; }
QMainWindow, QDialog, QWidget#canvas, QWidget#pageBody {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #f1f6fe,stop:0.55 #edf3fc,stop:1 #e7eef9);
}

/* Deep Fontaine Sapphire Sidebar */
QFrame#side {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #132545,stop:0.55 #182f57,stop:1 #10203d);
    border:0; border-right:1px solid #243d6b;
}
QLabel#brand { font-size:16px; font-weight:700; color:#ffffff; }
QLabel#brandsub { font-size:11px; color:#95b6e8; }
QLineEdit#navSearch {
    background:rgba(255,255,255,0.08); color:#eef5ff;
    border:1px solid rgba(180,208,255,0.18); border-radius:9px;
    min-height:30px; padding:0 9px; font-size:12px;
}
QLineEdit#navSearch:focus {
    background:rgba(255,255,255,0.13); border-color:#5f9bff; color:#ffffff;
}
QListWidget#nav { background:transparent; border:0; outline:0; font-size:12.5px; }
QListWidget#nav::item {
    height:31px; border-radius:9px; margin:1px 10px;
    padding-left:10px; color:#c4d8f5; border:1px solid transparent;
}
QListWidget#nav::item:disabled {
    height:20px; margin:6px 10px 1px 10px; padding-left:10px;
    color:#7d9bc9; background:transparent; border:0; font-size:11px; font-weight:600;
}
QListWidget#nav::item:hover:!selected:!disabled {
    background:rgba(255,255,255,0.08); color:#ffffff;
}
QListWidget#nav::item:selected {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2f6cf0,stop:1 #1f52d1);
    color:#ffffff; font-weight:600;
    border:1px solid rgba(154,196,255,0.45);
}
QListWidget#skins { background:transparent; border:0; outline:0; }
QFrame#footer { border:0; border-top:1px solid rgba(255,255,255,0.09); background:transparent; }
QLabel#foot { font-size:11px; color:#8ba6cf; }
QPushButton#exit {
    color:#dce8fa; background:rgba(255,255,255,0.06);
    border:1px solid rgba(255,255,255,0.15); border-radius:10px; min-height:34px; font-weight:500;
}
QPushButton#exit:hover { color:#ffffff; background:rgba(239,68,68,0.22); border-color:rgba(248,113,113,0.48); }
QPushButton#exit:focus { border-color:#7bb0ff; }

/* Page Header & Segmented Group Tabs */
QScrollArea#page { border:0; background:transparent; }
QLabel#title { font-size:21px; font-weight:700; color:#12284a; }
QFrame#groupTabs {
    background:#e2ecfa; border:1px solid #d3e1f6; border-radius:11px;
}
QPushButton#groupTab {
    background:transparent; color:#486182; border:1px solid transparent;
    border-radius:8px; padding:4px 13px; font-size:12.5px; font-weight:500; min-height:28px;
}
QPushButton#groupTab:hover { color:#1c4fd1; background:rgba(255,255,255,0.55); }
QPushButton#groupTab[active="true"] {
    background:#ffffff; color:#1a4ed0; font-weight:600;
    border:1px solid #cdddf6;
}

/* Cards & Hero Banner */
QFrame#card {
    background:#ffffff; border:1px solid #dce6f5; border-radius:16px;
}
QFrame#heroCard {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #ffffff,stop:0.55 #f5f9ff,stop:1 #e8f1ff);
    border:1px solid #cadcf8; border-radius:16px;
}
QFrame#serviceTile {
    background:#f6f9ff; border:1px solid #e0eaf8; border-radius:11px;
}
QLabel#h { font-size:15px; font-weight:700; color:#132a4e; }
QLabel#hint, QLabel#msg, QLabel#val { color:#4f6686; font-size:12px; }
QLabel#sub, QLabel#tag { color:#5d7494; font-size:12px; }
QLabel#label { color:#182f53; font-size:13px; font-weight:600; }
QLabel#keys {
    color:#23467a; background:#eaf2ff; border:1px solid #d2e2fc;
    border-radius:7px; padding:3px 8px; font-size:12px; font-weight:500;
}

/* Semantic Status Badges */
QLabel[badge] {
    border:1px solid transparent; padding:0 9px; min-height:22px; border-radius:11px;
    font-size:11.5px; font-weight:600; color:#4f6482; background:#edf2f9;
}
QLabel[badge="idle"] { color:#4e6380; background:#edf2f9; border-color:#dfe7f2; }
QLabel[badge="saved"] { color:#85580f; background:#fef5e2; border-color:#e5c376; }
QLabel[badge="ok"] { color:#106b58; background:#e2f7f1; border-color:#b8eadc; }
QLabel[badge="err"] { color:#a82d3b; background:#ffedf0; border-color:#f6c7ce; }
QLabel[badge][active="true"] { border-color:#d8ad52; color:#7e520c; background:#fef5e2; }

/* Tactile Buttons */
QPushButton {
    min-height:31px; background:#ffffff; color:#203a60; padding:0 13px;
    border:1px solid #d1def2; border-radius:10px; font-weight:500;
}
QPushButton:hover { background:#f1f6ff; border-color:#9bb9ec; color:#1742a8; }
QPushButton:pressed { background:#e4eefc; border-color:#7ba4eb; }
QPushButton:focus { border-color:#245bdb; }
QPushButton:disabled { color:#8d9cb2; background:#f4f7fb; border-color:#e5ecf6; }

QPushButton#memoryMode {
    min-height:34px; padding:0 10px; background:#f3f7fe; border:1px solid #d8e4f5; border-radius:10px;
}
QPushButton#memoryMode:hover { background:#e8f1ff; border-color:#99b8f0; }
QPushButton#memoryMode:checked {
    background:#e4effe; border-color:#245bdb; color:#1648bd; font-weight:600;
}
QPushButton#memorySource {
    background:transparent; min-height:28px; padding:0 10px; border-radius:0;
    border:0; border-bottom:2px solid #e7eef9;
}
QPushButton#memorySource:hover { color:#245bdb; background:#f4f8fe; }
QPushButton#memorySource:checked { color:#1648bd; border-bottom:2px solid #245bdb; font-weight:600; }
QPushButton#memoryMode:focus, QPushButton#memorySource:focus { border-color:#3f77ee; }

QPushButton#primary {
    color:#ffffff; font-weight:600; border:1px solid #1f52d0;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2e6cf0,stop:1 #1e50d6);
}
QPushButton#primary:hover {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #235de0,stop:1 #1742bd);
    border-color:#1742bd; color:#ffffff;
}
QPushButton#primary:pressed { background:#143aa8; color:#ffffff; }
QPushButton#primary:focus { border:2px solid #8cb2ff; min-height:29px; }
QPushButton#primary:disabled { color:#ffffff; background:#9cb5ea; border-color:#9cb5ea; }

QPushButton#danger { color:#b33145; background:transparent; border-color:transparent; }
QPushButton#danger:focus { border-color:#bc6173; }
QPushButton#danger:hover { background:#ffedf0; color:#9c2235; }
QPushButton#danger:disabled { color:#8d9cb2; background:transparent; }
QPushButton[compact="true"] { padding:0 8px; }
QPushButton#ghost { background:transparent; color:#2357d4; border-color:transparent; padding:0 7px; font-weight:500; }
QPushButton#ghost:hover, QPushButton#visualShortcut:hover { background:#e7f0ff; color:#1644b5; }
QPushButton#visualShortcut {
    background:transparent; padding:0 4px; font-size:12px;
    color:#355683; border-color:transparent; min-height:20px; border-radius:6px;
}
QPushButton#ghost:focus, QPushButton#visualShortcut:focus { border-color:#245bdb; }

/* Inputs, Sliders, Checkboxes & Chat */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background:#fafcff; min-height:31px; padding:0 10px; color:#182e50;
    border:1px solid #d1def2; border-radius:9px;
    selection-background-color:#c6dcff; selection-color:#142848;
}
QPlainTextEdit {
    background:#fafcff; padding:9px; border:1px solid #d1def2; border-radius:11px;
    selection-background-color:#c6dcff; selection-color:#142848;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {
    background:#ffffff; border-color:#2862e8;
}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width:0; border:0; }
QComboBox#modelChoice QLineEdit#modelText { border:0; padding:0 1px; background:transparent; min-height:24px; }
QComboBox::drop-down { border:0; width:26px; }
ArrowCombo::down-arrow { width:0; height:0; }
QComboBox QAbstractItemView {
    background:#ffffff; border:1px solid #cddcf4; border-radius:8px;
    selection-background-color:#e6effe; selection-color:#1b4fd0;
}
QSlider { min-height:26px; }
QSlider::groove:horizontal { height:7px; background:#e1eaf7; border-radius:3px; }
QSlider::sub-page:horizontal {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #4e8df8,stop:1 #245bdb);
    border-radius:3px;
}
QSlider::handle:horizontal {
    width:16px; margin:-6px 0; border-radius:9px;
    background:#ffffff; border:2px solid #245bdb;
}
QSlider::handle:horizontal:focus, QSlider::handle:horizontal:hover { background:#e7f0ff; border-color:#1543b5; }
QCheckBox, QRadioButton { spacing:8px; color:#223a5c; min-height:22px; }
QCheckBox:focus, QRadioButton:focus { color:#134ac6; }
QCheckBox::indicator { width:16px; height:16px; border:1.5px solid #a7bbd9; border-radius:5px; background:#ffffff; }
QCheckBox::indicator:checked { border:1.5px solid #245bdb; background:#245bdb; }
QCheckBox::indicator:hover { border-color:#245bdb; }
QTextBrowser#transcript {
    background:#f6f9ff; color:#1b355a; border:1px solid #e4ecf8; border-radius:12px;
    selection-background-color:#b7d6ff; selection-color:#102949;
}
QFrame#composer { background:#ffffff; border:1.5px solid #d5e2f6; border-radius:14px; }
QFrame#composer[editing="true"] { border-color:#2a64ea; background:#ffffff; }
QPlainTextEdit#draft { background:transparent; font-size:13.5px; border:0; padding:3px 4px; }
QScrollBar:vertical { background:transparent; width:7px; margin:2px 1px; }
QScrollBar::handle:vertical { background:#c2d2eb; border-radius:3px; min-height:28px; }
QScrollBar::handle:vertical:hover { background:#97b3de; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
QToolTip { border:1px solid #cddcf4; background:#ffffff; color:#1e3a60; padding:6px 9px; border-radius:8px; }
"""


def restyle(widget, **properties):
    for key, value in properties.items():
        widget.setProperty(key, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.updateGeometry()
    widget.update()


def badge(label, kind, text):
    """The label always states its meaning, even in high-contrast mode."""
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(False)
    label.setAlignment(Qt.AlignCenter)
    label.setText(text)
    label.setAccessibleName(text)
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    restyle(label, badge=kind if kind in ("idle", "saved", "ok", "err") else "idle")
    # Badge styles can change after show(). Keep enough padding even when
    # Qt has cached the empty label's unstyled size hint.
    label.setFixedWidth(label.fontMetrics().horizontalAdvance(text) + 22)
    label.setFixedHeight(24)
    return label


def soft_shadow(widget, radius=20, offset=4):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setColor(QColor(22, 47, 88, 18))
    shadow.setBlurRadius(radius)
    shadow.setOffset(0, offset)
    widget.setGraphicsEffect(shadow)


def spin_clean(sp, width=None):
    """数字框的上下小箭头在这个圆角样式下会被切掉，索性去掉，直接打字或拖滑块。"""
    sp.setButtonSymbols(QSpinBox.NoButtons)
    sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if width:
        sp.setFixedWidth(width)
    return sp

class NumEdit(QSpinBox):
    """能直接打字的数字框。

    原来的样子：点进去光标停在点到的那个字符中间，打「305」会变成「301305」，
    随即被上限截成 600 —— 试一次就不想再试了，于是只剩下拖滑块。
    现在两件事：
      1) 一进去就全选，打字直接整段替换（想改一位可以再点一次）；
      2) 关掉 keyboardTracking —— 打到一半的「3」「30」不会顺手把值改掉，
         只在回车、离开焦点、上下箭头、setValue 这些时刻发一次 valueChanged。
    """

    def __init__(self, lo, hi, parent=None):
        super(NumEdit, self).__init__(parent)
        # 内部范围故意放宽到 0~9999：真范围交给外面（滑块那边）在交卷那一刻夹住。
        # 否则 QIntValidator 会把「999」这类越界按键直接吞掉 —— 打了字屏幕上一个字都不动，
        # 又变回「只有拖滑块有用」。
        self.setRange(0, 9999)
        self.setKeyboardTracking(False)
        # 字是画在里面这层 QLineEdit 上的：点在字面上，事件不上到 QSpinBox，
        # 所以必须自己盯住它（光重写 mousePressEvent 在真窗口里收不到）。
        self.lineEdit().installEventFilter(self)

    def focusInEvent(self, ev):
        super(NumEdit, self).focusInEvent(ev)
        # 等这一下点击自己的定位跑完再全选，否则光标又被放到中间。
        QTimer.singleShot(0, self.selectAll)

    def mousePressEvent(self, ev):
        # 框已经拿着焦点时再点一次，不会再有 focusInEvent，光靠上面那条不够：
        # 打完「305」回车后想改成「240」，直接点一下再打就会变成「305240」→ 截成 600。
        super(NumEdit, self).mousePressEvent(ev)
        QTimer.singleShot(0, self.selectAll)

    def eventFilter(self, obj, ev):
        # 字是画在里面那层 QLineEdit 上的，点在字上时事件根本不上来（QSpinBox 只转一部分），
        # 所以盯住它自己的按下动作，再补一次全选。
        if obj is self.lineEdit() and ev.type() == QEvent.MouseButtonPress:
            QTimer.singleShot(0, self.selectAll)
        return super(NumEdit, self).eventFilter(obj, ev)

class Card(QFrame):
    def __init__(self, title=None, hint=None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 15, 18, 16)
        self.box.setSpacing(10)
        self.header = QHBoxLayout()
        if title:
            label = QLabel(title)
            label.setObjectName("h")
            self.header.addWidget(label)
            self.header.addStretch(1)
            self.box.addLayout(self.header)
        self.hint = None
        if hint:
            self.hint = QLabel(hint)
            self.hint.setObjectName("hint")
            self.hint.setTextFormat(Qt.PlainText)
            self.hint.setWordWrap(True)
            self.box.addWidget(self.hint)
        soft_shadow(self)


class ArrowCombo(QComboBox):
    """Keep the native combobox hit area, even on styles without a down arrow."""
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#466386" if self.isEnabled() else "#92a5bf"),
                      1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.translate(self.width()-15, self.height()/2)
        p.drawPolyline([QPointF(-4, -1.7), QPointF(0, 2.2), QPointF(4, -1.7)])
        p.end()


class Tick(QCheckBox):
    """Draw a real check over the blue square, including at fractional DPI."""
    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isChecked():
            return
        option = QStyleOptionButton()
        self.initStyleOption(option)
        r = self.style().subElementRect(QStyle.SE_CheckBoxIndicator, option, self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("white"), 1.85, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.translate(r.topLeft())
        painter.scale(r.width()/18, r.height()/18)
        painter.drawPolyline([QPointF(4.5, 9), QPointF(8, 12.3), QPointF(13.5, 5.9)])
        painter.end()


class Slider(QWidget):
    changed = Signal(int)

    def __init__(self, text, lo, hi, value, suffix='', note='', parent=None):
        super(Slider, self).__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(12)
        t = QLabel(text)
        t.setMinimumWidth(84)
        top.addWidget(t)
        self.sl = QSlider(Qt.Horizontal)
        self.sl.setRange(lo, hi)
        self.lo, self.hi = int(lo), int(hi)
        self.sp = NumEdit(lo, hi)
        if suffix:
            self.sp.setSuffix(' ' + suffix)
        # 76 / 88：数字框里那层输入框比外框窄 6px，字宽了就会被卷走（「305」要 51px）。
        spin_clean(self.sp, 88 if suffix else 76)
        self.sp.setToolTip('点一下，打上数字，回车生效（%d ~ %d）' % (lo, hi))
        top.addWidget(self.sl, 1)
        top.addWidget(self.sp)
        if note:
            n = QLabel(note)
            n.setObjectName('tag')
            top.addWidget(n)
        lay.addLayout(top)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.setInterval(45)
        self._t.timeout.connect(lambda: self.changed.emit(int(self.sp.value())))
        self.sl.valueChanged.connect(self._from_slider)
        self.sp.valueChanged.connect(self._from_spin)
        self.set_value(value)

    def _from_slider(self, v):
        self.sp.blockSignals(True)
        self.sp.setValue(int(v))
        self.sp.blockSignals(False)
        self._t.start()

    def _from_spin(self, v):
        """数字框自己发出来的：回车 / 离开焦点 / 上下箭头。当场生效，不等防抖 —— 这是用户明确按下的。"""
        v = max(self.lo, min(self.hi, int(v)))
        if int(self.sp.value()) != v:          # 打了 999 这类越界值：夹到上限，并把框里的字也改回来
            self.sp.blockSignals(True)
            self.sp.setValue(v)
            self.sp.blockSignals(False)
        self.sl.blockSignals(True)
        self.sl.setValue(v)
        self.sl.blockSignals(False)
        self._t.stop()
        self.changed.emit(v)

    def value(self):
        return int(self.sp.value())

    def set_value(self, v, quiet=True):
        try:
            v = int(v)
        except (TypeError, ValueError):
            return
        if quiet:
            self._t.stop()
        for w in (self.sl, self.sp):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)

PAGES = (('home', '常规'),
         ('mic', '唤醒'),
         ('palette', '外观'),
         ('speaker', '语音'),
         ('chip', '模型'),
         ('person', '角色与记忆'),
         ('shirt', '皮肤'),
         ('bubble', '气泡'),
         ('keys', '快捷键'))

NAV_GROUPS = (
    ("home", "", "home", (("home", "常规"),)),
    ("look", "外观与交互", "palette", (
        ("palette", "外观"),
        ("shirt", "皮肤"),
        ("bubble", "气泡"),
        ("keys", "快捷键"),
    )),
    ("audio_ai", "语音与模型", "speaker", (
        ("mic", "语音输入"),
        ("speaker", "语音"),
        ("chip", "模型"),
        ("person", "角色与记忆"),
    )),
    ("social_work", "陪伴与任务", "companion", (
        ("qq", "QQ 与通知"),
        ("companion", "陪伴与提醒"),
        ("tasks", "任务与权限"),
        ("games", "游戏日常"),
    )),
    ("sys", "系统", "system", (
        ("system", "系统与诊断"),
        ("about", "声明"),
    )),
)

NAV_KEYWORDS = {
    "home": "常规 首页 对话 桌宠 状态 服务 独立运行 场景 home chat",
    "palette": "外观 大小 不透明度 透明度 置顶 锁定 位置 palette",
    "shirt": "皮肤 换肤 预设 角色包 音色包 外观 skin preset shirt",
    "bubble": "气泡 回复气泡 停留时间 预览 bubble",
    "keys": "快捷键 热键 按键 说话 录音 键盘 keys hotkey",
    "mic": "语音输入 麦克风 收音 识别 试录 stt mic",
    "speaker": "语音 播报 朗读 音量 音色 静音 扬声器 tts speaker voice",
    "chip": "模型 接口 api key 对话模型 地址 model chip",
    "person": "角色与记忆 人设 背景 长期记忆 手记 记忆本 persona memory",
    "qq": "qq 通知 私聊 群聊 表情 回复规则 桥接",
    "companion": "陪伴与提醒 主动陪伴 屏幕 提醒 日程 闹钟 安静时段 companion reminder",
    "tasks": "任务与权限 急停 全局急停 助手 授权 审批 队列 草稿 dsh codex tasks",
    "games": "游戏日常 原神 崩铁 绝区零 每日 提醒 抓取 体力 games daily",
    "system": "系统与诊断 更新 回滚 日志 诊断 排障 迁移 支持包 system",
    "about": "声明 关于 版本 开源 许可 隐私 about",
}


def find_nav_group(page_key):
    for grp in NAV_GROUPS:
        if any(k == page_key for k, _ in grp[3]):
            return grp
    return None


class Navigation(QListWidget):
    """Categorized 15-page sidebar with section headers, keyword filter, and stable indices 0..14."""
    pageChanged = Signal(int)
    PAGE_ROLE = Qt.UserRole + 1
    HEADER_ROLE = Qt.UserRole + 2
    SEARCH_ROLE = Qt.UserRole + 3

    def __init__(self, pages):
        super().__init__()
        self.setObjectName("nav")
        self.setAccessibleName("控制台页面")
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setIconSize(QSize(18, 18))
        self.links = [None] * len(pages)
        self._headers = []
        self._current_page = 0

        key_to_page = {key: idx for idx, (key, _title) in enumerate(pages)}
        placed = set()
        for gid, gtitle, _gicon, subpages in NAV_GROUPS:
            resolved = [(k, lbl, key_to_page[k]) for k, lbl in subpages if k in key_to_page]
            if not resolved:
                continue
            header_item = None
            if gtitle:
                header_item = QListWidgetItem(gtitle, self)
                header_item.setFlags(Qt.NoItemFlags)
                header_item.setData(self.HEADER_ROLE, gid)
                header_item.setSizeHint(QSize(0, 22))
            group_items = []
            for key, label, page in resolved:
                item = QListWidgetItem(nav_glyph(key, 40, dark=True), '  ' + label, self)
                item.setData(Qt.AccessibleTextRole, label)
                item.setData(Qt.UserRole, key)
                item.setData(self.PAGE_ROLE, page)
                item.setData(self.SEARCH_ROLE, (label + " " + gtitle + " " + NAV_KEYWORDS.get(key, "")).lower())
                item.setSizeHint(QSize(0, 32))
                self.links[page] = item
                group_items.append(item)
                placed.add(page)
            if header_item is not None:
                self._headers.append((header_item, group_items))

        for page, (key, title) in enumerate(pages):
            if page in placed:
                continue
            item = QListWidgetItem(nav_glyph(key, 40, dark=True), '  ' + title, self)
            item.setData(Qt.AccessibleTextRole, title)
            item.setData(Qt.UserRole, key)
            item.setData(self.PAGE_ROLE, page)
            item.setData(self.SEARCH_ROLE, (title + " " + key).lower())
            item.setSizeHint(QSize(0, 32))
            self.links[page] = item

        self.currentItemChanged.connect(self._index_changed)
        self.setCurrentRow(0)

    def page_items(self):
        return [self.item(i) for i in range(self.count()) if self.item(i).data(self.PAGE_ROLE) is not None]

    def filter_items(self, text):
        q = (text or "").strip().lower()
        tokens = [t for t in q.split() if t]
        for item in self.page_items():
            hay = item.data(self.SEARCH_ROLE) or ""
            matched = all(t in hay for t in tokens) if tokens else True
            item.setHidden(not matched)
        for header_item, children in self._headers:
            header_item.setHidden(all(c.isHidden() for c in children))

    def _index_changed(self, item, previous):
        if item is not None and item.data(self.PAGE_ROLE) is not None:
            page = item.data(self.PAGE_ROLE)
            self._current_page = page
            self.pageChanged.emit(page)
        elif previous is not None:
            with QSignalBlocker(self):
                self.setCurrentItem(previous)

    def currentRow(self):
        return self._current_page

    def setCurrentRow(self, row, *flags):
        if 0 <= row < len(self.links) and self.links[row] is not None:
            prev = self._current_page
            self._current_page = row
            with QSignalBlocker(self):
                self.setCurrentItem(self.links[row], *flags)
                self.scrollToItem(self.links[row], QAbstractItemView.EnsureVisible)
            if row != prev:
                self.pageChanged.emit(row)


class SectionStack(QWidget):
    """Let the surrounding scroll area measure only the visible section."""
    currentChanged=Signal(int)
    def __init__(self):
        super().__init__()
        self.box=QVBoxLayout(self)
        self.box.setContentsMargins(0,0,0,0)
        self._sections=[]
        self._index=0

    def addWidget(self,widget):
        self.box.addWidget(widget)
        self._sections.append(widget)
        widget.setVisible(len(self._sections)==1)

    def count(self):
        return len(self._sections)

    def currentIndex(self):
        return self._index

    def widget(self,index):
        return self._sections[index]

    def setCurrentIndex(self,index):
        if index==self._index:return
        self.widget(self._index).hide()
        self._index=index
        self.widget(index).show()
        self.box.invalidate()
        self.updateGeometry()
        self.currentChanged.emit(index)


class Layout:
    def _mk_side(self, outer):
        side = self.side = QFrame()
        side.setObjectName('side')
        side.setFixedWidth(216)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 16, 0, 12)
        lay.setSpacing(0)

        head = QHBoxLayout()
        head.setContentsMargins(16, 0, 14, 0)
        head.setSpacing(10)
        emblem = QLabel()
        emblem.setFixedSize(36, 36)
        emblem.setPixmap(brand_emblem(36))
        head.addWidget(emblem)
        col = QVBoxLayout()
        col.setSpacing(1)
        b = QLabel('芙宁娜')
        b.setObjectName('brand')
        s = QLabel('控制台 · r3.15')
        s.setObjectName('brandsub')
        col.addWidget(b)
        col.addWidget(s)
        head.addLayout(col)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addSpacing(12)

        search_wrap = QHBoxLayout()
        search_wrap.setContentsMargins(12, 0, 12, 0)
        self.nav_search = QLineEdit()
        self.nav_search.setObjectName("navSearch")
        self.nav_search.setPlaceholderText("搜索功能，如 气泡 / 急停 / 记忆...")
        self.nav_search.setClearButtonEnabled(True)
        search_wrap.addWidget(self.nav_search)
        lay.addLayout(search_wrap)
        lay.addSpacing(8)

        self.nav = Navigation(self.pages)
        self.nav_search.textChanged.connect(self.nav.filter_items)
        lay.addWidget(self.nav, 1)

        footer = QFrame()
        footer.setObjectName("footer")
        box = QVBoxLayout(footer)
        box.setContentsMargins(12, 10, 12, 0)
        box.setSpacing(8)
        self.footer = QLabel()
        self.footer.setObjectName("foot")
        self.footer.setWordWrap(True)
        self.footer.setAlignment(Qt.AlignCenter)
        box.addWidget(self.footer)
        self.exit_btn = QPushButton(nav_glyph("exit", 48, dark=True), "全部退出")
        self.exit_btn.setIconSize(QSize(17, 17))
        self.exit_btn.setObjectName("exit")
        self.exit_btn.clicked.connect(self.exit_all)
        box.addWidget(self.exit_btn)
        lay.addWidget(footer)
        outer.addWidget(side)

    def _shell(self, cards, meta):
        key, title = meta
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        inner.setObjectName("pageBody")
        inner.setAttribute(Qt.WA_StyledBackground)
        content = QVBoxLayout(inner)
        content.setContentsMargins(20, 17, 20, 16)
        content.setSpacing(13)
        grp = find_nav_group(key)
        holder.group_tab_buttons = {}
        if key != "home":
            heading = QLabel(title)
            heading.setObjectName("title")
            content.addWidget(heading)
            if grp and len(grp[3]) > 1:
                key_to_page = {k: idx for idx, (k, _t) in enumerate(self.pages)}
                tab_bar = QFrame()
                tab_bar.setObjectName("groupTabs")
                tab_lay = QHBoxLayout(tab_bar)
                tab_lay.setContentsMargins(4, 4, 4, 4)
                tab_lay.setSpacing(4)
                for sub_key, sub_label in grp[3]:
                    if sub_key not in key_to_page:
                        continue
                    target_idx = key_to_page[sub_key]
                    btn = QPushButton(sub_label)
                    btn.setObjectName("groupTab")
                    btn.setCursor(Qt.PointingHandCursor)
                    btn.setProperty("active", sub_key == key)
                    btn.clicked.connect(lambda _=False, idx=target_idx: self.nav.setCurrentRow(idx))
                    tab_lay.addWidget(btn)
                    holder.group_tab_buttons[sub_key] = btn
                tab_lay.addStretch(1)
                content.addWidget(tab_bar)
        for card in cards:
            content.addWidget(card, 1 if getattr(self, "chat_card", None) is card else 0)
        if key != "home":
            content.addStretch(1)
        sc = QScrollArea()
        sc.setObjectName("page")
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidget(inner)
        lay.addWidget(sc, 1)
        holder.sc = sc
        return holder
