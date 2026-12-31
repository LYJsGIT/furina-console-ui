"""Desktop social settings. Saving a choice never sends a message or starts QQ."""
from __future__ import annotations

import time
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QSignalBlocker, QTimer
from PySide6.QtWidgets import (QDialog, QLabel, QPlainTextEdit, QMessageBox,
                               QSizePolicy, QVBoxLayout)

from panels import Card, Tick, row, button, message, badge
from memory_page_r3 import ChoiceTabs
from qq_candidate import QQError, _config
from qq_candidate._social import Policy
from qq_social_memory import SocialBook, model_key, speech_key

GROUPS = {'off':'不回复', 'mention':'仅被 @ 时回复', 'all':'回复全部'}
RECORDS = {'group':'群聊', 'friend':'其他好友的私聊'}


def detail(text=''):
    result = message(text)
    result.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    result.setMinimumWidth(0)
    return result


class SocialPanel:
    def _make_social(self):
        self._social_revision = Event()
        self._friend_revision = Event()
        self._social_io = None
        self._social_policy = Policy()
        self._social_cfg = self._social_key = self._social_model = None
        self._social_speech = None
        self._social_session = None
        card = self.qq_social_card = Card('群聊回复')
        self.qq_group_badge = QLabel()
        card.header.addWidget(self.qq_group_badge)
        self.qq_group_start = button('开启接收', self.qq_start.click, 'primary')
        self.qq_group_start.setToolTip('按当前设置接收 QQ 新消息，同时开启个人私聊。')
        self.qq_group_start.setAccessibleName('开启接收（个人私聊和已选群聊）')
        card.header.addWidget(self.qq_group_start)
        self.qq_memory_jump = button('设置 QQ 记忆', self._open_social_memory, 'ghost')
        card.header.addWidget(self.qq_memory_jump)
        self.qq_group = ChoiceTabs(GROUPS, 'memoryMode')
        self.qq_group.setAccessibleName('群聊回复范围')
        self.qq_group.group.button(1).setToolTip('只认 QQ 中真正的 @桌宠，不含 @全体成员 或手打昵称。')
        self.qq_group.group.button(2).setToolTip('所有已加入的群都生效。自动过滤系统消息、自己的发言、重复和过期消息。')
        card.box.addWidget(self.qq_group)
        self.qq_group_voice = Tick('群聊用语音回复')
        self.qq_group_voice.setAccessibleName('群聊用语音回复')
        self.qq_group_voice_note = detail()
        row(card, self.qq_group_voice, self.qq_group_voice_note).setStretch(1, 1)
        self.qq_group_note = detail()
        self.qq_group_connection = detail()
        self.qq_social_status = detail()
        card.box.addWidget(self.qq_group_note)
        card.box.addWidget(self.qq_group_connection)
        card.box.addWidget(self.qq_social_status)

        memory = self.qq_social_memory_card = Card('QQ 消息记忆')
        memory.box.setContentsMargins(16,11,16,12)
        memory.box.setSpacing(6)
        memory.header.addWidget(button('群聊回复设置', self._open_social_settings, 'ghost'))
        self.qq_remember_groups = Tick('记住群聊消息')
        self.qq_remember_friends = Tick('记住其他好友的私聊')
        self.qq_record_buttons = {}
        for key, tick in [('group',self.qq_remember_groups),('friend',self.qq_remember_friends)]:
            view = button('查看记录', lambda k=key:self._view_social(k), 'ghost')
            clear = button('清空', lambda k=key:self._clear_social(k), 'danger')
            view.setAccessibleName('查看'+RECORDS[key]+'记录')
            clear.setAccessibleName('清空'+RECORDS[key]+'记录')
            self.qq_record_buttons[key] = (view,clear)
            row(memory, tick, None, view, clear)
        self.qq_social_saved = detail()
        self.qq_social_tip = detail()
        memory.box.addWidget(self.qq_social_tip)
        memory.box.addWidget(self.qq_social_saved)
        if hasattr(self, 'role_desk'):
            self.role_desk.library_column.addWidget(memory)
        else:
            memory.setParent(self)
            memory.hide()
        self._load_social()
        self.qq_group.activated.connect(self._edit_social)
        self.qq_group_voice.toggled.connect(self._edit_social)
        self.qq_remember_groups.toggled.connect(self._edit_social)
        self.qq_remember_friends.toggled.connect(self._edit_social)
        return card

    def _open_social_memory(self):
        self.jump(4)
        self.role_desk.open(1)
        self.role_desk.close_search()
        self.qq_remember_groups.setFocus()
        QTimer.singleShot(0,lambda: self.stack.widget(4).sc.ensureWidgetVisible(self.qq_social_memory_card,0,18))

    def _open_social_settings(self):
        self.jump(9)
        self.qq_group.group.button(self.qq_group.currentIndex()).setFocus()
        def show_card():
            sc=self.stack.widget(9).sc
            sc.verticalScrollBar().setValue(max(0,self.qq_social_card.y()-12))
        QTimer.singleShot(0,show_card)

    def _social_invalidate(self, kind=None):
        if kind in (None, 'group'):
            hub=getattr(self._qq_bridge, "reactions", None)
            if hub:hub.reset("group")
            self._social_revision.set()
            self._social_revision = Event()
            if self._social_session is not None:
                self._social_session.cancel()
        if kind in (None, 'friend'):
            self._friend_revision.set()
            self._friend_revision = Event()

    def _apply_social(self, book, policy):
        key = book.key if book else None
        cfg = book.cfg if book else None
        model = model_key(self.store) if policy.mode != 'off' else None
        speech = speech_key(self.store) if policy.voice else None
        changed = key != self._social_key or cfg != self._social_cfg
        prior = self._social_policy
        if (changed or prior.groups != policy.groups or prior.mode != policy.mode or
                prior.voice != policy.voice or speech != self._social_speech or model != self._social_model):
            self._social_invalidate('group')
        if changed or prior.friends != policy.friends:
            self._social_invalidate('friend')
        self._social_policy = policy
        self._social_cfg = cfg
        self._social_key = key
        self._social_model = model
        self._social_speech = speech
        self._social_io = book.for_io() if book else None
        self._social_render()

    def _load_social(self):
        book = None
        policy = Policy()
        warning = ''
        # Opening the console with the default settings never opens the account files.
        if (Path(self.store.folder) / 'qq-social').is_dir():
            try:
                book = SocialBook(self.store)
                policy = book.read()
                if book.stale_model:
                    warning = '对话模型已变更。群回复已暂停，请重新选择范围。'
                elif book.stale_voice:
                    warning = '语音服务已更改。群聊已改用文字，如需语音请重新勾选。'
            except Exception:
                book = None
                warning = '未能核对 QQ 记忆设置。已暂停群回复和记录，请检查连接后再试。'
        self._apply_social(book, policy)
        if warning:
            self.qq_social_status.setText(warning)
            self.qq_social_saved.setText(warning)

    def _social_render(self):
        policy = self._social_policy
        for widget, checked in ((self.qq_remember_groups,policy.groups),(self.qq_remember_friends,policy.friends),
                                (self.qq_group_voice, policy.voice)):
            with QSignalBlocker(widget):
                widget.setChecked(checked)
        self.qq_group.setCurrentIndex(self.qq_group.findData(policy.mode))
        self.qq_group_voice.setEnabled(policy.mode != 'off')
        source = self.store.data.get('speech_source', 'cosy3')
        if policy.mode == 'off':
            voice_note = '先选群聊回复范围。'
        elif not policy.voice:
            voice_note = '目前回复文字，私聊单独设置。'
        elif source == 'api':
            voice_note = '回复内容会发给已设置的语音 API。'
        else:
            voice_note = ('芙宁娜音色 · 本机合成' if source == 'cosy3' else '在本机合成语音')
        self.qq_group_voice_note.setText(voice_note)
        self._social_badge()
        self._reaction_hint()
        if policy.mode == 'off':
            note = '不在群里发消息。是否记住群聊，由「QQ 消息记忆」单独控制。'
        else:
            note = ('只回应在群里真正 @ 桌宠的文字。手打昵称或 @全体成员 不触发。' if policy.mode=='mention'
                    else '接收所有已加入群的文字。图片、语音、系统通知和自己的消息会跳过。')
            note += ' 通过当前对话模型生成，只发回原群，不引用私聊。'
            if policy.voice:
                note += ' 超过 160 字或合成失败时改回一条文字。'
            if policy.groups:
                note += ' 可参考同群最近 8 条记录。'
        self.qq_group_note.setText(note)
        self.qq_social_tip.setText('本机加密保留近 7 天的文字。开启群聊记忆后，群回复会把同群最近 8 条以内的记录发给模型。其他好友只记收到的私聊，不回复、不发给模型。')
        labels = [text for key,text in (('group','群聊'),('friend','其他好友私聊')) if policy.remembers(key)]
        self.qq_social_saved.setText('已选择记录'+'和'.join(labels)+'。关闭开关可停止新增和引用。' if labels
                                    else '两项均已关闭。这里的记录与桌面旧对话、个人私聊分开。')
        self.qq_social_status.setText('设置只影响接收后到达的新消息，不补发历史消息。' if policy.mode!='off'
                                      else '群聊设置不影响你和桌宠的私聊。')

    def _social_badge(self):
        running = self._qq_active and self._qq_bridge.running
        selected = self._social_policy.mode != 'off'
        self.qq_group_start.setVisible(selected and not running and not self._qq_active)
        self.qq_group_start.setEnabled(self.qq_start.isEnabled())
        explanation = ''
        if self._social_policy.mode == 'off':
            badge(self.qq_group_badge,'idle','未开启')
        elif running and getattr(self._qq_bridge, 'waiting', False):
            badge(self.qq_group_badge,'idle','等待恢复')
            explanation = '桌宠 QQ 仍在线。新消息到达时会自动复核，核对通过后才回复。'
        elif running and self._social_cfg == getattr(self._qq_bridge,'_pair',None):
            badge(self.qq_group_badge,'ok','已生效')
        elif self._qq_active or self._qq_intent == 'start' or self._qq_restart:
            badge(self.qq_group_badge,'idle','正在核对')
        else:
            badge(self.qq_group_badge,'saved','待开启接收')
            explanation = '已选好规则。点「开启接收」后，个人私聊和群聊才会接收新消息。'
        self.qq_group_connection.setText(explanation)
        self.qq_group_connection.setVisible(bool(explanation))

    def _chosen_social(self):
        mode = self.qq_group.currentData()
        return Policy(mode, self.qq_remember_groups.isChecked(), self.qq_remember_friends.isChecked(),
                      mode != 'off' and self.qq_group_voice.isChecked())

    def _edit_social(self, *_):
        before = self._social_policy
        policy = self._chosen_social()
        if policy == before or self.shutdown or self._qq_closed:
            return
        mode_change = policy.mode != before.mode
        voice_change = policy.voice != before.voice
        result = self.qq_social_status if mode_change or voice_change else self.qq_social_saved
        rev = self._social_revision
        try:
            book = SocialBook(self.store)
            if policy.mode != 'off':
                model_key(self.store)
            speech = speech_key(self.store) if policy.voice else None
            if self._qq_active and getattr(self._qq_bridge, '_pair', None) != book.cfg:
                raise QQError('账号绑定已变化，未修改。请先停止接收并检查连接。')
            if self._social_key and book.key != self._social_key:
                self._load_social()
                raise QQError('角色或绑定已变化，已刷新设置。请重新选择。')
            if mode_change and policy.mode != 'off' and (before.mode == 'off' or policy.mode == 'all'):
                scope = ('所有已加入群的文字' if policy.mode=='all' else '所有群中真正 @ 桌宠的文字')
                detail_text = ('群聊记忆已开启。同群最近 8 条也可能发给模型。' if policy.groups
                               else '群聊记忆未开启，每次只发送当前这条。')
                via = '语音' if policy.voice else '文字'
                answer = QMessageBox.question(self, '开启群聊回复？',
                    f'开启接收后，将把{scope}发给当前对话模型，自动在原群回复{via}。\n'
                    +detail_text+'\n不会发送个人私聊、桌面记录或其他群的消息。',
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
                if answer != QMessageBox.Yes:
                    self._social_render()
                    return
            if voice_change and policy.voice and self.store.data.get('speech_source') == 'api':
                answer = QMessageBox.question(self, '使用语音 API 回复群聊？',
                    '按已选范围，把桌宠生成的群聊回复发给当前语音 API 合成，再将语音发回原群。继续吗？',
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
                if answer != QMessageBox.Yes:
                    self._social_render()
                    return
            if (rev is not self._social_revision or before != self._social_policy or self.shutdown or self._qq_closed
                    or policy != self._chosen_social() or (policy.voice and speech != speech_key(self.store))):
                self._social_render()
                return
            book.save(policy)
            self._apply_social(book, policy)
            if self._qq_active:
                self._qq_refresh()
                if (voice_change and policy.voice and hasattr(self, 'prime_on_launch')
                        and self.store.data.get('speech_source', 'cosy3') == 'cosy3'):
                    self.prime_on_launch(phone=True)
            if self._qq_active and self._qq_bridge.running and getattr(self._qq_bridge, 'waiting', False):
                message_text = '已保存，QQ 收发恢复后生效。'
            elif self._qq_active and self._qq_bridge.running:
                message_text = '已保存并生效。' if mode_change else '已保存，从下一条消息生效。'
                if voice_change:
                    message_text = ('下一条符合条件的群消息将用语音回复。' if policy.voice
                                    else '群聊已改用文字，私聊设置不变。')
            else:
                message_text = '已保存。开启接收后生效。'
            if mode_change and policy.mode == 'off':
                message_text = '群聊回复已关闭。'
            if not (mode_change or voice_change) and (not policy.groups and before.groups or not policy.friends and before.friends):
                message_text = '已关闭该项。旧记录仍在本机，点「清空」可删除。'
            result.setText(message_text)
        except Exception as exc:
            # A failed disk write must not keep a revoked listener active.
            reducing = ((before.mode=='all' and policy.mode=='mention') or
                        before.mode!='off' and policy.mode=='off' or
                        before.groups and not policy.groups or before.friends and not policy.friends or
                        before.voice and not policy.voice)
            if reducing and before == self._social_policy and self._social_key:
                if before.mode != policy.mode or before.groups != policy.groups or before.voice != policy.voice:
                    self._social_invalidate("group")
                if before.friends != policy.friends:
                    self._social_invalidate("friend")
                self._social_policy = policy
                self._social_render()
                result.setText('本次已限制，未保存。重开前请检查权限并再次确认设置。')
            else:
                self._social_render()
                result.setText(str(exc) if isinstance(exc,QQError) else '本次未保存，仍使用原设置。请检查本机目录和 QQ 绑定。')

    def _view_social(self, kind):
        try:
            book = SocialBook(self.store)
            total, rows = book.view(kind)
        except Exception:
            self.qq_social_saved.setText('无法读取这类记录。请检查账号绑定和本机文件。')
            return
        if not rows:
            self.qq_social_saved.setText('当前角色还没有可查看的'+RECORDS[kind]+'记录。')
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('本机记录 · '+RECORDS[kind])
        dlg.resize(590,420)
        outer = QVBoxLayout(dlg)
        outer.addWidget(message(f'本机共 {total} 条，显示最近 {len(rows)} 条。仅显示号码尾号。'))
        viewer = QPlainTextEdit()
        viewer.setReadOnly(True)
        viewer.setAccessibleName(RECORDS[kind]+'记录')
        viewer.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        def render(row):
            _, peer, sender, stamp, text = row
            when = time.strftime('%m-%d %H:%M', time.localtime(stamp))
            source = ('群 ··'+str(peer)[-4:]+'   ' if kind=='group' else '')
            who = '桌宠' if sender == book.cfg.pet else ('群友' if kind=='group' else '好友')+' ··'+str(sender)[-4:]
            return when+'   '+source+who+'\n'+text
        viewer.setPlainText('\n\n'.join(render(r) for r in rows))
        outer.addWidget(viewer)
        close = button('关闭', dlg.accept, 'primary')
        outer.addWidget(close,0,Qt.AlignRight)
        try:
            dlg.exec()
        finally:
            viewer.clear()
            dlg.deleteLater()

    def _clear_social(self, kind):
        try:
            book = SocialBook(self.store)
            rev = self._social_revision if kind == 'group' else self._friend_revision
            answer = QMessageBox.question(self,'清空'+RECORDS[kind]+'记忆？',
                '仅删除当前角色在本机保存的'+RECORDS[kind]+'文字。其他记录与手机 QQ 不变。'
                +('开关仍然开启，后续新消息会继续记录。' if self._social_policy.remembers(kind) else ''),
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            if answer != QMessageBox.Yes or self.shutdown or self._qq_closed:
                return
            if rev.is_set() or book.cfg != _config.load():
                self.qq_social_saved.setText('绑定或记忆设置有变动，未清空。请重新核对。')
                return
            self._social_invalidate(kind)
            book.clear(kind)
            self.qq_social_saved.setText('已清空当前角色的'+RECORDS[kind]+'本机记录。')
        except Exception:
            self.qq_social_saved.setText('清空失败。请检查本机记录目录和 QQ 绑定后重试。')
