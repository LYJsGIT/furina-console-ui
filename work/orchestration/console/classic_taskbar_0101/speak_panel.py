"""Desktop audition and optional read-aloud. The QQ panel never opens a microphone."""
import asyncio
from time import monotonic

from panels import Card, ArrowCombo, QLineEdit, QTimer, QSpinBox, Slider, Tick, button, row, message, badge
from api_backend import Problem
from voice_out import DEFAULT_VOICE, LOCAL, PREVIEW, synthesize
from cosy_client import engine
import voice_resources as resources
from stream_audio import PcmPlayback,parts


class VoicePanel:
    def sound_page(self):
        d = self.store.data
        self.speech_serial = 0
        self._pcm=None
        self._priming=None
        self.reading = None
        c = Card('选择声音', '电脑和 QQ 共用此音色。角色音色在本机合成，系统音色不用模型。选择语音 API 后，朗读文字将发送给下方服务。')
        self.voice_state = message()
        c.header.addWidget(self.voice_state)
        self.voice_pick = ArrowCombo()
        self.voice_pick.addItem('芙宁娜 · CosyVoice 3 0.5B', 'cosy3')
        for key, (label, _) in LOCAL.items():
            self.voice_pick.addItem(label, key)
        self.voice_pick.addItem('语音 API · 使用下方配置', 'api')
        self.voice_pick.setCurrentIndex(max(0, self.voice_pick.findData(d.get('speech_source', DEFAULT_VOICE))))
        self.rate = QSpinBox()
        self.rate.setRange(-3, 3)
        self.rate.setValue(d.get('speech_rate', 0))
        self.rate.setToolTip('系统语速。0 为标准，每档加减 10%')
        row(c, '音色', self.voice_pick, None, '系统语速', self.rate)
        self.sample = QLineEdit(PREVIEW)
        self.sample.setMaxLength(500)
        c.box.addWidget(self.sample)
        self.listen_demo = button('试听这句话', self.demo_voice, 'primary')
        self.listen_stop = button('停止朗读', self._stop_reading)
        self.warm_button = button('预热音色', self.prewarm)
        self.release_button = button('释放显存', self.release_voice, 'ghost')
        row(c, self.listen_demo, self.listen_stop, self.warm_button, self.release_button, None)
        self.resource_note = message()
        self.resource_note.setToolTip("自动监测显存、可用物理内存和系统提交余量。仅管理本机芙宁娜音色。")
        c.box.addWidget(self.resource_note)
        self._warm_wanted = self._manual_release = False
        self._resource_check = None
        self.resource_clock = QTimer(self)
        self.resource_clock.setInterval(resources.POLL_SECONDS * 1000)
        self.resource_clock.timeout.connect(self._resource_tick)
        self.resource_clock.start()
        self.listen_hint = message('可直接改写上方文字。试听只在电脑上播放，不发到 QQ。')
        c.box.addWidget(self.listen_hint)
        self.rule = message()
        self.rule.setObjectName('hint')
        c.box.addWidget(self.rule)
        self.last_pc_time = message()
        self.last_qq_time = message()
        for label in (self.last_pc_time, self.last_qq_time):
            c.box.addWidget(label)
            label.hide()
        speaker = Card('电脑播放', '音量和静音只影响电脑端，手机语音仍使用原有音量。')
        self.volume = Slider('朗读音量', 0, 100, d['volume'], '%')
        self.volume.changed.connect(self._volume)
        speaker.box.addWidget(self.volume)
        self.muted = Tick('静音')
        self.muted.setChecked(d.get('muted', False))
        self.muted.toggled.connect(self.mute)
        self.autoread = Tick('自动朗读电脑端新回复')
        self.autoread.setChecked(bool(d.get('autoread')))
        self.sound_state = message()
        self.autoread.toggled.connect(lambda on:self._check_preference(self.autoread, 'autoread', on, self.sound_state))
        row(speaker, self.muted, self.autoread, None, button('去 QQ 发语音', lambda:self.nav.setCurrentRow(9)))
        self.incremental = Tick('边合成边播放')
        self.incremental.setChecked(d.get('cosy_stream',True) is True)
        self.fastrow=row(speaker,self.incremental,None)
        self.incremental.setToolTip('只用于本机角色音色的电脑长回复，关闭后恢复整条合成。')
        self.incremental.toggled.connect(lambda v:self.voice_option(self.incremental,'cosy_stream',v))
        speaker.box.addWidget(self.sound_state)
        self.voice_pick.currentIndexChanged.connect(self.voice_changed)
        self.rate.valueChanged.connect(self.voice_changed)
        self.update_voice_display()
        self.voice_clock = QTimer(self)
        self.voice_clock.setInterval(2000)
        self.voice_clock.timeout.connect(self.update_voice_display)
        self.voice_clock.start()
        return [c, speaker, self._build_voice_catalog_card(), self.tts]

    def update_voice_display(self):
        selected = self.voice_pick.currentData()
        cosy = selected == 'cosy3'
        if hasattr(self, 'home_preview'):
            self.home_preview.setToolTip('将语音页的试听句发给已启用的语音 API，在电脑上播放。'
                                         if selected == 'api' else '使用本机音色试听，只在电脑播放。')
        self.rate.setEnabled(selected in LOCAL)
        self.incremental.setVisible(cosy)
        warm = bool(engine.process and engine.process.returncode is None)
        self.warm_button.setVisible(cosy)
        self.warm_button.setEnabled(not warm and not self.reading and not engine.lock.locked())
        self.release_button.setText("卸载音色" if warm or self._priming else "暂停预热")
        self.release_button.setVisible(cosy or warm)
        self.release_button.setEnabled(warm or bool(self._priming) or self._warm_wanted)
        self.resource_note.setVisible(cosy)
        if cosy:
            how='电脑长回复分段读，最多 500 字。' if self.incremental.isChecked() else '电脑整条读，最多 160 字。'
            self.rule.setText(how+'QQ 每条最多 160 字。优先使用显卡，余量不足时由 CPU 分担或独立合成。内存紧张时自动暂停，恢复后重新预热。')
            detail = resources.info(engine.sample)
            if engine.device == 'cpu':
                detail = '正在用 CPU 保留芙宁娜音色，朗读会慢一些。' + detail
            elif engine.device == 'split':
                detail = '显卡和 CPU 正在分担合成。' + detail
            elif engine.device == 'lite':
                detail = '低显存模式，显卡生成语音，CPU 负责最后的音频转换。' + detail
            elif engine.device == 'cuda':
                detail = ('显卡加速已就绪。' if engine.ready and engine.metrics.get('accelerated') else '正在使用显卡。') + detail
            if engine.lock.locked():
                state = ("idle","预热中" if self._priming or not engine.ready else "合成中")
            elif engine.ready:
                state = ('ok', {'split': '已预热 · CPU + GPU', 'cpu': '已预热 · CPU', 'lite': '已预热 · 低显存'}.get(engine.device, '已预热'))
            elif self._manual_release:
                state = ('idle','已卸载')
                detail = "已手动卸载。需要时点「预热音色」或再次朗读。"
            elif engine.paused:
                if engine.paused == "资源不足":
                    state = ("idle","暂缓预热")
                    if (engine.sample is not None and resources.choose_device(engine.sample, preheat=False)
                            and monotonic() >= engine.retry_at):
                        detail = "可按需合成。" + detail
                    else:
                        detail = "等待资源恢复。" + detail
                else:
                    state = ("idle", engine.paused)
                    if self._warm_wanted:
                        detail = "等待恢复。" + detail
            else:
                state = ('idle','未加载')
                detail = "启动桌宠后会自动预热，空闲时保持就绪。"
            self.resource_note.setText(detail)
        elif selected == 'api':
            self.rule.setText('试听、点读和 QQ 语音会把要朗读的文字发送到语音 API。电脑最多 500 字，QQ 最多 160 字。')
            state = ('saved','已选语音 API') if self.store.data['voice'] else ('idle','待配置 API')
        else:
            self.rule.setText('使用本机 Windows 音色。电脑最多 500 字，QQ 最多 160 字。')
            state = ('saved','系统音色')
        if hasattr(self, "home_preview"):
            self.home_preview.setText("预热中…" if cosy and self._priming else "试听声音")
            self.home_preview.setEnabled(not (cosy and self._priming))
            if cosy:
                self.home_preview.setToolTip("芙宁娜音色 · " + state[1] + "。试听只在电脑上播放。")
        if self.voice_state.text()!=state[1]:
            badge(self.voice_state,*state)

    def stop_resource_watch(self):
        self._warm_wanted = False
        self.resource_clock.stop()
        self._cancel_sample()

    def _cancel_sample(self):
        task, self._resource_check = self._resource_check, None
        if task is not None and not task.done():
            task.cancel()

    def _resource_tick(self):
        if (self.shutdown or self._resource_check is not None
                or self.voice_pick.currentData() != "cosy3"
                or not (self._warm_wanted or engine.process is not None)):
            return

        async def check():
            try:
                start = await engine.check_resources()
                if (start and not self.shutdown and self._warm_wanted
                        and self._resource_check is asyncio.current_task()):
                    self.prepare_reply_audio(resume=True)
            finally:
                if self._resource_check is asyncio.current_task():
                    self._resource_check = None
                    if not self.shutdown:
                        self.update_voice_display()
        self._resource_check = self.loop.create_task(check())

    def prime_on_launch(self, *, phone=False):
        if self.shutdown or self.voice_pick.currentData() != "cosy3":
            return
        if phone and self._manual_release:
            return
        self._warm_wanted = True
        self._manual_release = False
        self.prepare_reply_audio(phone=True)

    def voice_option(self,control,key,value):
        if self._check_preference(control,key,value,self.sound_state):
            self.sound_state.setText('已更新。下次朗读使用新设置。')
            self.update_voice_display()

    def prepare_reply_audio(self, *, phone=False, resume=False):
        # No input content is passed to the shared warm-up operation.
        if (self.shutdown or self.voice_pick.currentData() != "cosy3" or self._priming
                or self.reading or engine.lock.locked() or engine.ready
                or (engine.paused and not resume) or self._manual_release
                or (not phone and not resume and (not self.autoread.isChecked()
                    or self.muted.isChecked() or not self.volume.value()))):
            return
        async def warm():
            try:
                await engine.generate(None)
            except Problem as exc:
                if self._priming is asyncio.current_task() and not self.shutdown and not engine.paused:
                    self.listen_hint.setText(str(exc))
            finally:
                if self._priming is asyncio.current_task():
                    self._priming = None
                    if not self.shutdown:
                        self.update_voice_display()
        self._priming = self.loop.create_task(warm())
        self.update_voice_display()

    def cancel_preload(self):
        task,self._priming=self._priming,None
        if task is not None and not task.done():task.cancel()

    def voice_changed(self, *_):
        self.cancel_preload()
        key = self.voice_pick.currentData()
        self.stop_reading()
        try:
            self.store.save(speech_source=key, speech_rate=self.rate.value())
        except OSError:
            from PySide6.QtCore import QSignalBlocker
            with QSignalBlocker(self.voice_pick), QSignalBlocker(self.rate):
                self.voice_pick.setCurrentIndex(self.voice_pick.findData(
                    self.store.data.get('speech_source',DEFAULT_VOICE)))
                self.rate.setValue(self.store.data.get('speech_rate',0))
            self.listen_hint.setText('音色没有保存。请检查配置目录的写入权限。')
            return
        self.listen_hint.setText('请在下面保存语音 API。' if key=='api' and not self.store.data['voice']
                                 else '声音已更新。可点「试听这句话」。')
        self.on_channel_change()
        if key != 'api' and self.store.data['voice']:
            self.tts._show('已改用本机声音。下方语音 API 仍已保存，当前不用于朗读。')
        elif key == 'api' and self.store.data['voice']:
            self.tts._show('正在使用已保存的语音 API。下方未保存的修改不会发送。')
        else:
            self.tts._show()
        if key != 'cosy3':
            self._warm_wanted = False
            self._cancel_sample()
            self.loop.create_task(engine.stop())
        elif self.pet.movie is not None:
            self.prime_on_launch()
        self.update_voice_display()

    def activate_voice_api(self):
        self.cancel_preload()
        self.stop_reading()
        from PySide6.QtCore import QSignalBlocker
        with QSignalBlocker(self.voice_pick):
            self.voice_pick.setCurrentIndex(self.voice_pick.findData('api'))
        self.on_channel_change()
        self._warm_wanted = False
        self._cancel_sample()
        self.loop.create_task(engine.stop())
        self.update_voice_display()
        self.listen_hint.setText('语音接口已启用。可以点「试听这句话」。')

    def stop_reading(self):
        self.speech_serial += 1
        task, self.reading = self.reading, None
        if task is not None and not task.done():
            task.cancel()
        if self._pcm is not None:
            self._pcm.close()
            self._pcm=None
        self.stop_audio()
        if not self.shutdown:
            self.update_voice_display()

    def _stop_reading(self):
        self.cancel_preload()
        self.stop_reading()
        if self.busy_kind == 'test':
            self.tts.cancel_pending()
        if self.busy_kind == 'voice' and self.busy:
            self.cancel()
        self.listen_hint.setText('已停止电脑端朗读。')
        self.sound_state.setText('要试听，请点上方「试听这句话」。')

    def release_voice(self):
        self._warm_wanted = False
        self._manual_release = True
        self._cancel_sample()
        self.cancel_preload()
        self.stop_reading()
        self.listen_hint.setText('等当前合成结束后释放模型…')
        generation = self.speech_serial
        async def release():
            await engine.stop()
            if generation == self.speech_serial and not self.shutdown:
                self.listen_hint.setText("已停止预热。需要时点「预热音色」或再次朗读。")
                self.update_voice_display()
        self.loop.create_task(release())

    def read_last(self):
        if not self.history:
            return self.hint.setText('还没有回复。点「试听声音」可以先试音。')
        self.speak(self.history[-1]['content'], self.hint)

    def prewarm(self):
        if self.voice_pick.currentData()=='cosy3':
            self._manual_release = False
            self._warm_wanted = True
            self.speak(None, self.listen_hint)

    def demo_voice(self):
        self.speak(self.sample.text(), self.listen_hint)

    def report_voice_time(self, phone, chat_seconds, elapsed, *, streamed=False, recognition=None, submitted=None):
        if self.shutdown:
            return
        label = self.last_qq_time if phone else self.last_pc_time
        parts = ["QQ" if phone else "电脑"]
        if recognition is not None and not phone:
            parts.append(f"转写 {recognition:.1f} 秒")
        if chat_seconds is not None:
            parts.append(f"等待文字 {chat_seconds:.1f} 秒")
        stage = "准备首段" if streamed else "准备整句"
        parts.append(f"{stage} {elapsed:.1f} 秒")
        if not phone and submitted is not None:
            parts.append("提交播放不足 0.01 秒" if submitted < .01 else f"提交播放 {submitted:.2f} 秒")
        label.setText(" · ".join(parts))
        label.setToolTip("准备声音包括排队、预热和合成。提交成功只表示系统已接收，不含扬声器出声或 QQ 传输延迟。用时仅在本次运行显示。")
        label.show()

    def speak(self, text, status, *, chat_seconds=None, recognition=None):
        if self.shutdown:
            return
        if self.capturing or self.recognizing or (self.busy and self.busy_kind != 'chat'):
            return status.setText('请先结束当前测试、录音或转写。')
        if text is not None:
            if self.muted.isChecked() or self.volume.value()==0:
                return status.setText('电脑端已静音。请在语音页取消静音或调高音量。')
            if not text.strip():
                return status.setText('请先输入要试听的句子。')
        self.stop_reading()
        generation = self.speech_serial
        settings = self.store.data.copy()
        local = self.voice_pick.currentData() == 'cosy3'
        if local and self._manual_release and text is not None:
            self._manual_release = False
            self._warm_wanted = self.pet.movie is not None
        whole = {'cuda': 48, 'lite': 48, 'split': 48, 'cpu': 36}.get(engine.device, 19) if local else 19
        streamed = local and self.incremental.isChecked() and text is not None and len(text) > whole
        limit = 160 if local and not streamed else 500
        status.setText('正在用 CPU 合成芙宁娜的声音，短句也需要数秒…' if local and engine.device == 'cpu' else
                       '正在加载芙宁娜音色，首次使用需要一些时间…' if local and engine.process is None else '正在准备声音…')
        async def run():
            started = monotonic()
            try:
                if text is None:
                    await engine.generate(None)
                    if generation == self.speech_serial and not self.shutdown:
                        status.setText('预热完成。空闲时保持就绪，资源紧张时自动卸载。')
                    return
                if streamed:
                    segments=parts(text[:limit])
                    def live():
                        return (generation==self.speech_serial and not self.shutdown
                                and not self.muted.isChecked() and self.volume.value()>0)
                    player=PcmPlayback(self.volume.value,self.play,live)
                    self._pcm=player
                    async def deliver(packet):
                        await player.feed(packet)
                        if not live():raise asyncio.CancelledError()
                        self.report_voice_time(False, chat_seconds, player.first-started, streamed=True, recognition=recognition)
                        if player.compatible:
                            status.setText('分段播放设备不可用，合成完毕后改用系统播放器。')
                        elif player.started:
                            status.setText(f'正在分段朗读 · 播放器启动用时 {(player.submitted-started):.1f} 秒。')
                        else:status.setText('首段已就绪，正在准备播放。')
                    try:
                        player.prepare()
                        for chunk in segments:
                            if not live():raise asyncio.CancelledError()
                            await engine.stream(chunk,deliver)
                        await player.drain()
                        if live():
                            result='整段已交给系统播放器。' if player.compatible else '朗读完毕。'
                            cut='只读前 500 字。' if len(text)>500 else ''
                            status.setText(f'{result}首段准备 {(player.first-started):.1f} 秒，提交播放 {(player.submitted-started):.1f} 秒。'+cut)
                    finally:
                        player.close()
                        if self._pcm is player:self._pcm=None
                    return
                data = await synthesize(settings, text[:limit])
                if self.shutdown or generation!=self.speech_serial or self.muted.isChecked() or self.volume.value()==0:
                    return
                ready = monotonic()
                self.play(data)
                self.report_voice_time(False, chat_seconds, ready-started,
                                       recognition=recognition, submitted=monotonic()-ready)
                note = f'仅朗读前 {limit} 字。' if len(text)>limit else ''
                if chat_seconds is not None:
                    timing = f'转写 {recognition:.1f} 秒 · ' if recognition is not None else ''
                    timing += f'等待文字 {chat_seconds:.1f} 秒 · 语音 {ready-started:.1f} 秒'
                    status.setText(timing + ' · 已提交播放。' + note)
                else:
                    status.setText(f'合成用时 {ready-started:.1f} 秒，已提交播放。' + note)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if generation==self.speech_serial:
                    detail = str(error) if isinstance(error,Problem) else '未能播放。请检查音频输出或切换音色。'
                    status.setText(detail)
                    if status is self.hint and hasattr(self, 'input_state'):
                        self.input_state.setText('未能朗读。' + detail)
            finally:
                if self.reading is asyncio.current_task():
                    self.reading = None
                    if not self.shutdown:
                        self.update_voice_display()
        self.reading = self.loop.create_task(run())
        self.update_voice_display()
