"""Presentation-only widgets used by the isolated r2 console. No service access."""
import html
from PySide6.QtCore import QByteArray, QEasingCurve, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTime
from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QIcon, QImage, QLinearGradient,
                           QPainter, QPen, QPixmap, QTextBlockFormat, QTextCharFormat, QTextCursor,
                           QTextOption)
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QLabel, QListView, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QSizePolicy, QStyle, QStyledItemDelegate, QTextBrowser,
                               QVBoxLayout)
from legacy_ui import restyle, soft_shadow, water_mark


class Brief(QLabel):
    """Keep untrusted model names plain and let narrow layouts elide them."""
    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(45)

    def setText(self, text):
        super().setText(text)
        self.setToolTip("<qt>" + html.escape(text) + "</qt>")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self.palette().windowText().color())
        text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        painter.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, text)
        painter.end()


class Draft(QPlainTextEdit):
    def __init__(self, frame):
        super().__init__(frame)
        self.frame = frame
        self.setObjectName("draft")
        self.setAccessibleName("消息草稿")
        self.setPlaceholderText("输入消息，按 Ctrl + Enter 发送")
        self.setTabChangesFocus(True)
        self.setFixedHeight(62)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        restyle(self.frame, editing=True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        restyle(self.frame, editing=False)


class Conversation(QTextBrowser):
    """Qt handles selection, copying and wrapping. Only plain text enters the document."""
    USER, PET = 71, 72

    def __init__(self):
        super().__init__()
        self.setObjectName("transcript")
        self.setAccessibleName("本次对话")
        self.setReadOnly(True)
        self.setAcceptRichText(False)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.document().setDocumentMargin(12)
        self.setMinimumHeight(90)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.mark = water_mark(34)
        self.empty_text = ""

    def sizeHint(self):
        return QSize(256, 116)

    def loadResource(self, kind, name):
        return QByteArray()

    def setSource(self, *args):
        # This widget must never navigate, including via pasted file URLs.
        return None

    def appendPlainText(self, text):
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.End)
        if not self.document().isEmpty():
            cursor.insertBlock(QTextBlockFormat(), QTextCharFormat())
        cursor.insertText(text)
        self._bottom()

    def _bottom(self):
        self.document().documentLayout().documentSize()
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())

    def append_turn(self, question, reply, name, asked=None):
        now = QTime.currentTime().toString("HH:mm")
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.End)
        cursor.beginEditBlock()
        for user, label, text, stamp in ((True, "你", question, asked or now), (False, name, reply, now)):
            alignment = Qt.AlignRight if user else Qt.AlignLeft
            head = QTextBlockFormat()
            head.setAlignment(alignment)
            head.setTopMargin(3 if self.document().isEmpty() else 14)
            head.setBottomMargin(12)
            head.setLeftMargin(4)
            head.setRightMargin(4)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor("#526a8b"))
            small = QFont(self.font())
            small.setPixelSize(12)
            fmt.setFont(small)
            if self.document().isEmpty():
                cursor.setBlockFormat(head)
            else:
                cursor.insertBlock(head)
            cursor.insertText(label + "   " + stamp, fmt)

            body = QTextBlockFormat()
            body.setLeftMargin(92 if user else 14)
            body.setRightMargin(14 if user else 92)
            body.setAlignment(alignment)
            body.setBottomMargin(10)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor("#18365e"))
            normal = QFont(self.font())
            normal.setPixelSize(14)
            fmt.setFont(normal)
            cursor.insertBlock(body)
            cursor.block().setUserState(self.USER if user else self.PET)
            plain = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u2029", "\n")
            cursor.insertText(plain.replace("\n", "\u2028"), fmt)
        cursor.endEditBlock()
        self._bottom()

    def paintEvent(self, event):
        # Draw the rounded backgrounds in document coordinates, then draw the
        # native Qt layout over them. Text never goes through an HTML parser.
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.viewport().rect()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#f7faff"))
        painter.drawRoundedRect(rect, 11, 11)
        if self.document().isEmpty():
            y = rect.center().y()
            font = QFont(self.font())
            if rect.height() >= 125:
                painter.drawPixmap(rect.center().x() - 17, y - 50, self.mark)
            font.setPixelSize(16)
            font.setWeight(QFont.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor("#2b4a75"))
            painter.drawText(QRect(0, y-9, rect.width(), 25), Qt.AlignCenter, "今天想聊点什么？")
            painter.setFont(self.font())
            painter.setPen(QColor("#607998"))
            painter.drawText(QRect(0, y+20, rect.width(), 20), Qt.AlignCenter, self.empty_text)
            painter.end()
            return
        layout = self.document().documentLayout()
        top = self.verticalScrollBar().value()
        painter.translate(0, -top)
        block = self.cursorForPosition(rect.topLeft()).block()
        if block.previous().isValid():
            block = block.previous()
        while block.isValid():
            bounds = layout.blockBoundingRect(block)
            if bounds.top() > top + rect.height() + 12:
                break
            if block.userState() in (self.USER, self.PET):
                outgoing = block.userState() == self.USER
                lines = block.layout()
                width = max((lines.lineAt(i).naturalTextWidth() for i in range(lines.lineCount())), default=1)
                width = min(rect.width()-24, max(24., width) + 26.)
                left = rect.width() - 13 - width if outgoing else 13
                bubble = QRectF(left, bounds.top()-7, width, bounds.height()+14)
                painter.setPen(QPen(QColor("#d9e8ff" if outgoing else "#dfe9f8"), 1))
                painter.setBrush(QColor("#e3efff" if outgoing else "#ffffff"))
                painter.drawRoundedRect(bubble, 12, 12)
            block = block.next()
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette = self.palette()
        ctx.clip = QRectF(rect.translated(0, top))
        if self.textCursor().hasSelection():
            selection = QAbstractTextDocumentLayout.Selection()
            selection.cursor = self.textCursor()
            selection.format.setBackground(self.palette().highlight())
            selection.format.setForeground(self.palette().highlightedText())
            ctx.selections = [selection]
        layout.draw(painter, ctx)
        painter.end()


class ReplyBubble(QFrame):
    """Top-level plain-text popup with room for a shadow on all sides."""
    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        box = QVBoxLayout(self)
        box.setContentsMargins(11, 10, 11, 13)
        self.body = QLabel()
        self.body.setTextFormat(Qt.PlainText)
        self.body.setWordWrap(True)
        self.body.setMaximumWidth(345)
        self.body.setStyleSheet("background:white;color:#173752;padding:11px 15px;"
                                "border:1px solid #cce6fc;border-radius:14px;font-size:15px;")
        soft_shadow(self.body, 13, 2)
        box.addWidget(self.body)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setDuration(160)
        self.fade.setStartValue(0.08)
        self.fade.setEndValue(1.)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)

    def setText(self, text):
        self.body.ensurePolished()
        metrics = self.body.fontMetrics()
        natural = max((metrics.horizontalAdvance(line) for line in text.splitlines()), default=0)
        self.body.setFixedWidth(min(345, max(120, natural + 46)))
        self.body.setText(text)
        self.body.setFixedHeight(min(320, max(43, self.body.heightForWidth(self.body.width()))))
        self.body.setAccessibleName(text)
        self.layout().activate()

    def text(self):
        return self.body.text()

    def show(self):
        self.fade.stop()
        self.setWindowOpacity(.08)
        super().show()
        self.fade.start()

    def hide(self):
        self.fade.stop()
        super().hide()


def preview(path):
    image = QImage(str(path))
    if image.isNull():
        return QIcon()
    # Use the same premultiplied filtering as the desktop renderer.
    image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    return QIcon(QPixmap.fromImage(image.scaled(420, 420, Qt.KeepAspectRatio, Qt.SmoothTransformation)))


class _Tile(QStyledItemDelegate):
    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        box = option.rect.adjusted(5, 5, -5, -5)
        active = index.data(Qt.UserRole + 1)
        hover = bool(option.state & (QStyle.State_MouseOver | QStyle.State_HasFocus))
        wash = QLinearGradient(box.topLeft(), box.bottomLeft())
        wash.setColorAt(0., QColor("#eaf3ff" if active or hover else "#f3f8ff"))
        wash.setColorAt(1., QColor("#fcfdff"))
        painter.setPen(QPen(QColor("#5588eb" if active or hover else "#dce7f7"), 1.6 if active else 1))
        painter.setBrush(wash)
        painter.drawRoundedRect(box, 12, 12)
        if active:
            painter.setPen(QPen(QColor("#c89d46"), 1))
            painter.setBrush(QColor("#fdf6e7"))
            mark = QRect(box.right()-67, box.top()+9, 58, 22)
            painter.drawRoundedRect(mark, 10, 10)
            painter.setPen(QColor("#815914"))
            label = QFont(option.font)
            label.setPixelSize(11)
            painter.setFont(label)
            painter.drawText(mark, Qt.AlignCenter, "使用中")
        icon = index.data(Qt.DecorationRole)
        if icon:
            icon.paint(painter, box.adjusted(10, 32, -10, -42), Qt.AlignCenter)
        painter.setFont(option.font)
        painter.setPen(QColor("#214f9c" if active else "#253e61"))
        painter.drawText(QRect(box.x()+3, box.bottom()-36, box.width()-6, 25),
                         Qt.AlignCenter, index.data(Qt.DisplayRole))
        painter.restore()


class SkinGrid(QListWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("skins")
        self.setAccessibleName("桌宠皮肤，按回车或单击切换")
        self.setViewMode(QListView.IconMode)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWrapping(True)
        self.setMouseTracking(True)
        self.setIconSize(QSize(130, 144))
        self.setItemDelegate(_Tile(self))
        self.setGridSize(QSize(162, 224))
        self.setFixedHeight(224)

    def add_skin(self, role, name, icon):
        item = QListWidgetItem(icon, name, self)
        item.setData(Qt.UserRole, role)
        item.setToolTip("切换为" + name)
        item.setTextAlignment(Qt.AlignCenter)

    def select_active(self, role):
        for i in range(self.count()):
            item = self.item(i)
            active = item.data(Qt.UserRole) == role
            item.setData(Qt.UserRole+1, active)
            item.setData(Qt.AccessibleTextRole, item.text() + ("，使用中" if active else ""))
            if active:
                self.setCurrentItem(item)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = max(1, self.viewport().width())
        columns = max(1, min(4, self.count(), width // 150))
        # IconMode wraps at x + tileWidth >= viewport.width(), even when equal.
        grid = QSize(max(1, (width - 1) // columns), 224)
        if grid != self.gridSize():
            self.setGridSize(grid)
            for i in range(self.count()):
                self.item(i).setSizeHint(grid)
            self.setFixedHeight(224 * max(1, (self.count() + columns - 1) // columns))
