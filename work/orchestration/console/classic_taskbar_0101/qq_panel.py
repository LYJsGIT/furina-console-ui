"""One process, one opt-in QQ listener. All callbacks run on the Qt asyncio loop."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from hashlib import sha256
import json

from PySide6.QtCore import Qt, QSignalBlocker
import qq_resume
from PySide6.QtWidgets import QLabel, QLineEdit, QMessageBox, QSizePolicy

from api_backend import call
from panels import ArrowCombo, Card, Tick, _same_model, badge, button, message, row
from qq_candidate import QQBridge, QQError, QQHistory
from qq_candidate._onebot import IDLE_PATH, RESUMED_PATH
from voice_out import synthesize
from away_companion import Away
from memory_page_r3 import ChoiceTabs
from qq_social_ui import SocialPanel
from qq_reaction_ui import ReactionPanel
from qq_reactions import Reactions
from qq_social_session import SocialSession
from qq_candidate._social import Policy


def _role(data):
    """The saved character, never a skin, unsaved editor, contact name or API key."""
    scope=[data.get("persona",""), data.get("notes","")]
    if data.get("role_id","look-fufu")!="look-fufu":
        scope.append(["role_id",data["role_id"]])
    source=json.dumps(scope,ensure_ascii=False)
    return sha256(b"qq-role-v1\0" + source.encode("utf-8")).hexdigest()


def _fixed(text, voice):
    return {
        "你好": "你好呀，旅行者！",
        "在吗": "在呀，我在这里。",
        "试音": "你好，旅行者。能听清我的声音吗？" if voice else "文字回复已接通。想听声音，请开启语音回复。",
        "状态": "基础模式已开启，现在用语音回复。" if voice else "基础模式已开启，现在用文字回复。",
    }.get(text.strip().rstrip("？?。！!"))


def _detail(text=""):
    label = message(text)
    label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    label.setMinimumWidth(0)
    return label


class QQPanel(SocialPanel, ReactionPanel):
    """The host supplies store, loop, shutdown, nav and optionally update_qq_status."""

    def qq_page(self):
        self._qq_bridge = QQBridge(self.store.folder)
        self._qq_epoch = 0
        self._qq_restart = False
        self._resume_pair = None
        self._qq_job = self._qq_drain = self._qq_memory = self._qq_intent = None
        self._qq_active = self._qq_failed = self._qq_closed = False
        self._qq_rest = ("idle", "未开启")
        self._qq_book_scope=None

        link = Card("QQ 连接")
        link.box.setSpacing(6)
        link.box.setContentsMargins(16,12,16,12)
        self.qq_summary = QLabel()
        link.header.addWidget(self.qq_summary, 0, Qt.AlignVCenter)
        self.qq_group_jump = button("群聊设置",self._open_social_settings,"ghost")
        link.header.addWidget(self.qq_group_jump)
        self.qq_sticker_jump = button("AI 表情",self._go_reactions,"ghost")
        link.header.addWidget(self.qq_sticker_jump)
        self.qq_check = button("检查连接", lambda: self._qq_run("check"))
        self.qq_state = _detail("检查连接只核对桌宠 QQ 和你的个人 QQ，不会发消息。")
        self.qq_login = button("桌宠 QQ 登录", self._login_page, "ghost")
        self.qq_login.setToolTip("仅在你点击时打开已核对的本机 SnowLuma 管理页。")
        self._login_job = None
        self._qq_waiting = False
        self.qq_start = button("开启接收", lambda: self._qq_run("start"), "primary")
        self.qq_stop = button("停止接收", self._qq_stop)
        row(link, self.qq_start, self.qq_stop, None, self.qq_check, self.qq_login)
        link.box.addWidget(self.qq_state)

        send = Card("发给我的个人 QQ")
        self.qq_draft = QLineEdit()
        self.qq_draft.setAccessibleName("发给我个人 QQ 的内容")
        self.qq_draft.setPlaceholderText("输入要发送的文字，语音限 160 字")
        send.box.addWidget(self.qq_draft)
        self.qq_send_text = button("发文字", lambda: self._qq_run("text"))
        self.qq_send_voice = button("发语音", lambda: self._qq_run("voice"))
        row(send, self.qq_send_text, self.qq_send_voice, None,
            button("语音设置", lambda: self.nav.setCurrentRow(5), "ghost"))
        self.qq_voice_note = _detail()
        send.box.addWidget(self.qq_voice_note)
        self.qq_send_state = _detail()
        self.qq_send_state.hide()
        send.box.addWidget(self.qq_send_state)

        listen = Card("我的私聊", "只回复你绑定的个人 QQ 发来的文字。接收中也能改，切换时会取消尚未发出的回复。")
        listen.box.setSpacing(7)
        listen.box.setContentsMargins(16,12,16,12)
        self.qq_mode = ChoiceTabs({'basic':'基础模式','chat':'对话模型'}, 'memoryMode')
        self.qq_mode.setAccessibleName("个人私聊回复模式")
        self.qq_mode.setCurrentIndex(0)
        self.qq_voice = Tick("私聊用语音回复")
        self.qq_voice.setToolTip("只影响你的个人私聊。群聊语音在「群聊回复」里单独设置。")
        self.qq_models = button("模型设置", lambda: self.nav.setCurrentRow(3), "ghost")
        row(listen, self.qq_mode, self.qq_voice, self.qq_models).setStretch(0,1)
        self.qq_scope = _detail()
        listen.box.addWidget(self.qq_scope)
        self.qq_persist = Tick("在本机加密保存最近对话")
        self.qq_clear = button("清除此角色的对话", self._qq_forget, "danger")
        row(listen, self.qq_persist, None, self.qq_clear)
        self.qq_refs=Tick("本次私聊也参考桌宠记忆")
        self.qq_refs.setToolTip("由你单独开启，按桌面范围参考角色背景或已确认手记。导入的旧对话和仅本机手记不会发送。")
        self.qq_open_book=button("查看引用范围",lambda:self.open_book(),"ghost")
        row(listen,self.qq_refs,None,self.qq_open_book)
        self.qq_refs.toggled.connect(self._qq_options)
        self.qq_memory_note = _detail()
        listen.box.addWidget(self.qq_memory_note)
        self.qq_keep = Tick("启动桌宠时自动接收 QQ 消息")
        self.qq_keep.setToolTip("下次按已保存的私聊和群聊范围接收。仅打开控制台不会接收。点「停止接收」也会关闭下次自动接收。")
        self.qq_keep_note = _detail()
        link.box.addWidget(self.qq_keep)
        link.box.addWidget(self.qq_keep_note)
        self.away=Away(self,listen)
        row(listen, self.away.expand, None)
        self.qq_reply_state = _detail("停止接收会同时取消下次自动接收。")
        link.box.addWidget(self.qq_reply_state)
        social = self._make_social()
        self._load_resume()
        stickers = self._make_reactions()
        self._accepted_choice = self._private_options()
        self.qq_keep.toggled.connect(self._remember_qq)
        self.qq_mode.currentIndexChanged.connect(self._qq_mode_changed)
        self.qq_mode.currentIndexChanged.connect(self._choice_changed)
        self.qq_voice.toggled.connect(self._choice_changed)
        self.qq_voice.toggled.connect(self._qq_options)
        self.qq_persist.toggled.connect(self._qq_options)
        self.qq_persist.toggled.connect(self._choice_changed)
        self.qq_refs.toggled.connect(self._choice_changed)
        self._qq_options()
        self._qq_refresh()
        return [link, self._build_qq_handover_card(), listen, social, stickers, send]

    def _load_resume(self):
        self._resume_expected = None
        try:
            saved = qq_resume.restore(self.store)
        except Exception:
            self.qq_keep_note.setText("上次的绑定或设置已变化，自动接收已暂停。请核对后重新勾选。")
            self._qq_rest = ("err", "请核对绑定")
            return
        if not saved:
            self.qq_keep_note.setText("只打开控制台不会连接。勾选后，启动桌宠时自动连接。")
            return
        mode, voice, self._resume_pair = saved
        self.qq_mode.setCurrentIndex(self.qq_mode.findData(mode))
        self.qq_voice.setChecked(voice)
        self.qq_keep.setChecked(True)
        self._qq_rest = ("saved", "随桌宠开启")
        self._resume_note()

    def _resume_note(self):
        self.qq_keep_note.setText("已记住回复方式。个人私聊记录、桌宠记忆引用和离席提醒每次单独开启。")

    def _remember_qq(self, checked):
        try:
            if checked:
                pair = qq_resume._config.load()
                if self._qq_active and getattr(self._qq_bridge, '_pair', None) != pair:
                    raise ValueError
                qq_resume.remember(self.store, self.qq_mode.currentData(), self.qq_voice.isChecked(), pair)
                self._resume_pair = pair
            else:
                qq_resume.forget(self.store)
                self._resume_pair = None
        except Exception:
            with QSignalBlocker(self.qq_keep):
                self.qq_keep.setChecked(not checked)
            self.qq_keep_note.setText("保存失败。请检查桌宠 QQ 绑定、模型配置和目录权限。" if checked else
                                      "未能清除自动接收设置。下次启动前，请检查目录权限并重试。")
            return False
        self._qq_rest = ("saved", "随桌宠开启") if checked else ("idle", "未开启")
        if checked:
            self._resume_note()
        else:
            self.qq_keep_note.setText("下次不自动连接。本次仍在接收。" if self._qq_active else "已关闭自动接收。")
        self._qq_refresh()
        return True

    def _private_options(self):
        return (self.qq_mode.currentData(), self.qq_voice.isChecked(),
                self.qq_persist.isChecked(), self.qq_refs.isChecked())

    def _restore_choices(self):
        mode, voice, persist, refs = self._accepted_choice
        for control, value in ((self.qq_voice, voice), (self.qq_persist, persist), (self.qq_refs, refs)):
            with QSignalBlocker(control):
                control.setChecked(value)
        with QSignalBlocker(self.qq_mode):
            self.qq_mode.setCurrentIndex(self.qq_mode.findData(mode))
        self._qq_options()

    def _choice_changed(self, *_):
        if self.shutdown or self._qq_closed or getattr(self,'_closing_app',False):
            return
        fresh = self._private_options()
        if fresh == self._accepted_choice:
            return
        live = self._qq_active or self._qq_intent == 'start' or self._qq_restart
        if (live or self.qq_keep.isChecked()) and fresh[0] == 'chat' and not self.store.chat():
            self._restore_choices()
            self.qq_keep_note.setText('未切换。请先到「模型」页保存并启用对话模型。')
            return
        if live and fresh[3] and not self._qq_reference_scope():
            self._restore_choices()
            self.qq_keep_note.setText('引用未开启。请先点「查看引用范围」选择桌面记忆。')
            return
        if fresh[:2] != self._accepted_choice[:2] and self.qq_keep.isChecked():
            try:
                pair = qq_resume._config.load()
                if pair != self._resume_pair or self._qq_active and pair != getattr(self._qq_bridge,'_pair',None):
                    raise ValueError
                qq_resume.remember(self.store, fresh[0], fresh[1], pair)
            except Exception:
                self._restore_choices()
                self.qq_keep_note.setText('未保存，已恢复原设置。请检查账号绑定、模型、音色或目录权限。')
                return
            self._resume_note()
        self._accepted_choice = fresh
        self._qq_options()
        if live and not self._qq_restart:
            self._qq_cancel("正在应用私聊设置…", restart=True)
        elif not live and not self.qq_keep.isChecked():
            self.qq_keep_note.setText("已选好。点「开启接收」生效，勾选自动接收可记住模式和语音。")

    def restore_qq(self):
        if self.shutdown or self._qq_active or self._qq_job or not self.qq_keep.isChecked():
            return
        try:
            mode, voice, expected = qq_resume.restore(self.store)
            if mode != self.qq_mode.currentData() or voice != self.qq_voice.isChecked():
                raise ValueError
        except Exception:
            self._qq_rest = ("err", "请核对绑定")
            self.qq_keep_note.setText("自动接收已暂停。确认账号、角色和接口后，请重新勾选自动接收。")
            self._qq_refresh()
            return
        # Permission to reconnect does not imply access to saved history or proactive sends.
        self.qq_refs.setChecked(False)
        self.qq_persist.setChecked(False)
        self.away.hello.setChecked(False)
        self.away.games.setChecked(False)
        self.away.voice.setChecked(False)
        self._qq_run("start", expected=expected)

    def _login_page(self):
        if self.shutdown or self._qq_closed or self._login_job:
            return
        async def open_verified():
            from qq_service import manager_verified, MANAGER
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            try:
                ok = await asyncio.to_thread(manager_verified)
                if self.shutdown or self._qq_closed:
                    return
                if not ok:
                    self.qq_state.setText("未找到本机管理页。请先勾选自动接收，再点「开启接收」。")
                    return
                if not QDesktopServices.openUrl(QUrl(f"http://127.0.0.1:{MANAGER}/")):
                    self.qq_state.setText("无法打开浏览器，请检查系统默认浏览器。")
            finally:
                self._login_job = None
        self._login_job = self.loop.create_task(open_verified())

    async def ensure_service(self, expected):
        from qq_service import ensure, LOGIN
        epoch = self._qq_epoch
        def progress(note):
            if not self._qq_live(epoch):
                raise asyncio.CancelledError
            self._qq_waiting = note == LOGIN
            self.qq_state.setText("消息通道尚未就绪。" if self._qq_waiting else "正在检查连接。")
            self.qq_reply_state.setText(note)
            self._qq_refresh()
        try:
            await ensure(expected, progress)
            if self._qq_live(epoch):
                self.qq_state.setText("消息服务已就绪，正在核对桌宠 QQ 和你的个人 QQ。")
        finally:
            if self._qq_live(epoch):
                self._qq_waiting = False

    def _qq_mode_changed(self):
        with QSignalBlocker(self.qq_persist), QSignalBlocker(self.qq_refs):
            self.qq_persist.setChecked(False)
            self.qq_refs.setChecked(False)
        self._qq_options()

    def _qq_options(self):
        data = self.store.data
        api = data.get("speech_source", "cosy3") == "api"
        self.qq_voice_note.setText(
            "点「发语音」会把输入的文字发送给已保存的语音 API。"
            if api else "语音在本机合成。电脑静音不影响手机收到的语音。")
        model = self.qq_mode.currentData() == "chat"
        for widget in (self.qq_models, self.qq_persist, self.qq_clear, self.qq_memory_note,self.qq_refs,self.qq_open_book):
            widget.setVisible(model)
        if model:
            note = ("开启后，你发来的私聊文字、最近 8 轮对话、已保存的基础人设会发给「模型」页当前启用的对话 API。"
                    if self.store.chat() else "还没有启用对话 API。请先点「模型设置」保存并启用。")
            self.qq_memory_note.setText(
                "这次会读取并更新本机记录。只供当前角色和这对账号使用，超过 7 天的对话不再引用。"
                if self.qq_persist.isChecked() else
                "只在内存中保留，停止接收即忘记。以前保存的加密记录不会读取，需要删除时请点「清除此角色的对话」。")
        else:
            note = "无需对话 API。只回复「你好」「在吗」「试音」「状态」，不保存对话。"
        if self.qq_voice.isChecked():
            note += ("回复文字也会发给已保存的语音 API。" if api else "回复语音在本机合成。")
            note += "超过 160 字或合成失败时只回一条文字。"
        if model and self.qq_refs.isChecked():
            scope=self._qq_reference_scope()
            if scope and scope[-1]=='dialogue':
                note=note.replace('已保存的基础人设','相关手记')
            note+=" 参考范围跟随桌面选择。私聊不引用导入的旧对话或仅本机手记。"
        self.qq_scope.setText(note)
        self._reaction_hint()

    def _qq_refresh(self):
        if self.shutdown or self._qq_closed:
            return
        busy = self._qq_job is not None
        draining = self._qq_drain is not None
        retrying=self.away.recovering is not None
        free = not (busy or draining or self._qq_failed or retrying)
        self.away.refresh()
        for control in (self.qq_check, self.qq_send_text, self.qq_send_voice):
            control.setEnabled(free)
        self._reaction_hint()
        editable = (not self._qq_failed and (not busy or self._qq_intent=='start') and
                    (not draining or self._qq_restart))
        for control in (self.qq_mode, self.qq_voice, self.qq_persist, self.qq_refs, self.qq_keep):
            control.setEnabled(editable)
        for control in (self.qq_clear, self.qq_start):
            control.setEnabled(free and not self._qq_active)
        self._social_badge()
        self.qq_clear.setToolTip("请先停止接收，再清空个人私聊记录。" if self._qq_active else "")
        self.qq_stop.setEnabled(self._qq_restart or not draining and (busy or self._qq_active or self._qq_failed))
        self.qq_stop.setText("停止接收与操作" if busy else "停止接收")
        if draining:
            state = ("idle", "正在应用" if self._qq_restart else "正在停止")
        elif self._qq_failed:
            state = ("err", "停止待确认")
        elif retrying:
            state=("idle","正在重连")
        elif self._qq_active and self._qq_bridge.running and getattr(self._qq_bridge, 'waiting', False):
            state = ("idle", "等待恢复")
        elif self._qq_active:
            state = (("ok", "语音回复中" if self.qq_voice.isChecked() or self._social_policy.voice else "文字接收中")
                     if self._qq_bridge.running else ("err", "已断开"))
        elif busy:
            state = ("idle", "等待桌宠 QQ" if self._qq_waiting else "处理中")
        else:
            state = self._qq_rest
        badge(self.qq_summary, *state)
        update = getattr(self, "update_qq_status", None)
        if callable(update):
            update(state[1])

    def _qq_reference_scope(self):
        desk=getattr(self,'role_desk',None)
        if not desk or not self.qq_refs.isChecked() or self.qq_mode.currentData()!='chat':return None
        b=desk.book
        mode=b.mode(self.store.chat())
        if b.error or mode not in ('role','dialogue','approved'):return None
        return (b.role,b.state['recipient'],mode)

    def on_book_change(self):
        # Changing consent or a previously shared note revokes the pending request.
        if self._qq_book_scope is not None:
            self._qq_cancel("记忆或引用范围已更改，已停止接收。核对后可重新开启。")

    def _qq_snapshot(self):
        data = self.store.data
        source = data.get("speech_source", "cosy3")
        voice = dict(speech_source=source, speech_rate=data.get("speech_rate", 0),
                     voice=deepcopy(data.get("voice", {})) if source == "api" else {})
        return (_role(data), deepcopy(self.store.chat()), voice, data.get("profile"))

    def _qq_matches(self, snapshot):
        """Match active recipients, not a token budget or randomized DPAPI ciphertext."""
        role, chat, speech, profile = snapshot
        now_role, now_chat, now_speech, now_profile = self._qq_snapshot()
        first, current = speech["voice"], now_speech["voice"]
        return ((self._qq_book_scope is None or self._qq_reference_scope()==self._qq_book_scope)
                and role == now_role and profile == now_profile
                and speech["speech_source"] == now_speech["speech_source"]
                and speech["speech_rate"] == now_speech["speech_rate"]
                and first.get("voice") == current.get("voice")
                and _same_model(chat, now_chat) and _same_model(first, current))

    def _qq_live(self, epoch):
        return epoch == self._qq_epoch and not (self._qq_closed or self.shutdown)

    def _qq_guard(self, epoch, snapshot):
        if self._qq_live(epoch) and not self._qq_matches(snapshot):
            self.on_channel_change()
        if not self._qq_live(epoch):
            # In particular, an ordinary error here would authorize QQBridge's text fallback.
            raise asyncio.CancelledError

    def _qq_send_note(self, text):
        self.qq_send_state.setText(text)
        self.qq_send_state.setVisible(bool(text))

    def _qq_run(self, action, *, expected=None):
        if (self.shutdown or self._qq_closed or self._qq_job or self._qq_drain or self._qq_failed
                or (action == "start" and self._qq_active)):
            return
        if action == "start" and self.qq_keep.isChecked() and expected is None:
            try:
                mode, voice_choice, expected = qq_resume.restore(self.store)
                if mode != self.qq_mode.currentData() or voice_choice != self.qq_voice.isChecked():
                    raise ValueError
            except Exception:
                self.qq_reply_state.setText("接收设置已变化。请确认绑定和接口后重新勾选。")
                return
        epoch = self._qq_epoch
        snapshot = self._qq_snapshot()
        _, chat, voice, _ = snapshot
        manual = action in ("text", "voice")
        draft = self.qq_draft.text()
        text = draft.strip()
        report = (self._qq_send_note if manual else self.qq_state.setText if action == "check"
                  else self.qq_reply_state.setText)
        if manual and (not text or len(text) > 4096 or "[cq:" in text.lower() or "\0" in text):
            return report("请输入 1 至 4096 个字，不能含 QQ 指令。")
        if action == "voice" and len(text) > 160:
            return report("语音限 160 字。请缩短内容，或点「发文字」。")
        if action == "start" and self.qq_mode.currentData() == "chat" and not chat:
            return report("请先在「模型设置」保存并启用接口，再点「开启接收」。")
        if action=="start" and self.qq_refs.isChecked() and self._qq_reference_scope() is None:
            return report("未开启桌宠记忆引用。点「查看引用范围」设置，或取消本次私聊参考。")
        if (action == "voice" or (action == "start" and self.qq_voice.isChecked())):
            if voice["speech_source"] == "api" and not voice["voice"]:
                return report("请先在「语音设置」保存语音 API，或换成本机音色。")
        report({"text": "正在发送文字…", "voice": "正在核对个人 QQ…", "check": "正在检查…",
                "start": "正在连接桌宠 QQ…"}[action])

        async def run():
            try:
                self._qq_guard(epoch, snapshot)
                bridge = self._qq_bridge
                if action == "start":
                    self._resume_expected = expected
                    if expected is not None:
                        await self.ensure_service(expected)
                        self._qq_guard(epoch, snapshot)
                    result = await self._qq_listen(epoch, snapshot)
                    if expected is not None and getattr(bridge, "_pair", None) != expected:
                        await bridge.stop()
                        raise QQError("桌宠 QQ 绑定已变化，未开启接收。请重新核对。")
                    self._qq_guard(epoch, snapshot)
                    if not bridge.running:
                        raise QQError("接收未开启。请点「检查连接」后重试。")
                    self._qq_active = True
                    if self._social_cfg is not None and self._social_cfg != getattr(bridge, "_pair", None):
                        self._apply_social(None, Policy())
                        self.qq_social_status.setText("绑定有变动。群回复和其他人的消息记录已暂停，请重新选择。")
                    self.qq_state.setText(IDLE_PATH if getattr(bridge, 'waiting', False)
                                          else "桌宠 QQ 在线，已核对你的个人 QQ。")
                    self.away.arm(epoch,snapshot)
                    if ((self._social_policy.voice or (expected is not None and self.qq_voice.isChecked()))
                            and hasattr(self, "prime_on_launch")):
                        self.prime_on_launch(phone=True)
                elif action == "check":
                    result = await bridge.check()
                elif action == "text":
                    result = await bridge.send_text(text)
                else:
                    await bridge.check()
                    self._qq_guard(epoch, snapshot)
                    report("正在合成语音…")
                    try:
                        wav = await synthesize(voice, text, phone=True)
                    except Exception:
                        raise QQError("合成失败，没有发送。请点「语音设置」试听后再试。") from None
                    self._qq_guard(epoch, snapshot)
                    report("正在发送语音…")
                    result = await bridge.send_voice(wav)
                self._qq_guard(epoch, snapshot)
                report(result)
                if action == "check":
                    self._qq_rest = ("saved", "已核对 · 未接收")
                if manual and self.qq_draft.text() == draft:
                    self.qq_draft.clear()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if self._qq_live(epoch):
                    if action == "start":
                        self._qq_close_memory()
                        self.qq_state.setText("尚未开启接收。")
                    if not self._qq_active and not manual:
                        self._qq_rest = ("err", "未接通")
                    # QQError carries curated bridge messages. Other exceptions may include secrets.
                    report(str(error) if isinstance(error, QQError)
                           else "操作未完成。请先核对手机上的私聊记录，再检查连接。")
            finally:
                if self._qq_job is asyncio.current_task():
                    self._qq_job = self._qq_intent = None
                    self._qq_refresh()

        if action=="start":
            self._qq_book_scope=self._qq_reference_scope()
            self._accepted_choice=self._private_options()
        self._qq_intent = action
        self._qq_job = self.loop.create_task(run())
        self._qq_refresh()

    async def _qq_listen(self, epoch, snapshot, *, reuse=False):
        role, _, voice, _ = snapshot
        as_voice = self.qq_voice.isChecked()
        model = self.qq_mode.currentData() == "chat"
        prompt = self.store.data.get("persona", "").strip()
        if self._qq_book_scope is not None and self._qq_book_scope[-1]=='dialogue':
            prompt=""
        if as_voice:
            prompt += "\n请用适合朗读的简短中文回复，尽量控制在 160 字以内。"
        if model and not reuse:
            self._qq_memory = QQHistory(self.store.folder, role, persist=self.qq_persist.isChecked())
        memory = self._qq_memory
        fallback = False
        history_error = False
        current_hit=None
        borrowed=self.role_desk.book if self._qq_book_scope is not None else None

        def guard():
            self._qq_guard(epoch, snapshot)
            if self._resume_expected is not None and getattr(self._qq_bridge, "_pair", None) != self._resume_expected:
                self._qq_cancel("桌宠 QQ 绑定已变化，自动接收已暂停。", ("err","请核对绑定"))
                raise asyncio.CancelledError
            if reuse and (self.away.binding is None or self.away.binding!=getattr(self._qq_bridge,'_pair',None)):
                self._qq_cancel('QQ 账号或绑定发生变化，请点「检查连接」。',('err','已断开'))
                raise asyncio.CancelledError
            if not self._qq_bridge.running:
                raise asyncio.CancelledError

        chat_seconds = None
        async def on_text(text):
            nonlocal fallback, history_error, current_hit, chat_seconds
            chat_seconds = None
            current_hit=None
            guard()
            fallback = history_error = False
            if not model:
                return _fixed(text, as_voice)
            try:
                recent = memory.messages()
            except QQError:
                history_error = True
                raise
            system = [{"role": "system", "content": prompt}] if prompt else []
            # The guard matched the active recipient. Honor a newly saved output budget.
            profile = deepcopy(self.store.chat())
            if as_voice and voice.get('speech_source')=='cosy3' and hasattr(self,'prepare_reply_audio'):
                self.prepare_reply_audio(phone=True)
            request=system+recent
            if borrowed is not None:
                current_hit,extra=borrowed.context(text,profile,allow_archive=False)
                guard()
                if extra:request.append(extra)
            began = self.loop.time()
            answer = await call(profile, "chat", request + [{"role": "user", "content": text}])
            chat_seconds = self.loop.time() - began
            guard()
            return answer

        async def on_voice(reply):
            nonlocal fallback
            guard()
            try:
                if len(reply) > 160:
                    raise ValueError
                began = self.loop.time()
                wav = await synthesize(voice, reply, phone=True)
            except Exception:
                guard()
                fallback = True
                raise
            guard()
            if hasattr(self, "report_voice_time"):
                self.report_voice_time(True, chat_seconds, self.loop.time()-began)
            return wav

        def delivered(text, reply):
            if self._qq_live(epoch) and self._qq_bridge.running:
                if self._qq_matches(snapshot):
                    memory.commit(text, reply)
                    if borrowed is not None and current_hit is not None:
                        borrowed.delivered(current_hit)
                else:
                    self.on_channel_change()

        def status(info):
            if not self._qq_live(epoch):
                return
            if not self._qq_bridge.running:
                if self.away.reconnect(info):return
                self._qq_cancel(info, ("err", "已断开"))
                return
            if info in (IDLE_PATH, RESUMED_PATH):
                if info == IDLE_PATH:
                    self._social_invalidate()
                self.qq_state.setText(info)
                self.qq_reply_state.setText(info)
                self._qq_refresh()
                return
            if history_error and "未能生成" in info:
                info = "读取此角色的记录失败，未发消息。请停止后取消本机保存，或清除此角色的对话。"
            elif "未能生成" in info:
                info += "请到「模型设置」测试接口。"
            elif fallback and "已接受文字" in info:
                info = "未能合成，已改发文字。" + info
            self.qq_reply_state.setText(info)

        # A group gets its own public prompt. It may share the synthesizer but
        # never receives owner history, role notes, the DM callback or tools.
        self._social_session = SocialSession(
            self, lambda: self._qq_live(epoch) and self._qq_bridge.running and self._qq_matches(snapshot),
            lambda profile, messages: call(profile, "chat", messages),
            speak=lambda reply: synthesize(voice, reply, phone=True))
        self._qq_bridge.social = self._social_session
        self._qq_bridge.reactions = Reactions(
            self, lambda: self._qq_live(epoch) and self._qq_bridge.running and self._qq_matches(snapshot),
            lambda profile, kind, messages: call(profile, kind, messages))
        return await self._qq_bridge.start(on_text, on_voice=on_voice if as_voice else None,
                                           on_status=status, on_delivered=delivered if model else None)

    def _qq_close_memory(self):
        self._qq_book_scope=None
        if self._qq_memory is not None:
            self._qq_memory.close()
            self._qq_memory = None

    def _qq_forget(self):
        if self._qq_closed or self.shutdown or self._qq_active or self._qq_job or self._qq_drain or self._qq_failed:
            return
        epoch, role = self._qq_epoch, _role(self.store.data)
        result = QMessageBox.question(
            self, "清除此角色的 QQ 对话",
            "删除这对绑定账号在本机保存的当前角色对话？手机上的 QQ 聊天记录不受影响。此操作无法撤销。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if (result != QMessageBox.Yes or not self._qq_live(epoch) or role != _role(self.store.data)
                or self._qq_active or self._qq_job or self._qq_drain or self._qq_failed):
            return
        try:
            memory = QQHistory(self.store.folder, role)
            try:
                memory.clear()
            finally:
                memory.close()
        except Exception:
            self.qq_reply_state.setText("未能清除。请检查个人 QQ 绑定和本机配置目录权限。")
            return
        self.qq_reply_state.setText("已清除此角色在本机保存的 QQ 对话。")

    def _qq_stop(self):
        if self.qq_keep.isChecked():
            self.qq_keep.setChecked(False)
            if not self.qq_keep.isChecked():
                self.qq_keep_note.setText("已取消自动接收。下次启动桌宠不会连接 QQ。")
        self._qq_cancel("已停止接收和自动回复。已提交的消息无法撤回，请在个人 QQ 核对。")

    def _qq_cancel(self, note, rest=("idle", "未开启"), *, restart=False):
        # Revoke callbacks before yielding, even if a model suppresses cancellation.
        self._qq_epoch += 1
        self._qq_waiting = False
        self._qq_active = False
        self._qq_restart = restart
        hub=getattr(self._qq_bridge,"reactions",None)
        if hub:hub.close()
        if self._social_session is not None:
            self._social_session.close()
        pending=self.away.stop(keep_choices=restart)
        if not restart:
            with QSignalBlocker(self.qq_refs):
                self.qq_refs.setChecked(False)
        self._accepted_choice = self._private_options()
        self._qq_rest = rest
        self._qq_close_memory()
        if self._qq_drain is not None:
            return self._qq_drain
        task, intent = self._qq_job, self._qq_intent
        self._qq_job = self._qq_intent = None
        if task is not None:
            task.cancel()
        if not self._qq_closed and not self.shutdown:
            self.qq_state.setText("可以点「检查连接」再次核对。")
            if intent in ("voice", "text"):
                self._qq_send_note("已停止。若刚才在发送，请先在个人 QQ 确认。")
            self.qq_reply_state.setText("正在应用私聊设置…" if restart else "正在停止…")

        async def drain():
            try:
                try:
                    await self._qq_bridge.stop()
                finally:
                    if task is not None:pending.append(task)
                    if pending:await asyncio.gather(*pending, return_exceptions=True)
                # A transport may suppress cancellation while finishing start().
                if self._qq_bridge.running:
                    await self._qq_bridge.stop()
                self._qq_failed = self._qq_bridge.running
            except Exception:
                self._qq_failed = True
            finally:
                self._qq_drain = None
                resume, self._qq_restart = self._qq_restart, False
                if not self._qq_closed and not self.shutdown:
                    result = note if not restart or resume else "已停止接收，未重新连接。"
                    self.qq_reply_state.setText("停止未确认，请再点「停止接收」或退出桌宠。" if self._qq_failed else result)
                    self._qq_refresh()
                    if resume and not self._qq_failed:
                        self._qq_run("start")

        self._qq_drain = self.loop.create_task(drain())
        self._qq_refresh()
        return self._qq_drain

    def on_channel_change(self):
        """Call synchronously after saving a changed role, voice or chat endpoint."""
        if not hasattr(self, "_qq_bridge") or self._qq_closed or self.shutdown:
            return
        if not getattr(self, "_closing_app", False) and self.qq_keep.isChecked():
            self.qq_keep.setChecked(False)
        if self._qq_active or self._qq_job or self._qq_drain or self._qq_failed:
            self._qq_cancel("人设、接口或声音已更改，接收已停止。请核对设置后再点「开启接收」。")
        else:
            self._qq_epoch += 1
        with QSignalBlocker(self.qq_persist), QSignalBlocker(self.qq_refs):
            self.qq_persist.setChecked(False)
            self.qq_refs.setChecked(False)
        self._accepted_choice = self._private_options()
        if not getattr(self, "_closing_app", False):
            self._load_social()
            self._load_reactions()
        else:
            self._cancel_reactions()
        self.away.voice.setChecked(False)
        self.away.hello.setChecked(False)
        self.away.games.setChecked(False)
        self.away.retry.setChecked(False)
        self._qq_options()

    async def shutdown_qq(self):
        if not hasattr(self, "_qq_bridge"):
            return
        if not self._qq_closed or self._qq_failed:
            self._qq_closed = True
            self._cancel_reactions()
            self._qq_cancel("")
        if self._qq_drain is not None:
            await asyncio.shield(self._qq_drain)
