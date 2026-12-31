"""API configuration for the r2 console. Editing never contacts a service."""
import asyncio

from legacy_ui import *
from api_backend import Problem, call, models, pack, same_credential


def button(text, action, style=''):
    w = QPushButton(text)
    w.setObjectName(style)
    w.clicked.connect(lambda checked=False: action())
    return w


def row(parent, *items):
    line = QHBoxLayout()
    for item in items:
        if isinstance(item, str):
            item = QLabel(item)
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    parent.box.addLayout(line)
    return line


def message(text=''):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    label.setObjectName('val')
    return label


def _same_model(a, b):
    """Changing the output budget alone cannot change the recipient."""
    return a.get('model') == b.get('model') and same_credential(a, b)


class Connection(Card):
    def __init__(self, owner, voice=False):
        self.owner = owner
        self.voice = voice
        self.kind = 'voice' if voice else 'chat'
        self._revision = 0
        self._operation = None
        self._loading = False
        self._edited = False
        self._address_edited = False
        self._result = None
        self._results = {}  # Per-profile tests, scoped to this process. No plaintext keys.
        super().__init__(
            '语音合成 API' if voice else '对话模型 API',
            '保存并启用后，电脑和 QQ 的朗读文字将发给此服务。需要 16 位 PCM WAV。可改选本机音色。'
            if voice else
            '选择档案，填写服务商的 OpenAI 兼容接口。可以先测试，再保存并启用。')
        self.pill = QLabel()
        self.pill.setTextFormat(Qt.PlainText)
        self.header.addWidget(self.pill, 0, Qt.AlignVCenter)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        if not voice:
            self.choice = ArrowCombo()
            self.choice.addItems(['DeepSeek', '自定义', '本地接口'])
            self.choice.setCurrentText(owner.store.data['profile'])
            form.addRow('接口档案', self.choice)
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://服务地址/v1')
        self.url.setClearButtonEnabled(True)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setClearButtonEnabled(True)
        self.picker = ArrowCombo()
        self.picker.setEditable(True)
        self.picker.setInsertPolicy(QComboBox.NoInsert)
        self.picker.setCompleter(None)
        self.picker.setObjectName('modelChoice')
        self.picker.setMinimumContentsLength(8)
        self.picker.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.picker.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.picker.setMaxVisibleItems(8)
        # Keep both public objects and textActivated. There is just one visible editor.
        self.model = self.picker.lineEdit()
        self.model.setObjectName('modelText')
        self.model.setPlaceholderText('从列表选择，或直接填写完整模型名')
        self.picker.textActivated.connect(self.model.setText)
        self.fetch_button = button('获取列表', self.discover)
        model_row = QHBoxLayout()
        model_row.setContentsMargins(0, 0, 0, 0)
        model_row.setSpacing(8)
        model_row.addWidget(self.picker, 1)
        model_row.addWidget(self.fetch_button)
        form.addRow('接口地址', self.url)
        form.addRow('API Key', self.key)
        form.addRow('模型名', model_row)
        if voice:
            self.extra = QLineEdit()
            self.extra.setPlaceholderText('填写服务商定义的音色名')
        else:
            self.extra = QSpinBox()
            self.extra.setRange(1, 65536)
            self.extra.setSuffix(' tokens')
            self.extra.setToolTip('限制每次回复的最大输出量。单独调整不会清空对话。')
        form.addRow('音色名' if voice else '输出上限', self.extra)
        self.box.addLayout(form)
        note = message('密钥随当前 Windows 用户加密保存。测试仅用固定示例，不发送已有对话和角色资料。')
        note.setObjectName('hint')
        self.box.addWidget(note)
        self.save_button = button('保存并启用', self.save, 'primary')
        self.test_button = button('测试连通', self.test)
        self.clear_button = button('清除密钥', self.clear_key, 'danger')
        row(self, self.save_button, self.test_button, button('回到对话', owner.goto_chat, 'ghost'),
            None, self.clear_button)
        self.status = message()
        self.status.setAccessibleName('操作结果')
        self.box.addWidget(self.status)
        self.url.textChanged.connect(lambda *_: self._changed('address'))
        self.key.textChanged.connect(lambda *_: self._changed('key'))
        self.model.textChanged.connect(lambda *_: self._changed('model'))
        (self.extra.textChanged if voice else self.extra.valueChanged).connect(
            lambda *_: self._changed('extra'))
        if not voice:
            self.choice.currentTextChanged.connect(self.load)
        self.load()

    def profile(self):
        return '语音' if self.voice else self.choice.currentText()

    def prior(self):
        data = self.owner.store.data
        return data['voice'] if self.voice else data['profiles'].get(self.profile(), {})

    @staticmethod
    def _label(state, result):
        if result is True:
            return 'ok', state + ' · 测试通过'
        if result is False:
            return 'err', state + ' · 测试失败'
        return ('idle' if state == '未保存' else 'saved'), state + ' · 未测试'

    def active_status(self):
        """For the home page, only describe the saved, enabled configuration."""
        store = self.owner.store
        active = '语音' if self.voice else store.data['profile']
        if not (store.data['voice'] if self.voice else store.chat()):
            return 'idle', '未配置'
        enabled = not self.voice or store.data.get('speech_source') == 'api'
        return self._label('已启用' if enabled else '已保存', self._results.get(active))

    def _show(self, text=None):
        data = self.owner.store.data
        active = data.get('speech_source') == 'api' if self.voice else self.profile() == data['profile']
        state = '未保存' if self._edited or not self.prior() else '已启用' if active else '已保存'
        badge(self.pill, *self._label(state, self._result))
        if text is not None:
            self.status.setText(text)

    def _invalidate(self):
        self._revision += 1
        if self._operation is not None and not self._operation.done():
            self._operation.cancel()

    def cancel_pending(self):
        if self._operation is None or self._operation.done() or self.owner.busy is not self._operation:
            return False
        self._invalidate()
        self._show('已取消获取列表。' if self.owner.busy_kind == 'list' else '已取消测试。')
        return True

    def _items(self, names=(), value=None):
        # Clearing or adding the first entry normally selects it and fires textChanged.
        # Block both objects and leave the editor unchanged unless the user chooses a name.
        with QSignalBlocker(self.picker), QSignalBlocker(self.model):
            value = self.model.text() if value is None else value
            self.picker.hidePopup()
            self.picker.clear()
            self.picker.addItems(names)
            self.picker.setCurrentIndex(-1)
            self.model.setText(value)

    def load(self, *_):
        self._invalidate()
        self._loading = True
        try:
            p = self.prior()
            default = {'DeepSeek': 'https://api.deepseek.com/v1', '本地接口': 'http://127.0.0.1:8000/v1'}
            self.url.setText(p.get('url', default.get(self.profile(), '')))
            self._items(value=p.get('model', ''))
            self.key.setText('')
            self.key.setPlaceholderText('已加密保存，留空沿用当前密钥' if p.get('secret') else
                                        '免密接口可留空')
            if self.voice:
                self.extra.setText(p.get('voice', ''))
            else:
                self.extra.setValue(p.get('limit', 1024))
            self._edited = self._address_edited = False
            self._result = self._results.get(self.profile())
            self.clear_button.setEnabled(bool(p.get('secret')))
            self._show('可点「测试连通」复核当前配置。测试结果仅在本次运行中显示。' if p else
                       '请填写接口和模型名。获取不到列表时，可以直接手填。')
        finally:
            self._loading = False

    def _changed(self, which):
        if self._loading:
            return
        self._invalidate()
        self._edited = True
        self._result = None
        active_changed = self._results.pop(self.profile(), None) is not None
        if which in ('address', 'key'):
            self._items()
        if which == 'address':
            self._address_edited = True
            # setText resets undo history. clear() alone allows Ctrl+Z to recover a stale key.
            with QSignalBlocker(self.key):
                self.key.setText('')
            self.key.setPlaceholderText('请重新填写密钥' if self.prior().get('secret') else '免密接口可留空')
            self._show('接口地址已更改。已清空输入的密钥和列表，请填写新密钥后重新测试。')
        elif which == 'key':
            self._show('密钥已更改。请重新获取列表或手填模型名，再测试连通。')
        else:
            self._show('修改尚未保存。可以先测试，点「保存并启用」后生效。')
        self.clear_button.setEnabled(bool(self.prior().get('secret') or self.key.text()))
        if active_changed and not self.voice:
            self.owner.refresh()

    def values(self, *, listing=False):
        prior = self.prior()
        if self._address_edited and prior.get('secret') and not self.key.text().strip():
            raise Problem('地址已更改，请重填密钥。改用免密接口时，请先点「清除密钥」。')
        return pack(self.url.text(), 'list' if listing else self.model.text(), self.key.text(), prior,
                    self.kind, 1024 if self.voice else self.extra.value(),
                    ('list' if listing else self.extra.text()) if self.voice else '')

    def _busy(self):
        if self.owner.busy or self.owner.capturing or self.owner.recognizing:
            self.status.setText('已有请求或录音正在进行，请等待完成，或到「常规」点停止。')
            return True
        return False

    def _start(self, *, listing):
        if self._busy():
            return
        if not listing and self.voice and (self.owner.muted.isChecked() or not self.owner.volume.value()):
            self.status.setText('当前已静音或音量为 0。请在上方恢复音量再试听。')
            return
        try:
            profile = self.values(listing=listing)
        except Problem as exc:
            return self._show(str(exc))
        except Exception:
            return self._show('无法读取此配置。请重填密钥，核对地址后再试。')
        if self.voice and not listing and self.owner.reading is not None:
            self.owner.stop_reading()
        current = self.profile()
        rev = self._revision
        def valid():
            return not self.owner.shutdown and rev == self._revision and current == self.profile()

        def result(passed, text):
            if not valid():
                return
            if not listing:
                self._result = passed
                if not self._edited and self.prior():
                    self._results[current] = passed
                self.owner.refresh()
            self._show(text)

        async def execute():
            if not valid():
                return
            try:
                if listing:
                    names = await models(profile)
                    if valid():
                        self._items(names)
                        self._show(f'已获取 {len(names)} 个模型。展开模型名选择，或直接输入。')
                    return
                sample = '你好，我是芙宁娜。' if self.voice else [
                    {'role': 'user', 'content': '测试连接，请只回答 OK。'}]
                answer = await call(profile, self.kind, sample)
                if not valid():
                    return
                if self.voice:
                    if self.owner.muted.isChecked() or not self.owner.volume.value():
                        return self._show('测试时已静音。请恢复音量后重新测试。')
                    try:
                        self.owner.play(answer)
                    except (ValueError, TypeError, EOFError):
                        return result(False, '未能试听。请确认接口返回完整的 16 位 PCM WAV，并检查音频输出。')
                next_step = '点「保存并启用」应用这组配置。' if self._edited or not self.prior() else '可继续使用当前配置。'
                result(True, '本次测试连接成功。' + next_step)
            except asyncio.CancelledError:
                if valid():
                    self._show('已取消获取列表。' if listing else '已取消测试。')
            except Problem as exc:
                result(False, str(exc) + (' 可手填模型名。' if listing and '手' not in str(exc) else ''))
            except asyncio.TimeoutError:
                result(False, '获取列表超时，可直接填写模型名。' if listing else '测试超时。请核对地址和网络后重试。')
            except Exception:
                result(False, '未能获取列表。可手填模型名后点「测试连通」。' if listing else
                       '测试失败。请检查地址和密钥，再点「测试连通」。')

        if listing:
            self._items()
        self._show('正在获取模型列表…' if listing else '正在用固定示例测试…')
        task = self.owner.loop.create_task(execute())
        self.owner.busy_kind = 'list' if listing else 'test'
        self.owner.busy = self._operation = task
        def finished(done):
            if self._operation is done:
                self._operation = None
            if self.owner.busy is done:
                self.owner.busy = None
                self.owner.busy_kind = None
            if done.cancelled() and valid():
                self._show('已取消获取列表。' if listing else '已取消测试。')
        task.add_done_callback(finished)

    def discover(self):
        self._start(listing=True)

    def test(self):
        self._start(listing=False)

    def _changes_context(self, p, activate):
        if self.voice:
            return False
        store = self.owner.store
        switching = self.profile() != store.data['profile']
        return (activate and switching) or (not switching and not _same_model(store.chat(), p))

    def persist(self, p, activate):
        store = self.owner.store
        changed = self._changes_context(p, activate)
        current = self.profile()
        if not self.voice and p and p.get('secret') and _same_model(self.prior(),p):
            # Keep the encrypted envelope stable for an unchanged recipient.
            p = dict(p,secret=self.prior()['secret'])
        if self.voice:
            old = store.data['voice']
            selected = store.data.get('speech_source') == 'api'
            changed_voice = not _same_model(old, p) or old.get('voice') != p.get('voice')
            if activate:
                store.save(voice=p, speech_source='api')
                if not selected or changed_voice:
                    self.owner.activate_voice_api()
            else:
                store.save(voice=p)
                if selected and changed_voice:
                    self.owner.stop_reading()
                    self.owner.on_channel_change()
        else:
            profiles = dict(store.data['profiles'])
            if p:
                profiles[current] = p
            else:
                profiles.pop(current, None)
            store.save(profiles=profiles, profile=current if activate else store.data['profile'])
        # Save first. A failed atomic replacement must not invalidate the active session.
        if activate and self._result is not None:
            self._results[current] = self._result
        else:
            self._results.pop(current, None)
        if changed:
            self.owner.on_channel_change()
            self.owner.reset_chat(keep_draft=True)
        self.load()
        self.owner.refresh()

    def save(self):
        if self._busy():
            return
        try:
            p = self.values()
        except Problem as exc:
            return self._show(str(exc))
        except Exception:
            return self._show('无法准备配置。请核对密钥和接口地址。')
        changed = self._changes_context(p, True)
        if changed and self.owner.history:
            if QMessageBox.question(self, '切换对话配置',
                    '切换档案、模型、地址或密钥会清空当前对话，保留未发送的草稿。确认启用吗？',
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return self._show('已取消切换，仍在使用原对话配置。')
        try:
            self.persist(p, True)
        except Exception:
            return self._show('保存失败，原配置仍可用。请检查配置目录的写入权限后重试。')
        if self.voice:
            self._show('已保存并启用。回到对话，点「听回复」即可朗读。')
        else:
            self._show('已保存并启用。')
            self.owner.goto_chat()
            outcome = {True: '上次测试通过。', False: '上次测试失败，请回「模型」检查。',
                       None: '尚未测试，可回「模型」测试连通。'}[self._result]
            self.owner.hint.setText('已启用当前模型。' + outcome +
                                    ('草稿已保留，点「发送」再提交。' if self.owner.edit.toPlainText().strip() else ''))

    def clear_key(self):
        if self._busy():
            return
        p = self.prior()
        if not p.get('secret'):
            self.key.setText('')
            self._show('已清空输入框。此档案没有已保存的密钥。')
            return
        clean = dict(p, secret='')
        change = self._changes_context(clean, False)
        effect = '同时清空当前对话，保留草稿。' if change and self.owner.history else ''
        if QMessageBox.question(self, '清除密钥', f'清除「{self.profile()}」已保存的密钥？{effect}',
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        unsaved = (self.url.text(), self.model.text(), self.extra.text() if self.voice else self.extra.value())
        try:
            self.persist(clean, False)
        except Exception:
            return self._show('清除失败。请检查配置目录的写入权限后重试。')
        # Keep other unsaved edits, never the secret or fetched names.
        self.url.setText(unsaved[0])
        self.model.setText(unsaved[1])
        if self.voice:
            self.extra.setText(unsaved[2])
        else:
            self.extra.setValue(unsaved[2])
        self._show('已清除密钥。需要鉴权时，请重新填写后测试。')
