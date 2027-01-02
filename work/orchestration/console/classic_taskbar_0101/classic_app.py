import asyncio,os,sys,ctypes
from pathlib import Path
from panels import *
from conversation_ui import Brief, Conversation, Draft, ReplyBubble, SkinGrid, preview
from classic_speech import Speech
from speak_panel import VoicePanel
from qq_panel import QQPanel
from cosy_client import engine
from api_backend import Store,call,Problem
from render.controller import Renderer
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage,QPixmap
from preview_local_looks import reviewed,LocalLooks,LOCAL_PRESETS,SOURCE
from appearance import Appearance
from preview_signals import Event
from console_ports import PortRunner, UnavailableConsolePorts
from new_pages import ExtendedPages, _disabled_btn, _wrap_label

ROOT=Path(__file__).resolve().parents[4]
ICON = Path(__file__).with_name("furina.ico")


def desktop_icon():
    """Use the same original multi-resolution portrait for all Windows surfaces."""
    icon = QIcon(str(ICON))
    if icon.pixmap(16, 16).isNull():
        icon = QIcon(str(SOURCE / "furina.ico"))
    return icon


TITLE='芙宁娜控制台 · 日用版 r3.15'
def set_line_exact(field,text):
    # Qt limits QLineEdit by UTF-16 code units, not Python characters.
    if any(c in text for c in "\r\n\u2028\u2029\0"):return False
    try:
        if len(text.encode("utf-16-le"))>field.maxLength()*2:return False
    except UnicodeError:
        return False
    before=field.text()
    field.setText(text)
    if field.text()==text:return True
    field.setText(before)
    return False


class DesktopPet(Renderer):
    locked=False
    def prepare(self,movie,extent):
        frame=movie.currentImage()
        if frame.isNull() or not frame.hasAlphaChannel():
            raise ValueError('bad frame')
        logical=frame.size().scaled(QSize(extent,extent),Qt.KeepAspectRatio)
        ratio=self.devicePixelRatioF()
        physical=logical*ratio
        # Filter premultiplied colours so transparent GIF pixels cannot bleed.
        frame=frame.convertToFormat(QImage.Format_ARGB32_Premultiplied)
        image=QPixmap.fromImage(frame.scaled(physical,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))
        image.setDevicePixelRatio(ratio)
        return image,logical

    def present(self,prepared):
        # Windows layered windows use pixel alpha for hit testing. A new binary
        # window region each frame clips soft edges and repaints the desktop.
        self.image,logical=prepared
        if self.size()!=logical:self.setFixedSize(logical)
        self.frames+=1
        self.update()

    def mouseMoveEvent(self,e):
        if not self.locked:super().mouseMoveEvent(e)
    def set_skin(self,skin):
        return self.install(skin,self.visual)
    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            self.menu.popup(e.globalPosition().toPoint())
        else:super().mousePressEvent(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:
            super().mouseReleaseEvent(e)
            self.saved(self.pos())
    def mouseDoubleClickEvent(self,e):
        self.open_panel()
    def moveEvent(self,e):
        super().moveEvent(e)
        if hasattr(self,'bubble'):self.align()
    def align(self):
        b = self.bubble
        screen = QApplication.screenAt(self.frameGeometry().center()) or self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        x = self.frameGeometry().center().x() - b.width() // 2
        y = self.y() - b.height() + 3
        if y < area.top() and self.geometry().bottom() + b.height() <= area.bottom():
            y = self.geometry().bottom() - 3
        b.move(max(area.left(), min(x, area.right() - b.width() + 1)),
               max(area.top(), min(y, area.bottom() - b.height() + 1)))

    def say(self, text, seconds):
        b = self.bubble
        b.setText(text[:180] + ('…' if len(text) > 180 else ''))
        b.adjustSize()
        self.align()
        b.show()
        self.expire_bubble.start(seconds * 1000)


class WaitingPet(DesktopPet):
    """Keep the normal Qt host and tray. Only launch installs a movie."""
    def set_skin(self, skin):
        if self.movie is not None:
            return super().set_skin(skin)
        self.skin = skin
        return True

    def launch(self):
        if self.closed:
            return False
        if self.movie is not None:
            return True
        try:
            return super().set_skin(self.skin)
        except (ValueError, RuntimeError, OSError, IndexError):
            return False

    def set_extent(self, value):
        if self.movie is None:
            self.extent = self.valid_extent(value)
        else:
            super().set_extent(value)

    def closeEvent(self, event):
        if self.movie is None:
            self.closed = True
            self.clock.stop()
            QWidget.closeEvent(self, event)
        else:
            super().closeEvent(event)


SKIN_NAMES = {"look-fufu": "芙宁娜", "look-march": "三月", "look-summer": "芙宁娜 · 猫耳夏日"}


def skin_name(role):
    return SKIN_NAMES.get(role) or LOCAL_PRESETS.get(role, ("自定义皮肤",))[0]


class Window(QMainWindow, Layout, Speech, VoicePanel, QQPanel, ExtendedPages):
    def __init__(self, store, loop, looks, roles, ports=None):
        super().__init__()
        self.store, self.loop, self.looks, self.roles = store, loop, looks, roles
        self.ports = ports if ports is not None else UnavailableConsolePorts()
        self.port_runner = PortRunner(self, self.loop)
        self.history = []
        self._reference_boundary=0
        self.busy = self.busy_kind = None
        self._request_generation = 0
        self._reading_task = None
        self.shutdown = False
        self.name = "芙宁娜"
        self.setWindowTitle(TITLE)
        self.setWindowIcon(desktop_icon())
        QApplication.setWindowIcon(self.windowIcon())
        self.setMinimumSize(780, 520)
        area = QApplication.primaryScreen().availableGeometry()
        self.resize(min(980, max(780, area.width() - 24)), min(734, max(520, area.height() - 64)))
        d = store.data
        self.pet = WaitingPet(looks.load(roles[d["skin"]]), d["size"])
        self.pet.setWindowTitle("芙宁娜桌宠 · 日用版 r3.15")
        self.pet.setWindowOpacity(max(1, d["opacity"]) / 100)
        self.appearance = Appearance()
        self.appearance.attach(self.pet)
        self.pet.bubble = ReplyBubble()
        self.pet.expire_bubble = QTimer(self)
        self.pet.expire_bubble.setSingleShot(True)
        self.pet.expire_bubble.timeout.connect(self.pet.bubble.hide)
        self.pet.open_panel = self.reveal
        self.pet.saved = self._save_position
        self.pet.menu = QMenu(self)
        self.pet.menu.addAction("打开控制台", self.reveal)
        self.pet.menu.addAction("游戏日常", lambda: self.jump(11))
        self.pet.menu.addAction("长期记忆", self.open_book)
        self.pet.menu.addAction("找回桌宠", self.restore)
        self.pet.menu.addAction("停止朗读", self._stop_reading)
        self.pet.menu.addAction("陪伴与提醒", lambda: self.jump(12))
        self.pet.menu.addAction("任务与权限", lambda: self.jump(13))
        self.pet.menu.addAction("系统与诊断", lambda: self.jump(14))
        self.pet.menu.addAction("全局急停", lambda: (self.jump(13), self._tasks_emergency(True)))
        self.pet.menu.addSeparator()
        self.pet.menu.addAction("全部退出", self.exit_all)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setContextMenu(self.pet.menu)
        self.tray.setToolTip(TITLE)
        self.tray.activated.connect(lambda why: self.reveal() if why in (
            QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)

        # Page indices are part of the speech/hotkey and Connection interfaces.
        self.pages = [PAGES[i] for i in (0, 2, 6, 4, 5, 3)] + [
            ("mic", "语音输入"), PAGES[7], PAGES[8], ("qq", "QQ 与通知"), ("about", "声明"), ("games", "游戏日常"),
            ("companion", "陪伴与提醒"), ("tasks", "任务与权限"), ("system", "系统与诊断")]
        central = QWidget()
        central.setObjectName("canvas")
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self._mk_side(outer)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.setup_speech()
        self.chat_api = Connection(self)
        self.tts = Connection(self, True)
        pages = [self.home(), self.appearance_page(), self.skin_page(), [self.chat_api], self.role_page(),
                 self.sound_page(), self.input_page(), self.bubble_page(), self.keys_page(), self.qq_page(),
                 self.about()]
        from game_panel import GamePanel
        self.games = GamePanel(self.store.folder)
        self.memory_timer=QTimer(self)
        self.memory_timer.setSingleShot(True)
        self.memory_timer.setInterval(280)
        self.memory_timer.timeout.connect(self._preview_memory)
        self.edit.textChanged.connect(self.memory_timer.start)
        pages.append([self.games, self._build_daily_handover_card()])
        pages.extend([self.companion_page(), self.tasks_page(), self.system_page()])
        self._resolve_plan_shortcut()
        self.muted.toggled.connect(self.update_read_status)
        self.autoread.toggled.connect(self.update_read_status)
        self.volume.changed.connect(self.update_read_status)
        self.voice_pick.currentIndexChanged.connect(self.update_read_status)
        self.update_read_status()
        for cards, meta in zip(pages, self.pages):
            self.stack.addWidget(self._shell(cards, meta))
        self.nav.pageChanged.connect(self.change_tab)
        self.sendkey = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.sendkey.setKeys([QKeySequence("Ctrl+Return"), QKeySequence("Ctrl+Enter")])
        self.sendkey.activated.connect(lambda: self.send() if self.nav.currentRow() == 0 else None)
        self.position()
        app = QApplication.instance()
        app.screenRemoved.connect(self._screens_changed)
        app.screenAdded.connect(self._screens_changed)
        self._footer()
        self.refresh()

    def _footer(self):
        if QSystemTrayIcon.isSystemTrayAvailable() and not self.tray.icon().isNull():
            self.footer.setText("关闭窗口后驻留托盘")
        else:
            self.footer.setText("没有系统托盘\n关闭窗口将全部退出")

    def _screens_changed(self, *_):
        if self.shutdown:
            return
        self.position()
        if self.isVisible() and not QApplication.screenAt(self.frameGeometry().center()):
            area = QApplication.primaryScreen().availableGeometry()
            self.move(area.center() - self.rect().center())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "visible_btn"):
            return
        compact = self.width() < 895
        # The original sidebar is 216 px. At small widths preserve the
        # available space for the existing compact controls and long labels.
        self.side.setFixedWidth(max(159, min(216, self.width() - 711)))
        self.edit.setFixedHeight(49 if self.height() < 610 else 65)
        for field in (getattr(self,'persona',None),getattr(self,'notes',None)):
            if field is not None:field.setFixedHeight((78 if self.height()<610 else 130) + (12 if field is self.notes else 0))
        self.find_btn.setText("找回" if compact else "找回位置")
        for control in (self.visible_btn, self.find_btn, self.skin_btn, self.model_btn):
            if control.property("compact") != compact:
                restyle(control, compact=compact)
        self._visibility_text()

    def jump(self, n):
        self.reveal()
        self.nav.setCurrentRow(n)
        self.stack.widget(n).sc.verticalScrollBar().setValue(0)

    def _preview_memory(self):
        if self.shutdown or self.nav.currentRow()!=0:return
        query=self.edit.toPlainText().strip()
        self.role_desk.refresh()
        b=self.role_desk.book
        if b.mode(self.store.chat())=='dialogue' or not b.info or b.error or not 1<len(query)<=100 or query.startswith(('!', '/', '查记忆','查人设','查背景','查旧对话','查我的记忆','记住','记一下')):
            return
        try:
            if b.index('lore').search(query,automatic=True,limit=1):
                self.memory_link.setText('查看相关背景')
                self.memory_link.setToolTip('在本机预览相关资料，不发送草稿。')
        except Exception:
            self.memory_link.setText('记忆 · 待检查')

    def show_reference(self, hit=None):
        self.last_reference=None
        self.reference_link.hide()
        if hit is None:return
        book=self.role_desk.book
        self.last_reference=(book.role,tuple((x.source,x.key) for x in hit.entries))
        self.reference_link.setText("本次参考" if hit.additional else
                                    ("本次背景" if hit.source=="lore" else "本次记忆"))
        self.reference_link.setToolTip("查看上次回复随问题发送的资料。不会再次请求模型。")
        self.reference_link.show()

    def inspect_reference(self):
        from PySide6.QtWidgets import QDialog,QPlainTextEdit,QVBoxLayout
        b=self.role_desk.book
        if not self.last_reference:return
        role,entries=self.last_reference
        texts=[]
        if b.role==role:
            try:
                for source,key in entries:
                    text=b.resolve_reference(key,source,self.store.chat())
                    if not text:break
                    caption={'lore':'角色背景','archive':'旧对话 · 说话人未核实'}.get(source,'手记')
                    texts.append(caption+'\n'+text)
            except Exception:texts=[]
        if len(texts)!=len(entries):
            self.show_reference()
            self.hint.setText("资料或引用权限已经变化，请到「长期记忆」核对。")
            return
        dialog=QDialog(self)
        dialog.setWindowTitle("上次回答随问题发送的资料")
        dialog.resize(500,306)
        layout=QVBoxLayout(dialog)
        layout.addWidget(message("下面是发给模型的片段。聊天记录不等于已确认的事实。"))
        view=QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText('\n\n'.join(texts))
        layout.addWidget(view)
        bar=QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button("去长期记忆",dialog.accept,"ghost"))
        bar.addWidget(button("关闭",dialog.reject,"primary"))
        layout.addLayout(bar)
        if dialog.exec()==QDialog.Accepted:
            self.open_book()
            first=entries[0][0]
            self.role_desk.choose_source(first if first in ('archive','lore') else 'notes')
        dialog.deleteLater()

    def open_book(self):
        query=self.edit.toPlainText().strip() if self.memory_link.text()=='查看相关背景' else ''
        self.jump(4)
        self.role_desk.open(1)
        if query:
            self.role_desk.choose_source('lore')
            if set_line_exact(self.role_desk.query,query):self.role_desk.search()
        self.role_desk.query.setFocus()

    def goto_chat(self):
        self.nav.setCurrentRow(0)
        self.stack.widget(0).sc.verticalScrollBar().setValue(0)
        self.edit.setFocus()

    def change_tab(self, n):
        self.leave_local_input()
        self.stack.setCurrentIndex(n)
        if n == 4:
            self.role_desk.refresh()
        if n == 0:
            self.refresh()

    def reveal(self):
        self._footer()
        self.showNormal()
        self._screens_changed()
        self.raise_()
        self.activateWindow()

    def home(self):
        strip = Card()
        strip.setObjectName("heroCard")
        strip.box.setContentsMargins(15, 13, 15, 13)
        self.thumb = QLabel()
        self.thumb.setFixedSize(42, 48)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.look_name = Brief()
        self.look_name.setObjectName("label")
        self.visual_btn = button("大小与不透明度", lambda: self.nav.setCurrentRow(1), "visualShortcut")
        self.visual_btn.setIcon(nav_glyph("palette"))
        self.visual_btn.setIconSize(QSize(14, 14))
        self.visual_btn.setAccessibleName("调整桌宠大小与不透明度")
        self.visual_btn.setToolTip("打开外观，调整大小与不透明度")
        look = QVBoxLayout()
        look.setSpacing(2)
        look.addWidget(self.look_name)
        look.addWidget(self.visual_btn, 0, Qt.AlignLeft)
        model = QVBoxLayout()
        model.setSpacing(3)
        self.active = Brief()
        self.active.setObjectName("label")
        self.model_badge = QLabel()
        model.addWidget(self.active)
        model.addWidget(self.model_badge, 0, Qt.AlignLeft)
        self.visible_btn = button("启动桌宠", self.toggle, "primary")
        self.find_btn = button("找回位置", self.restore)
        self.find_btn.setToolTip("恢复 360 像素和 100% 不透明度，移回主屏")
        self.find_btn.setAccessibleName("恢复大小和位置")
        self.skin_btn = button("换肤", lambda: self.nav.setCurrentRow(2))
        self.model_btn = button("配置模型", lambda: self.nav.setCurrentRow(3), "primary")
        controls = QHBoxLayout()
        controls.setSpacing(6)
        controls.addWidget(self.thumb)
        controls.addLayout(look, 5)
        controls.addLayout(model, 7)
        for widget in (self.visible_btn, self.find_btn, self.skin_btn, self.model_btn):
            controls.addWidget(widget)
        strip.box.addLayout(controls)

        chat = self.chat_card = Card("对话")
        chat.box.setContentsMargins(14, 13, 14, 12)
        chat.box.setSpacing(9)
        self.last_reference = None
        self.reference_link = button("查看本次引用", self.inspect_reference, "ghost")
        self.reference_link.hide()
        chat.header.addWidget(self.reference_link)
        self.memory_link = button("记忆 · 本机", self.open_book, "ghost")
        chat.header.addWidget(self.memory_link)
        scope = QLabel("最近 8 轮")
        scope.setObjectName("sub")
        chat.header.addWidget(scope)
        self.transcript = Conversation()
        chat.box.addWidget(self.transcript, 1)
        composer = QFrame()
        composer.setObjectName("composer")
        box = QVBoxLayout(composer)
        box.setContentsMargins(9, 6, 9, 9)
        box.setSpacing(4)
        self.edit = Draft(composer)
        box.addWidget(self.edit)
        self.record = QPushButton(nav_glyph("mic"), "按住说话")
        self.record.setIconSize(QSize(17, 17))
        self.record.setToolTip("鼠标松开只转草稿。小键盘 + 和 Enter 同时按住，松开任一键发送。Esc 取消。")
        self.record.pressed.connect(self.start_record)
        self.record.released.connect(self.release_button_record)
        self.listen_btn = button("听回复", self.read_last)
        self.listen_btn.setToolTip("用语音页选中的音色朗读，开启分段时电脑最多 500 字，角色音色整段最多 160 字")
        self.stop_btn = button("停止", self.cancel)
        self.stop_btn.setToolTip("取消录音、转写或当前请求，也可停止朗读")
        self.clear_btn = button("清空对话",lambda:self.reset_chat(keep_draft=True),"ghost")
        self.clear_btn.setToolTip("只清空本次聊天。保留未发送的草稿、角色记忆和 QQ 对话。")
        self.send_btn = button("发送", self.send, "primary")
        self.send_btn.setMinimumWidth(80)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        for widget in (self.record, self.listen_btn, self.stop_btn, self.clear_btn):
            bar.addWidget(widget)
        bar.addStretch()
        bar.addWidget(self.send_btn)
        box.addLayout(bar)
        chat.box.addWidget(composer)
        self.hint = message("按住小键盘 + 和 Enter，松开任一键发送。鼠标按住说话只转草稿。")
        self.hint.setAccessibleName("对话提示")
        chat.box.addWidget(self.hint)

        options = QWidget()
        line = QHBoxLayout(options)
        line.setContentsMargins(3, 0, 3, 0)
        self.home_preview = button("试听声音", self.home_demo)
        line.addWidget(self.home_preview)
        self.home_read=button("自动朗读",self.toggle_read)
        self.home_read.setAccessibleName("切换电脑端自动朗读")
        line.addWidget(self.home_read)
        line.addWidget(button("语音设置", lambda: self.nav.setCurrentRow(5)))
        line.addWidget(button("游戏日常", lambda: self.nav.setCurrentRow(11)))
        self.qq_home = Brief()
        self.update_qq_status("未开启")
        self.qq_home.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        line.addWidget(self.qq_home, 1)
        line.addWidget(button("QQ 与通知", lambda: self.nav.setCurrentRow(9)))
        self.home_runtime_card = self._build_home_runtime_card()
        return [strip, chat, options, self.home_runtime_card]

    def update_read_status(self,*_):
        if not hasattr(self,'autoread'):return
        muted=self.muted.isChecked() or not self.volume.value()
        self.home_read.setText('电脑已静音' if muted else '自动朗读 · 开' if self.autoread.isChecked() else '自动朗读 · 关')
        self.home_read.setToolTip('打开语音页调整音量与静音' if muted else
            '点击切换电脑自动朗读。'+('回复文字将发送到语音 API。' if self.voice_pick.currentData()=='api' else
            '使用本机音色。')+'不会更改 QQ 语音设置。')

    def toggle_read(self):
        if self.muted.isChecked() or not self.volume.value():
            self.nav.setCurrentRow(5)
            QTimer.singleShot(0,lambda:self.stack.widget(5).sc.ensureWidgetVisible(self.muted))
            return
        previous=self.autoread.isChecked()
        self.autoread.toggle()
        self.update_read_status()
        if previous==self.autoread.isChecked():
            self.hint.setText('未能更改自动朗读，请到语音页检查设置。')
        else:
            self.hint.setText('电脑将自动朗读新回复。' if not previous else '已关闭自动朗读。仍可点「听回复」。')

    def home_demo(self):
        self.speak(self.sample.text(), self.hint)

    def update_qq_status(self, text):
        self.qq_home.setText("QQ · " + text)

    def appearance_page(self):
        c = Card("大小和不透明度", "启动前可以预设外观，启动后拖动滑块即时预览。0% 会隐藏桌宠。")
        d = self.store.data
        self.extent = Slider("桌宠大小", 10, 1000, d["size"], note="像素")
        self.alpha = Slider("不透明度", 0, 100, d["opacity"], "%")
        for slider in (self.extent, self.alpha):
            c.box.addWidget(slider)
            slider.changed.connect(self.apply_visual)
        self.visual_state = message()
        c.box.addWidget(self.visual_state)
        a = Card("位置与置顶", "按住桌宠拖动即可移动。找回时会将桌宠移回主屏，并恢复 360 像素和 100% 不透明度。")
        self.pinned = Tick("保持桌宠置顶")
        self.pinned.setChecked(d["pinned"])
        self.pinned.toggled.connect(self.pin)
        if not d["pinned"]:
            self.pet.setWindowFlag(Qt.WindowStaysOnTopHint, False)
        self.locked = Tick("锁定位置")
        self.pet.locked = d.get("locked", False)
        self.locked.setChecked(self.pet.locked)
        self.locked.toggled.connect(self.lock)
        row(a, self.pinned, self.locked, None, button("找回桌宠", self.restore, "primary"))
        row(a, _disabled_btn("屏幕内随机移动（后续）", "pet.move 属于后续轮次，锁定位置时禁用且不会移出可用屏幕。"), None)
        return [c, a]

    def _check_preference(self, control, key, value, status):
        try:
            self.store.save(**{key: value})
        except OSError:
            with QSignalBlocker(control):
                control.setChecked(not value)
            status.setText("设置未保存，请检查当前用户配置目录的写入权限后重试。")
            return False
        return True

    def lock(self, on):
        if self._check_preference(self.locked, "locked", on, self.visual_state):
            self.pet.locked = on

    def pin(self, on):
        if not self._check_preference(self.pinned, "pinned", on, self.visual_state):
            return
        visible = self.pet.isVisible()
        self.pet.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        if visible:
            self.pet.show()
        self.position()

    def _save_position(self, pos):
        if not self.pet.locked:
            try:
                self.store.save(pos=[pos.x(), pos.y()])
            except OSError:
                self.visual_state.setText("位置未保存，请检查配置目录的写入权限后重新拖动。")

    def position(self):
        p = self.pet
        screen = QApplication.primaryScreen()
        loc = self.store.data.get("pos")
        if not (isinstance(loc, (list, tuple)) and len(loc) == 2 and
                all(type(v) is int and abs(v) < 2**30 for v in loc)):
            loc = None
        saved_screen = QApplication.screenAt(QPoint(*loc)) if loc else None
        screen = saved_screen or screen
        if screen is None:
            return
        g = screen.availableGeometry()
        if saved_screen is None:
            loc = [g.right() - p.width() - 24, g.bottom() - p.height() - 24]
        p.move(max(g.left(), min(loc[0], g.right()-p.width()+1)),
               max(g.top(), min(loc[1], g.bottom()-p.height()+1)))
        if p.bubble.isVisible():
            p.align()

    def restore(self):
        self.extent.set_value(360)
        self.alpha.set_value(100)
        if self.apply_visual(reset_pos=True):
            if self.pet.movie is None:
                self.visual_state.setText("已恢复默认外观。在「常规」点「启动桌宠」即可显示。")
                return
            self.visual_state.setText("已找回桌宠。大小 360 像素，不透明度 100%，位置在主屏。")
            self.hint.setText("桌宠已回到主屏。需要调节大小或不透明度，请点「外观」。")
        else:
            self.hint.setText(self.visual_state.text())

    def apply_visual(self, *args, reset_pos=False):
        size, alpha = self.extent.value(), self.alpha.value()
        old_size, old_alpha = self.store.data["size"], self.store.data["opacity"]
        ok = self.appearance.apply(self.appearance.rev, size, max(1, alpha)) == "ok"
        if ok:
            try:
                self.store.save(size=size, opacity=alpha, **({"pos": None} if reset_pos else {}))
            except OSError:
                self.appearance.apply(self.appearance.rev, old_size, max(1, old_alpha))
                ok = False
        if not ok:
            self.visual_state.setText("外观设置未生效。请检查配置目录权限后点「找回桌宠」。")
            self.extent.set_value(old_size)
            self.alpha.set_value(old_alpha)
            return False
        if self.pet.movie is not None:
            self.pet.setVisible(alpha > 0)
        if not alpha:
            self.pet.bubble.hide()
        self.position()
        self.refresh()
        return True

    def after_pet_launch(self):
        self.enable_ptt()
        self.restore_qq()
        self.prime_on_launch()

    def toggle(self):
        if self.pet.movie is None:
            if self.shutdown:
                return
            if not self.alpha.value():
                self.alpha.set_value(100)
                if not self.apply_visual():
                    self.hint.setText(self.visual_state.text())
                    return
            if not self.pet.launch():
                self.hint.setText("桌宠未启动。请在「皮肤」换一张立绘，再点「启动桌宠」。")
                return
            self.position()
            self.pet.show()
            self.refresh()
            self.hint.setText("桌宠已启动。同时按住小键盘 + 和 Enter，听到提示音后说话，松开任一键发送。")
            self.after_pet_launch()
            return
        if not self.alpha.value():
            self.alpha.set_value(100)
            if not self.apply_visual():
                self.hint.setText(self.visual_state.text())
            return
        self.pet.setVisible(not self.pet.isVisible())
        if self.pet.isVisible():
            self.position()
        else:
            self.pet.bubble.hide()
        self.refresh()

    def skin_page(self):
        c = Card("选择皮肤", "单击立绘即可换肤。仅改变桌宠外观，保留基础人设、背景资料和当前对话。")
        self.skins = SkinGrid()
        self.skin_icons = {}
        for role, sid in self.roles.items():
            try:
                icon = preview(self.looks.load(sid).idles[0])
            except (ValueError, RuntimeError, OSError, IndexError, KeyError):
                icon = QIcon()
            self.skin_icons[role] = icon
            self.skins.add_skin(role, skin_name(role), icon)
        self.skins.itemClicked.connect(lambda item: self.switch(item.data(Qt.UserRole)))
        self.skins.itemActivated.connect(lambda item: self.switch(item.data(Qt.UserRole)))
        c.box.addWidget(self.skins)
        self.skin_state = message()
        c.box.addWidget(self.skin_state)
        return [c, self._build_preset_card()]

    def switch(self, role):
        current = self.store.data["skin"]
        if role == current:
            self.refresh()
            return
        try:
            skin = self.looks.load(self.roles[role])
            if not self.pet.set_skin(skin):
                raise ValueError("unavailable skin")
            try:
                self.store.save(skin=role)
            except OSError:
                self.pet.set_skin(self.looks.load(self.roles[current]))
                raise
        except (KeyError, ValueError, OSError, RuntimeError):
            self.skins.select_active(current)
            self.skin_state.setText("未能切换皮肤。请检查皮肤文件和配置目录后重试。")
            return
        self.position()
        self.refresh()

    def _visibility_text(self):
        d = self.store.data
        shown = self.pet.isVisible()
        waiting = self.pet.movie is None
        self.find_btn.setVisible(not waiting)
        if waiting:
            self.visible_btn.setText("启动桌宠")
            self.visible_btn.setAccessibleName("启动桌宠")
            self.visual_btn.setText(f"未启动 · {d['size']}px")
            self.visual_btn.setToolTip("可先调整大小和不透明度。设置会在启动桌宠时生效。")
            return
        if self.visible_btn.objectName() == "primary":
            self.visible_btn.setObjectName("")
            restyle(self.visible_btn)
        self.visible_btn.setText(("隐藏" if shown else "显示") + ("" if self.width() < 895 else "桌宠"))
        self.visible_btn.setAccessibleName("隐藏桌宠" if shown else "显示桌宠")
        state = "可见" if shown else "已隐藏"
        self.visual_btn.setText(f"{state} · {d['size']}px · {d['opacity']}%")
        self.visual_btn.setToolTip("打开外观，调整大小与不透明度" if shown else
                                   "点「显示」恢复可见，或点「找回」恢复默认大小和位置")

    def refresh(self):
        if not hasattr(self, "skin_state"):
            return
        d = self.store.data
        skin = d["skin"]
        name = skin_name(skin)
        self.skins.select_active(skin)
        self.skin_state.setText("正在使用 " + name + ("。桌宠已隐藏，去常规页点「显示」即可查看。" if not self.pet.isVisible() else "。"))
        self.thumb.setPixmap(self.skin_icons[skin].pixmap(QSize(42, 48), self.devicePixelRatioF()))
        self.look_name.setText(name)
        self._visibility_text()
        if self.pet.movie is None:
            self.skin_state.setText(f"已选择 {name}。在「常规」点「启动桌宠」后显示。")
            self.visual_state.setText("桌宠未启动。可以先调整外观，启动时生效。" if d["opacity"] else
                                      "不透明度为 0%。点「启动桌宠」会恢复为 100%。")
        elif not d["opacity"]:
            self.visual_state.setText("不透明度为 0%，桌宠已隐藏。调高不透明度或点「找回桌宠」即可恢复。")
        elif not self.pet.isVisible():
            self.visual_state.setText("桌宠已临时隐藏。去常规页点「显示」即可恢复。")
        else:
            self.visual_state.setText(f"当前大小 {d['size']} 像素，不透明度 {d['opacity']}%。")
        p = self.store.chat()
        self.active.setText(f"{d['profile']} · {p['model']}" if p else "对话模型")
        kind, status = self.chat_api.active_status()
        badge(self.model_badge, kind, status)
        self.model_btn.setText("模型设置" if p else "配置模型")
        self.model_btn.setObjectName("" if p else "primary")
        restyle(self.model_btn)
        self.transcript.empty_text = ("在下方输入，或按住说话生成草稿。" if p else
                                      "可先写消息，点「配置模型」后草稿会保留。")
        self.transcript.viewport().update()
        if hasattr(self,"role_desk"):
            self.role_desk.refresh()

    def role_page(self):
        from memory_book import Book
        from memory_page_r3 import RoleDesk
        book=Book(self.store.folder,self.store.data)
        self._persona_saved=self.store.data["persona"]
        self._background_saved=book.background
        self._role_shortcuts=[]
        cards=[]
        def editor(title,explain,text,name):
            c=Card(title,explain)
            c.box.setContentsMargins(16,10,16,12)
            c.box.setSpacing(7)
            field=QPlainTextEdit()
            field.setAccessibleName(title)
            field.setPlainText(text)
            field.setTabChangesFocus(True)
            field.setFixedHeight(118)
            mark=QLabel()
            expand=button("展开",lambda:self.expand_role(field),"ghost")
            expand.setAccessibleName("展开"+title)
            save=button("保存"+title,lambda:self.save_part(name),"primary")
            save.setAccessibleName("保存"+title)
            key=QShortcut(QKeySequence("Ctrl+S"),field)
            key.setContext(Qt.WidgetWithChildrenShortcut)
            key.activated.connect(lambda:self.save_part(name))
            self._role_shortcuts.append((key,save))
            for child in (mark,expand,save):c.header.addWidget(child)
            c.box.addWidget(field)
            cards.append(c)
            return field,mark,save
        self.persona,self.persona_count,self.save_persona_btn=editor(
            "基础人设","决定桌宠的身份和说话方式。修改人设会保留当前角色的背景和记忆。",
            self._persona_saved,"persona")
        self.notes,self.background_count,self.save_background_btn=editor(
            "角色背景","记录角色经历和人物关系。对话只取相关段落，展开后可查找全文。",
            self._background_saved,"background")
        self.notes.setPlaceholderText("填写角色的背景资料。")
        self.background=self.notes
        self.save_role_btn=self.save_persona_btn
        self.saved=message()
        cards.append(self.saved)
        self.role_desk=RoleDesk(self,cards,book=book)
        self.persona.textChanged.connect(self._role_notice)
        self.notes.textChanged.connect(self._role_notice)
        self._role_notice()
        return [self.role_desk]

    def expand_role(self,field):
        from PySide6.QtWidgets import QDialog
        from PySide6.QtGui import QTextCursor
        source=field.toPlainText()
        book=self.role_desk.book
        dialog=QDialog(self)
        title=field.accessibleName()
        target="persona" if field is self.persona else "background"
        dialog.setWindowTitle(title)
        dialog.resize(max(580,min(self.width()-32,940)),max(394,min(self.height()-32,760)))
        layout=QVBoxLayout(dialog)
        bar=QHBoxLayout()
        key=QLineEdit()
        key.setClearButtonEnabled(True)
        key.setPlaceholderText("在全文中查找")
        key.setAccessibleName("查找"+title)
        bar.addWidget(key,1)
        body=QPlainTextEdit()
        body.setAccessibleName(title+"全文")
        body.setPlainText(source)
        body.setTabChangesFocus(True)
        status=message("点「保存"+title+"」直接保存。")
        def find():
            if not key.text():return
            if not body.find(key.text()):
                body.moveCursor(QTextCursor.Start)
                if not body.find(key.text()):
                    status.setText("没有找到，请换个关键词。")
                    return
            status.setText("已找到，按回车继续。")
        def commit():
            if not self.role_desk._current_book(book) or field.toPlainText()!=source:
                status.setText("角色或草稿已变化，未覆盖现有内容。")
                return
            if self.save_part(target,body.toPlainText()):dialog.accept()
            else:status.setText(self.saved.text())
        key.returnPressed.connect(find)
        bar.addWidget(button("下一处",find,"ghost"))
        layout.addLayout(bar)
        layout.addWidget(body,1)
        bar=QHBoxLayout()
        bar.addWidget(status,1)
        bar.addWidget(button("取消",dialog.reject,"ghost"))
        bar.addWidget(button("保存"+title,commit,"primary"))
        layout.addLayout(bar)
        for b in dialog.findChildren(QPushButton):b.setAutoDefault(False)
        savekey=QShortcut(QKeySequence("Ctrl+S"),dialog)
        savekey.activated.connect(commit)
        dialog.exec()
        dialog.deleteLater()

    def _role_values(self):
        return self.persona.toPlainText(),self.notes.toPlainText()

    def _dirty_parts(self):
        a,b=self._role_values()
        return [n for n,dirty in (('persona',a!=self._persona_saved),('background',b!=self._background_saved)) if dirty]

    def _role_notice(self):
        a,b=self._role_values()
        dirty=self._dirty_parts()
        for n,text,caption in (("persona",a,self.persona_count),("background",b,self.background_count)):
            badge(caption,'saved' if n in dirty else 'ok',
                  ('待保存' if n in dirty else '已保存')+f" · {len(text):,} 字")
        ready=not self.role_desk.book.error
        self.save_persona_btn.setEnabled(ready)
        self.save_background_btn.setEnabled(ready)
        if not ready:
            self.saved.setText("无法读取本角色资料，已保护原文件。请检查目录或重开控制台。")
        elif not a.strip():
            self.saved.setText("基础人设不能留空。角色背景可单独保存。")
        elif 'persona' in dirty and hasattr(self,'qq_keep') and (self.qq_keep.isChecked() or self._qq_active):
            self.saved.setText("修改基础人设后 QQ 会暂停接收。请在「QQ 与通知」核对后重新开启。")
        elif len(dirty)==2:
            self.saved.setText("两处都有修改。每个保存按钮只保存自己的内容。")
        elif dirty:
            self.saved.setText("在编辑框内按 Ctrl + S，或点击该框右上角的保存按钮。" if self._role_shortcuts[0][0].isEnabled()
                               else "点编辑框右上角的保存按钮，只保存这一栏。")
        else:
            self.saved.setText("查看旧对话或选择回答时参考的资料，请点上方「长期记忆」。")

    def save_role(self):
        """Save the two drafts independently, preserving both if a check fails."""
        for part in self._dirty_parts():
            if not self.save_part(part):return False
        return True

    def save_part(self,part,text=None):
        from memory_book import ROLE_LINK,pinned_role
        desk=self.role_desk
        book=desk.book
        if part not in ('persona','background'):return False
        human=part=='persona'
        field=self.persona if human else self.notes
        title=field.accessibleName()
        current=self._persona_saved if human else self._background_saved
        value=field.toPlainText() if text is None else text
        if not desk._current_book(book) or book.error or desk._memory_editor is not None:
            self.saved.setText("角色或记忆库已变化，未覆盖原文件。请核对后再保存。")
            return False
        if self.busy or self.capturing or self.recognizing:
            self.saved.setText("请先结束本次请求、收音或转写，再保存。草稿保留。")
            return False
        if human and not value.strip():
            self.saved.setText("基础人设不能留空，请填写后再保存。")
            return False
        if not human and current.strip() and not value.strip():
            if QMessageBox.question(self,"清空角色背景？","这会移除当前角色的背景全文。基础人设和长期记忆不变。",
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                self.saved.setText("已取消清空。原背景仍保存在本机。")
                return False
            if not desk._current_book(book) or self._background_saved!=current or self.busy:
                self.saved.setText("保存状态发生变化，未清空。")
                return False
        if value==current:
            if field.toPlainText()!=value:field.setPlainText(value)
            self._role_notice()
            self.saved.setText(title+"已保存，内容没有变化。")
            return True
        try:
            if human:
                updated=dict(self.store.data,persona=value)
                link=pinned_role(updated,book.role)
                self.store.save(**{'persona':value,ROLE_LINK:link})
                self._persona_saved=value
            else:
                book.replace_background(value)
                self._background_saved=value
        except ValueError:
            self.saved.setText("请检查基础人设的格式。" if human else "背景包含控制符或过长。请使用 1 MB 和 12,000 段以内的纯文本。")
            return False
        except Exception:
            self.saved.setText(title+"未保存。请检查本机文件是否被占用或修改，草稿保留。")
            return False
        if field.toPlainText()!=value:field.setPlainText(value)
        had_qq=bool(human and (self.qq_keep.isChecked() or self._qq_active))
        if human:self.on_channel_change()
        else:self.on_book_change()
        self.reset_chat(keep_draft=True)
        desk.close_search()
        desk.refresh()
        self._role_notice()
        other="角色背景" if human else "基础人设"
        rest=("另一栏「"+other+"」仍有修改待保存。") if self._dirty_parts() else "当前角色的长期记忆已保留。"
        self.saved.setText(title+"已保存。"+rest+(" QQ 已暂停，请到「QQ 与通知」核对后重新开启。" if had_qq else ""))
        return True

    def _allow_role_exit(self):
        if not self._dirty_parts():return True
        self.jump(4)
        self.role_desk.open(0)
        choice=QMessageBox.question(self,"角色资料尚未保存","退出前要保存基础人设和角色背景的修改吗？",
                   QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel,QMessageBox.Cancel)
        if choice==QMessageBox.Discard:return True
        return choice==QMessageBox.Save and self.save_role()

    def _volume(self, value):
        try:
            self.store.save(volume=value)
        except OSError:
            self.volume.set_value(self.store.data["volume"])
            self.sound_state.setText("音量未保存，请检查配置目录权限。")

    def mute(self, on):
        if on:
            self._stop_reading()
        if self._check_preference(self.muted, "muted", on, self.sound_state):
            self.sound_state.setText("电脑已静音，QQ 语音不受影响。" if on else "已取消静音。")

    def input_page(self):
        c = Card("按住说话", "同时按住小键盘加号和 Enter，听到开始音再说话。松开任一键，听到结束音后自动转写并发送。")
        self.input_mode = message("当前仅限常规页。点「启动桌宠」后，收起控制台也能用。")
        c.box.addWidget(self.input_mode)
        c.box.addWidget(message("按 Esc 取消收音或转写。一次最长 12 秒，超时只留草稿。两键都松开后可开始下一次。"))
        c.box.addWidget(message("快捷键只发这次说的话，输入框里的草稿会保留。用鼠标按住「按住说话」只转草稿。"))
        c.box.addWidget(message("后台按键也会传给当前窗口。说话前请把光标移出其他软件的聊天框，避免误发加号。"))
        self.input_state = message("就绪 · 等待按键")
        c.box.addWidget(self.input_state)
        row(c, button("回到对话", self.goto_chat, "primary"), None)
        sound = Card("收音提示音", "提示音跟随电脑端音量和静音设置。试听不会打开麦克风。")
        self.cue_status = message()
        row(sound, button("试听开始和结束音", self.preview_cues),
            button("调整音量", lambda: self.jump(5)), None)
        sound.box.addWidget(self.cue_status)
        service = Card("本机识别", "共用 CapsWriter 并修正专名。识别失败时，请检查本机 127.0.0.1 的 6016 服务。Caps Lock 仍用于原来的听写。")
        service.box.addWidget(message("录音只交给本机识别。转写文字按当前桌面对话设置发送，按「长期记忆」中选定的范围参考资料。"))
        diag_card, wake_card = self._build_speech_diag_card()
        return [c, sound, service, diag_card, wake_card]

    def bubble_page(self):
        c = Card("回复气泡", "有新回复时在桌宠旁显示简短文字。完整内容可回到常规页查看。")
        self.bubble_toggle = Tick("显示回复气泡")
        self.bubble_toggle.setChecked(self.store.data["bubble"])
        self.bubble_toggle.toggled.connect(self.bubbles)
        c.box.addWidget(self.bubble_toggle)
        self.seconds = Slider("停留时间", 2, 60, self.store.data["duration"], note="秒")
        self.seconds.changed.connect(self._duration)
        c.box.addWidget(self.seconds)
        self.bubble_state = message()
        row(c, button("预览气泡", self._preview_bubble, "primary"), None, self.bubble_state)
        scenes = Card("六项场景气泡与点击反馈（后续接入）", "总开关加已唤醒、聆听、思考、回复、点击五项分开配置；预览不改正式设置、不写记忆。")
        row(scenes, Tick("已唤醒"), Tick("聆听"), Tick("思考"), None)
        row(scenes, Tick("回复"), Tick("点击反馈"), None)
        row(scenes, _disabled_btn("按场景预览气泡（后续）", "bubble.preview 属于后续轮次，状态结束或异常后回到待机。"), None)
        return [c, scenes]

    def _duration(self, value):
        try:
            self.store.save(duration=value)
        except OSError:
            self.seconds.set_value(self.store.data["duration"])
            self.bubble_state.setText("时长未保存，请检查配置目录权限。")

    def _preview_bubble(self):
        if not self.pet.isVisible():
            self.bubble_state.setText("请先在「常规」点「启动桌宠」。" if self.pet.movie is None else
                                      "桌宠已隐藏，请先在「常规」点「显示」。")
            return
        self.bubble_state.setText("本次预览不会修改气泡开关。")
        self.pet.say("旅行者，今天想聊点什么？", self.seconds.value())

    def bubbles(self, on):
        if self._check_preference(self.bubble_toggle, "bubble", on, self.bubble_state):
            if not on:
                self.pet.bubble.hide()
            self.bubble_state.setText("已开启回复气泡。" if on else "已关闭回复气泡。")

    def keys_page(self):
        c = Card("对话与桌宠", "启动桌宠后，收起控制台仍可按住双键说话。文字发送和记忆指令在常规页使用。")
        layout = QGridLayout()
        layout.setHorizontalSpacing(14)
        layout.setVerticalSpacing(6)
        layout.setColumnStretch(1, 1)
        for i, (title, detail) in enumerate((
            ("Ctrl + Enter", "发送当前草稿"),
            ("小键盘 + 和 Enter", "同时按住，听到提示音后说话，松开任一键发送。"),
            ("查记忆：关键词", "常规页输入这条命令后发送，仅查本机角色背景。"),
            ("记住：内容", "转为记忆草稿，核对保存后生效，不发给模型。"),
            ("Esc", "取消录音或转写"),
            ("Caps Lock", "留给 CapsWriter 听写"),
            ("鼠标", "左键拖动桌宠，双击打开控制台，右键打开菜单。"),
        )):
            key = QLabel(title)
            key.setObjectName("keys")
            layout.addWidget(key, i, 0, Qt.AlignLeft)
            layout.addWidget(message(detail), i, 1)
        c.box.addLayout(layout)
        extra = Card("自定义快捷键", "只在控制台前台生效。每项可设置一组含 Ctrl、Alt 或 Win 的组合键，留空即停用。")
        self.actions = {"打开对话": self.goto_chat, "清空对话": lambda:self.reset_chat(keep_draft=True), "静音": self.muted.toggle,
                        "锁定位置": self.locked.toggle, "显示或隐藏桌宠": self.toggle, "切换置顶": self.pinned.toggle}
        self.bindings = []
        self.edits = {}
        form = QFormLayout()
        form.setVerticalSpacing(8)
        for name in self.actions:
            seq = self.store.data.get("keys", {"打开对话": "Ctrl+O"}).get(name, "")
            edit = QKeySequenceEdit(QKeySequence(seq))
            edit.setAccessibleName(name)
            field = edit.findChild(QLineEdit)
            if field is not None:
                field.setPlaceholderText("按下组合键")
            self.edits[name] = edit
            form.addRow(name, edit)
        extra.box.addLayout(form)
        self.key_info = message()
        row(extra, self.key_info, None, button("保存快捷键", self.save_keys, "primary"))
        self.save_keys(False)
        all14 = Card("14 项动作标识与冲突检测（后续接入）", "保留原有动作标识与键位，不占用 Caps Lock；清空与还原默认只改草稿，先检测冲突再应用。")
        all14.box.addWidget(_wrap_label("动作标识：speak · send · wake · hide_box · clear_text · quiet · mic · lock · show · console · quit · move · pin · mute_all"))
        row(all14,
            _disabled_btn("检测 14 项冲突（后续）", "hotkeys.validate 属于后续轮次，失败保留原绑定。"),
            _disabled_btn("还原默认草稿（后续）", "hotkeys.reset 仅修改草稿，需二次确认应用。"),
            _disabled_btn("清空草稿（后续）", "hotkeys.clear 仅清空草稿并提示受影响动作。"),
            None)
        return [c, extra, all14]

    def _resolve_plan_shortcut(self):
        if hasattr(self,'games'):
            available='Ctrl+S' not in self.store.data.get('keys',{}).values()
            for key,save in self._role_shortcuts:
                key.setEnabled(available)
                save.setToolTip(save.text()+('  Ctrl + S' if available else ''))
            self.games.shortcut.setEnabled(available)
            self.games.save_btn.setToolTip('保存四个账号的设置'+('  Ctrl + S' if available else ''))

    def save_keys(self,write=True):
        keys={}
        for name,field in self.edits.items():
            seq=field.keySequence()
            text=seq.toString()
            if not text:continue
            if (seq.count()!=1 or text in ('Ctrl+Return','Ctrl+Enter') or text in keys.values()
                or not any(mod in text for mod in ('Ctrl+','Alt+','Meta+'))):
                return self.key_info.setText('快捷键冲突或缺少修饰键。请换一组含 Ctrl、Alt 或 Win 的组合键。')
            keys[name]=text
        if write:
            try:
                self.store.save(keys=keys)
            except OSError:
                return self.key_info.setText("快捷键未保存，请检查配置目录的写入权限。")
        for old in self.bindings:
            old.setEnabled(False)
            old.deleteLater()
        self.bindings=[]
        for name,text in keys.items():
            shortcut=QShortcut(QKeySequence(text),self)
            shortcut.activated.connect(self.actions[name])
            self.bindings.append(shortcut)
        self._resolve_plan_shortcut()
        if write:self.key_info.setText('已保存。')

    def about(self):
        version = Card("芙宁娜桌宠", "沿用原控制台的导航、卡片与滑块设计。角色与皮肤素材的权利归各自作者所有。")
        version.header.addWidget(badge(QLabel(), "saved", "日用版 r3.15"))
        changes = Card("版本更新", "控制台使用独立的 Windows 程序图标，方便在任务栏识别。保留经典左栏，私聊和群聊可分别设置语音和表情。")
        sources = Card("开源引用")
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setVerticalSpacing(9)
        for i, (lib, desc) in enumerate((
            ("Python", "PSF"), ("Qt 与 PySide6", "LGPLv3"), ("aiohttp", "Apache 2.0"),
            ("sounddevice", "MIT"), ("CapsWriter", "对接本机语音识别服务"),
            ("CosyVoice", "FunAudioLLM · 源码 Apache 2.0。仅使用本机的 Fun-CosyVoice3-0.5B-2512。"),
            ("PyTorch / Transformers", "PyTorch 2.7.1 · BSD，Transformers 4.51.3 · Apache 2.0。复用 CUDA Graph 和静态缓存。"),
            ("语音来源", "参考录音来自本机旧桌宠。角色素材权利归原权利人。公开对白仅作离线研究对照，不随日用版分发。"),
            ("表情素材", "米游社「原神官方」公开表情中的 12 张芙宁娜静态图。版权归原权利人所有，来源与编号见随版本说明。"),
            ("SnowLuma", "复用本机已部署的 QQ 服务。个人私聊与群聊分开处理，群回复默认关闭。"),
        )):
            grid.addWidget(QLabel(lib), i, 0)
            grid.addWidget(message(desc), i, 1)
        sources.box.addLayout(grid)
        notices = Card("本地声明与资源署名（离线只读）", "无后台与断网时仍可查阅。作者新稿未提供时标为「待提供」，不复制旧程序声明。")
        notices.box.addWidget(_wrap_label("作者确认新稿：待提供 · 版本历史与许可全文入口：待接入 notices.read 本地清单。"))
        return [version, changes, sources, notices]

    def eventFilter(self, obj, event):
        return Speech.eventFilter(self, obj, event)

    def reset_chat(self, keep_draft=False):
        self.cancel()
        self.history.clear()
        self._reference_boundary=0
        self.show_reference()
        self.transcript.clear()
        if not keep_draft:
            self.edit.clear()
        self.pet.bubble.hide()
        self.hint.setText("已清空本次对话，草稿和记忆库未改动。" if keep_draft else "已清空本次对话。")

    def cancel(self):
        self.cancel_preload()
        self._request_generation += 1
        playing = self.audio is not None or self.reading is not None
        self._preview_end.stop()
        self.stop_reading()
        recording = self.cancel_recording()
        if self.busy:
            if self.busy_kind in ("test", "list"):
                self.chat_api.cancel_pending()
                self.tts.cancel_pending()
            self.busy.cancel()
            self.hint.setText({"chat": "已停止生成，草稿仍在。", "voice": "已停止朗读。",
                               "test": "已取消接口测试。", "list": "已取消获取模型列表。"}.get(
                               self.busy_kind, "已取消当前请求。"))
        elif playing and not recording:
            self.hint.setText("已停止朗读。")
        elif not recording:
            self.hint.setText("当前没有录音、生成或朗读任务。")

    def send(self):
        if self.busy or self.recognizing or self.capturing:
            return self.hint.setText("请先结束录音、转写或当前请求，再发送草稿。")
        text = self.edit.toPlainText().strip()
        if text.startswith(("记住：","记住:","记一下：","记一下:")):
            candidate=text[3 if text.startswith("记住") else 4:].strip()
            self.jump(4)
            desk=self.role_desk
            desk.open(2)
            if desk.note.text() or not candidate or not set_line_exact(desk.note,candidate):
                desk.note_hint.setText("请检查已有草稿，或改为 300 字以内的单行内容。原消息已保留，未发送。")
                return
            desk.note_hint.setText("已转为本机草稿。核对后点「保存到本机」。")
            desk.note.setFocus()
            self.edit.clear()
            return
        for command,source in (("查人设","persona"),("查背景","lore"),("查记忆","lore"),("查旧对话","archive"),("查我的记忆","notes")):
            if text==command or text.startswith(tuple(command+x for x in ("：",":"," "))):
                query=text[len(command)+1:].strip()
                self.jump(4)
                desk=self.role_desk
                desk.open(1)
                desk.choose_source(source)
                if not set_line_exact(desk.query,query):
                    desk.clear_results()
                    desk.feedback.show()
                    desk.feedback.setText("请使用不超过 100 字的单行关键词。草稿留在常规页，未发送。")
                    return
                desk.search()
                desk.query.setFocus()
                self.edit.clear()
                return
        if not self.store.chat():
            self.nav.setCurrentRow(3)
            self.chat_api.status.setText("草稿已保留。填写接口地址和模型，测试后点「保存并启用」。" if text else
                                         "请先填写接口地址和模型，测试后点「保存并启用」。")
            return
        if not text:
            return self.hint.setText("请输入消息，或按住说话生成草稿。")
        self._send_chat(text)

    def _voice_draft(self, text, reason):
        if self.edit.toPlainText().strip() != text:
            self.edit.appendPlainText(text)
        self._notice(reason + " 转写已留在常规页草稿。", bubble=True)

    def send_transcript(self, text, target):
        """Never read, replace or submit the current editor as the voice payload."""
        if self.shutdown or not text:
            return
        if not self.store.chat():
            return self._voice_draft(text, "请到「模型」页保存并启用对话模型。")
        if target != self._recipient() or self.busy or self.capturing or self.recognizing:
            return self._voice_draft(text, "当前对话已变化或正忙，未发送。")
        if text.startswith(("记住：", "记住:", "记一下：", "记一下:", "查记忆", "查人设", "查背景", "查旧对话", "查我的记忆")):
            return self._voice_draft(text, "本机记忆指令需先核对，未发送。")
        self.input_state.setText("转写完成，正在请求桌面对话回复。")
        try:
            self._send_chat(text, spoken=True)
        except Exception:
            self._voice_draft(text, "请求未完成。请检查「模型」页。")

    def _send_chat(self, text, *, spoken=False):
        d = self.store.data
        desk=self.role_desk
        desk.refresh()
        profile=self.store.chat()
        prompt=desk.book.persona(d,profile)
        recent=self.history[self._reference_boundary:][-16:]
        content=([dict(role="system",content=prompt)] if prompt else [])+recent+[dict(role="user",content=text)]
        hit,extra=desk.book.context(text,profile)
        if extra:
            content.insert(-1,extra)
        self.prepare_reply_audio()
        self.request(self.store.chat(), "chat", content, self.hint, memory_hit=hit, spoken=spoken)

    def request(self, profile, kind, content, status, testing=False, *, memory_hit=None, spoken=False):
        if kind == "voice" and (self.muted.isChecked() or not self.volume.value()):
            return status.setText("请在语音页取消静音并调高朗读音量，再点「听回复」。")
        if self.busy or self.capturing or self.recognizing:
            return status.setText("请先完成当前请求或录音。")
        status.setText("正在测试…" if testing else "正在合成语音…" if kind == "voice" else "正在等待回复…")
        asked = QTime.currentTime().toString("HH:mm")
        stt_elapsed = getattr(self, "_stt_elapsed", None) if spoken else None
        self.busy_kind = "test" if testing else kind
        self._request_generation += 1
        generation = self._request_generation

        def current():
            return (not self.shutdown and self.busy is asyncio.current_task()
                    and generation == self._request_generation)

        def failed(message):
            if spoken:
                self._voice_draft(content[-1]["content"], message)
            else:
                status.setText(message)

        async def work():
            try:
                began = self.loop.time()
                data = await call(profile, kind, content)
                reply_seconds = self.loop.time() - began
                if not current():
                    return
                if kind == "voice" and (self.muted.isChecked() or not self.volume.value()):
                    return status.setText("当前静音或音量为零。请在语音页调整后重试。")
                if kind == "voice":
                    self.play(data)
                    status.setText("正在朗读。点「停止」结束播放。" if not testing else "语音接口已返回音频。")
                elif testing:
                    status.setText("连接成功。点「保存并启用」后即可回到对话。")
                else:
                    text = content[-1]["content"]
                    self.history.extend([content[-1], dict(role="assistant", content=data)])
                    self._reference_boundary=max(0,self._reference_boundary-max(0,len(self.history)-16))
                    self.history = self.history[-16:]
                    self.transcript.append_turn(text, data, self.name, asked)
                    if spoken:
                        self.input_state.setText("语音消息已收到回复。回到常规页查看。")
                    if not spoken and self.edit.toPlainText().strip() == text:
                        self.edit.clear()
                    if self.store.data["bubble"] and self.pet.isVisible():
                        self.pet.say(data, self.seconds.value())
                    self.show_reference(memory_hit)
                    if memory_hit:
                        try:
                            self.role_desk.book.delivered(memory_hit)
                            labels=[{"archive":"旧对话","lore":"角色背景"}.get(x.source,"手记") for x in memory_hit.entries]
                            status.setText("已回复 · 本次附带"+"和".join(labels)+"。")
                        except Exception:
                            self.role_desk.book.error=True
                            status.setText("已回复。记忆冷却保存失败，已暂停引用。")
                    else:
                        status.setText("已回复。点「听回复」可朗读上条回复。")
                    if self.autoread.isChecked() and not self.muted.isChecked() and self.volume.value():
                        self.speak(data, status, chat_seconds=reply_seconds, recognition=stt_elapsed)
            except asyncio.CancelledError:
                pass  # cancel() has already displayed the specific operation.
            except Problem as exc:
                if current():
                    failed(str(exc))
            except asyncio.TimeoutError:
                if current():
                    failed("请求超时。请检查网络，并到对应的模型或语音页测试接口。")
            except Exception:
                if current():
                    failed("语音合成或播放失败。请到语音页测试接口，并检查音频设备。" if kind == "voice" else
                                   "未收到可用回复。请到模型页测试接口，再发送草稿。")

        self.busy = self.loop.create_task(work())
        self._reading_task = self.busy if kind == "voice" else None
        self.send_btn.setDisabled(True)

        def finished(task):
            if task is self.busy:
                self.busy = self.busy_kind = self._reading_task = None
                self.send_btn.setEnabled(True)
        self.busy.add_done_callback(finished)

    def closeEvent(self, event):
        self.leave_local_input()
        if (not self.shutdown and QSystemTrayIcon.isSystemTrayAvailable()
                and self.tray.isVisible() and not self.tray.icon().isNull()):
            self.hide()
            event.ignore()
        else:
            if not self.shutdown:
                self.exit_all()
            event.accept() if self.shutdown else event.ignore()

    def exit_all(self):
        if self.shutdown:
            return
        if not self._allow_role_exit():return
        if self.games.dirty():
            choice=QMessageBox.question(self,"游戏计划尚未保存","退出前是否保存四个账号的计划？",
                QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel, QMessageBox.Cancel)
            if choice not in (QMessageBox.Save,QMessageBox.Discard):
                self.jump(11)
                return
            if choice==QMessageBox.Save:
                self.games.save()
                if self.games.dirty():
                    self.jump(11)
                    return
        self._closing_app = True
        self.on_channel_change()
        self.shutdown = True
        self.port_runner.cancel_all()
        self.memory_timer.stop()
        self.voice_clock.stop()
        self.stop_resource_watch()
        self.shutdown_ptt()
        self.cancel()
        app = QApplication.instance()
        app.removeEventFilter(self)
        app.screenRemoved.disconnect(self._screens_changed)
        app.screenAdded.disconnect(self._screens_changed)
        self.tray.hide()
        self.pet.expire_bubble.stop()
        self.pet.bubble.close()
        self.pet.close()
        self.hide()
        app.quit()

def run(*,start_pet=False,open_qq=False):
    gate=Event(r'Local\FurinaClassicR3.Open',manual=False,create=True)
    if gate.existed:
        gate.set()
        gate.close()
        return
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS)
    folder=Path(os.environ['LOCALAPPDATA'])/'FurinaPet'/'ClassicR3'
    loop=asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    _,roles,rows=reviewed()
    looks=LocalLooks(rows)
    try:
        panel=Window(Store(folder),loop,looks,roles)
        panel.show()
        if open_qq:panel.nav.setCurrentRow(9)
        if QSystemTrayIcon.isSystemTrayAvailable():panel.tray.show()
        if start_pet and panel.pet.movie is None:
            panel.toggle()
        def tick():
            if gate.ready():panel.reveal()
            if not loop.is_running():
                loop.call_soon(loop.stop)
                loop.run_forever()
        timer=QTimer()
        timer.timeout.connect(tick)
        timer.start(20)
        app.exec()
        timer.stop()
        panel.shutdown_ptt()
        panel.stop_reading()
        loop.run_until_complete(panel.shutdown_qq())
        tasks=asyncio.all_tasks(loop)
        for task in tasks:task.cancel()
        if tasks:loop.run_until_complete(asyncio.gather(*tasks,return_exceptions=True))
        loop.run_until_complete(engine.stop())
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.run_until_complete(loop.shutdown_default_executor())
    finally:
        loop.close()
        asyncio.set_event_loop(None)
        gate.close()
        looks.close()
