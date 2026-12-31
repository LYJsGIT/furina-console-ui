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

def nav_glyph(name, size=48):
    """菜单图标：平时深灰，选中那项变成蓝的（#2f6fed）。

    不这么写的话，Qt 会给选中项自己调色，实测偏暗（#2C567D），跟这套线条图标的设计不搭。
    """
    draw = _ICON_DRAW.get(name)
    ico = QIcon()
    for mode, color in ((QIcon.Normal, _INK), (QIcon.Selected, _INK_ON), (QIcon.Active, _INK)):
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
QPushButton#segment { background:#eaf0fa; color:#365273; border:1px solid transparent; border-radius:9px; }
QPushButton#segment:hover { background:#e0ebfd; }
QPushButton#segment:checked { background:#245bdb; color:white; font-weight:600; }
QPushButton#segment:focus { border:1px solid #82a8ec; }
QTabWidget#accounts::pane { border:0; background:#fff; }
QTabWidget#accounts QTabBar::tab { color:#3b5274; background:#f1f5fb; border:1px solid transparent;
    border-radius:8px; padding:7px 12px; margin:1px 4px 5px 0px; }
QTabWidget#accounts QTabBar::tab:selected { background:#e6effe; color:#164ebf; border:1px solid #b8d1fb; font-weight:600; }
QTabWidget#accounts QTabBar::tab:hover:!selected { background:#eaf0fa; }
QFrame#summaryStrip { background:#f1f6ff; border-radius:9px; }
QTimeEdit { padding:0 7px; min-height:30px; background:white; border:1px solid #d5e1f2; border-radius:8px; }
QWidget { font-family:"Microsoft YaHei UI"; font-size:13px; color:#20334f; }
QMainWindow, QDialog, QWidget#canvas, QWidget#pageBody { background:#f4f7fc; }
QFrame#side { background: #eef1f5; border: 0; border-right: 1px solid #e3e6ec; }
QLabel#brand { font-size: 15px; font-weight: 600; color: #1d2229; }
QLabel#brandsub { font-size: 11px; color: #8a919c; }
QListWidget#nav { background: transparent; border: 0; outline: 0; }
QListWidget#nav::item { height: 42px; border-radius: 10px; margin: 2px 12px;
                        padding-left: 12px; color: #454b55;
                        border: 1px solid transparent; }
QListWidget#nav::item:hover:!selected { background: #e5e9ef; }
QListWidget#nav::item:selected { background: #ffffff; color: #1d2229;
                                 border-color: #e5e9f0; }
QListWidget#nav { font-size:12.5px; }
QListWidget#skins { background:transparent; border:0; outline:0; }
QFrame#footer { border:0; background:transparent; }
QLabel#foot { font-size:11px; color:#69717b; }
QScrollArea#page { border:0; background:transparent; }
QLabel#title { font-size:21px; font-weight:600; color:#162f55; }
QFrame#groupTabs { background:transparent; border:0; border-bottom:1px solid #dbe4f2; }
QPushButton#groupTab { background:transparent; color:#506582; border:0; border-bottom:2px solid transparent;
    border-radius:0; padding:5px 12px 7px 12px; font-size:13px; font-weight:500; min-height:26px; }
QPushButton#groupTab:hover { color:#245bdb; }
QPushButton#groupTab[active="true"] { color:#245bdb; font-weight:600; border-bottom:2px solid #245bdb; }
QFrame#card { background:#ffffff; border:1px solid #e2eaf6; border-radius:15px; }
QLabel#h { font-size:15px; font-weight:600; color:#172f53; }
QLabel#hint, QLabel#msg, QLabel#val { color:#506582; font-size:12px; }
QLabel#sub, QLabel#tag { color:#617593; font-size:12px; }
QLabel#label { color:#20375c; font-size:13px; font-weight:600; }
QLabel#keys { color:#314e77; background:#edf4ff; border:1px solid #dce7fa;
             border-radius:6px; padding:3px 7px; font-size:12px; }
QLabel[badge] { border:1px solid transparent; padding:0 9px; min-height:22px; border-radius:10px;
                font-size:12px; color:#526683; background:#eff3f9; }
QLabel[badge="idle"] { color:#506581; background:#eff3f9; }
QLabel[badge="saved"] { color:#855d17; background:#fdf6e7; border-color:#c89d46; }
QLabel[badge="ok"] { color:#166d5e; background:#e4f7f2; border-color:#ceeee5; }
QLabel[badge="err"] { color:#ab3b46; background:#ffeff1; border-color:#f9d9dd; }
QLabel[badge][active="true"] { border-color:#c89d46; color:#825912; background:#fdf6e7; }
QPushButton { min-height:30px; background:#ffffff; color:#243f65; padding:0 12px;
              border:1px solid #d6e2f3; border-radius:9px; }
QPushButton:hover { background:#f2f7ff; border-color:#a6c0ec; }
QPushButton:pressed { background:#e6effe; border-color:#85abef; }
QPushButton:focus { border-color:#245bdb; }
QPushButton:disabled { color:#8493a9; background:#f4f7fb; border-color:#e6edf6; }
QPushButton#memoryMode { min-height:34px; padding:0 8px; background:#f5f8fe; border:1px solid #dbe5f4; }
QPushButton#memoryMode:hover { background:#eaf2ff; border-color:#9dbafa; }
QPushButton#memoryMode:checked { background:#e6effe; border-color:#245bdb; color:#174bbd; font-weight:600; }
QPushButton#memorySource { background:transparent; min-height:28px; padding:0 10px; border-radius:0; border:0; border-bottom:2px solid #edf2fa; }
QPushButton#memorySource:hover { color:#245bdb; background:#f6f9fe; }
QPushButton#memorySource:checked { color:#174bbd; border-bottom:2px solid #245bdb; font-weight:600; }
QPushButton#memoryMode:focus,QPushButton#memorySource:focus { border-color:#4379ee; }
QPushButton#primary { color:white; background:#245bdb; border-color:#245bdb; font-weight:600; }
QPushButton#primary:hover { background:#184dc0; border-color:#184dc0; }
QPushButton#primary:pressed { background:#153e9d; }
QPushButton#primary:focus { border:2px solid #8aaeff; min-height:28px; }
QPushButton#primary:disabled { color:white; background:#98b1e9; border-color:#98b1e9; }
QPushButton#danger { color:#ad3749; background:transparent; border-color:transparent; }
QPushButton#danger:focus { border-color:#bc6173; }
QPushButton#danger:hover { background:#fff0f3; }
QPushButton#danger:disabled { color:#8493a9; background:transparent; }
QPushButton[compact="true"] { padding:0 7px; }
QPushButton#exit { color:#454b55; background:transparent; border:1px solid #d8dde5; border-radius:10px; }
QPushButton#exit:hover { color:#1d2229; background:white; border-color:#d0d6df; }
QPushButton#ghost { background:transparent; color:#245bdb; border-color:transparent; padding:0 7px; }
QPushButton#ghost:hover, QPushButton#visualShortcut:hover { background:#e8f0ff; color:#194ebc; }
QPushButton#visualShortcut { background:transparent; padding:0 2px; font-size:12px;
                              color:#3a5a85; border-color:transparent; min-height:19px; border-radius:5px; }
QPushButton#ghost:focus, QPushButton#visualShortcut:focus, QPushButton#exit:focus { border-color:#245bdb; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background:white; min-height:30px; padding:0 9px; color:#1c3253;
    border:1px solid #d5e1f2; border-radius:8px;
    selection-background-color:#c8ddff; selection-color:#172b4b; }
QPlainTextEdit { background:#fbfdff; padding:8px; border:1px solid #d5e1f2; border-radius:10px;
                 selection-background-color:#c8ddff; selection-color:#172b4b; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus { border-color:#245bdb; }
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width:0; border:0; }
QComboBox#modelChoice QLineEdit#modelText { border:0; padding:0 1px; background:transparent; min-height:24px; }
QComboBox::drop-down { border:0; width:26px; }
ArrowCombo::down-arrow { width:0; height:0; }
QComboBox QAbstractItemView { background:white; border:1px solid #d5e1f2;
                              selection-background-color:#e6effe; selection-color:#245bdb; }
QSlider { min-height:24px; }
QSlider::groove:horizontal { height:6px; background:#e5edf9; border-radius:3px; }
QSlider::sub-page:horizontal { background:#3771ed; border-radius:3px; }
QSlider::handle:horizontal { width:15px; margin:-6px 0; border-radius:9px;
                              background:#ffffff; border:2px solid #245bdb; }
QSlider::handle:horizontal:focus, QSlider::handle:horizontal:hover { background:#e6effe; border-color:#1647b9; }
QCheckBox, QRadioButton { spacing:8px; color:#263e60; min-height:22px; }
QCheckBox:focus, QRadioButton:focus { color:#134ac6; }
QCheckBox::indicator { width:16px; height:16px; border:1px solid #adbfdb; border-radius:5px; background:white; }
QCheckBox::indicator:checked { border:1px solid #245bdb; background:#245bdb; }
QCheckBox::indicator:hover { border-color:#245bdb; }
QTextBrowser#transcript { background:#f7faff; color:#1e385d; border:0; border-radius:12px;
                           selection-background-color:#b7d6ff; selection-color:#102949; }
QFrame#composer { background:#f3f7fd; border:1px solid #e2eaf6; border-radius:13px; }
QFrame#composer[editing="true"] { border-color:#759df3; background:#f7faff; }
QPlainTextEdit#draft { background:transparent; font-size:14px; border:0; padding:2px 4px; }
QScrollBar:vertical { background:transparent; width:8px; margin:2px 1px; }
QScrollBar::handle:vertical { background:#c8d6ec; border-radius:3px; min-height:28px; }
QScrollBar::handle:vertical:hover { background:#a1b9df; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
QToolTip { border:1px solid #d5e1f2; background:white; color:#224064; padding:5px 8px; }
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


def soft_shadow(widget, radius=14, offset=2):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setColor(QColor(47, 89, 155, 22))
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
    ("home", "常规", "home", (("home", "常规"),)),
    ("look", "外观与交互", "palette", (
        ("palette", "外观"),
        ("shirt", "皮肤与预设"),
        ("bubble", "气泡"),
        ("keys", "快捷键"),
    )),
    ("audio", "语音与收音", "speaker", (
        ("mic", "语音输入"),
        ("speaker", "语音播报"),
    )),
    ("ai", "模型与角色", "chip", (
        ("chip", "模型配置"),
        ("person", "角色与记忆"),
    )),
    ("social", "QQ 与陪伴", "companion", (
        ("qq", "QQ 与通知"),
        ("companion", "陪伴与提醒"),
    )),
    ("work", "任务与日常", "tasks", (
        ("tasks", "任务与权限"),
        ("games", "游戏日常"),
    )),
    ("sys", "系统与关于", "system", (
        ("system", "系统与诊断"),
        ("about", "关于"),
    )),
)


def find_nav_group(page_key):
    for grp in NAV_GROUPS:
        if any(k == page_key for k, _ in grp[3]):
            return grp
    return None


class Navigation(QListWidget):
    """7-group sidebar navigation preserving stable page indices 0..14."""
    pageChanged = Signal(int)
    PAGE_ROLE = Qt.UserRole + 1

    def __init__(self, pages):
        super().__init__()
        self.setObjectName("nav")
        self.setAccessibleName("控制台页面")
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setIconSize(QSize(24, 24))
        self.links = [None] * len(pages)
        self._page_to_group = {}
        self._group_last_page = {}
        self._current_page = 0

        key_to_page = {key: idx for idx, (key, _title) in enumerate(pages)}
        grouped = set()
        for gid, gtitle, gicon, subpages in NAV_GROUPS:
            resolved = [(k, lbl, key_to_page[k]) for k, lbl in subpages if k in key_to_page]
            if not resolved:
                continue
            item = QListWidgetItem(nav_glyph(gicon, 48), '  ' + gtitle, self)
            item.setData(Qt.AccessibleTextRole, gtitle)
            item.setData(Qt.UserRole, gid)
            item.setData(self.PAGE_ROLE, resolved[0][2])
            item.setSizeHint(QSize(0, 42))
            self._group_last_page[gid] = resolved[0][2]
            for _k, _lbl, page in resolved:
                self.links[page] = item
                self._page_to_group[page] = gid
                grouped.add(page)

        for page, (key, title) in enumerate(pages):
            if page in grouped:
                continue
            item = QListWidgetItem(nav_glyph(key, 48), '  ' + title, self)
            item.setData(Qt.AccessibleTextRole, title)
            item.setData(Qt.UserRole, key)
            item.setData(self.PAGE_ROLE, page)
            item.setSizeHint(QSize(0, 42))
            self.links[page] = item
            self._page_to_group[page] = key
            self._group_last_page[key] = page

        self.currentItemChanged.connect(self._index_changed)
        self.setCurrentRow(0)

    def _index_changed(self, item, previous):
        if item is not None and item.data(self.PAGE_ROLE) is not None:
            gid = item.data(Qt.UserRole)
            page = self._group_last_page.get(gid, item.data(self.PAGE_ROLE))
            self._current_page = page
            self.pageChanged.emit(page)
        elif previous is not None:
            with QSignalBlocker(self):
                self.setCurrentItem(previous)

    def currentRow(self):
        return self._current_page

    def setCurrentRow(self, row, *flags):
        if 0 <= row < len(self.links) and self.links[row] is not None:
            gid = self._page_to_group.get(row)
            if gid is not None:
                self._group_last_page[gid] = row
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
        lay.setContentsMargins(0, 24, 0, 16)
        lay.setSpacing(0)

        head = QHBoxLayout()
        head.setContentsMargins(22, 0, 16, 0)
        head.setSpacing(11)
        col = QVBoxLayout()
        col.setSpacing(1)
        b = QLabel('芙宁娜')
        b.setObjectName('brand')
        s = QLabel('控制台')
        s.setObjectName('brandsub')
        col.addWidget(b)
        col.addWidget(s)
        head.addLayout(col)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addSpacing(22)

        self.nav = Navigation(self.pages)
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
        self.exit_btn = QPushButton(nav_glyph("exit"), "全部退出")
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
            heading = QLabel(grp[1] if grp else title)
            heading.setObjectName("title")
            content.addWidget(heading)
            if grp and len(grp[3]) > 1:
                key_to_page = {k: idx for idx, (k, _t) in enumerate(self.pages)}
                tab_bar = QFrame()
                tab_bar.setObjectName("groupTabs")
                tab_lay = QHBoxLayout(tab_bar)
                tab_lay.setContentsMargins(0, 0, 0, 0)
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
