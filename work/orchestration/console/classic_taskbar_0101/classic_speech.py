"""Hold-to-talk with the desktop shortcut or a draft-only button."""
import asyncio
import audioop
import ctypes
import io
import wave
from time import monotonic

from pathlib import Path
from PySide6.QtCore import QTimer
from ptt_keys import PushToTalk
from orchestration.voice_input.microphone import HoldMicrophone
from services.stt.capswriter import client, terms


class Speech(PushToTalk):
    def setup_speech(self):
        self.mic = HoldMicrophone()
        self.capturing = False
        self.recognizing = False
        self._source = self._target = None
        self._opened = self._start_sound = False
        self._cues = {}
        for phase in ('start', 'end'):
            try:
                self._cues[phase] = (Path(__file__).parent / 'cues' / f'ding_{phase}.wav').read_bytes()
            except OSError:
                pass
        self._preview_end = QTimer(self)
        self._preview_end.setSingleShot(True)
        self._preview_end.timeout.connect(self._preview_finish)
        self._record_generation = 0
        self._transcription = None
        self.player = ctypes.WinDLL('winmm').PlaySoundW
        self.player.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
        self.audio = None
        self.end_hold = QTimer(self)
        self.end_hold.setSingleShot(True)
        self.end_hold.timeout.connect(lambda: self.finish_record(timeout=True))
        self.setup_keys()

    def play(self, data):
        self.stop_audio()
        if len(data) < 44 or int.from_bytes(data[4:8], 'little') != len(data)-8:
            raise ValueError('Incomplete WAV')
        try:
            with wave.open(io.BytesIO(data), 'rb') as src:
                channels, frames = src.getnchannels(), src.getnframes()
                if (src.getsampwidth() != 2 or channels not in (1, 2) or frames <= 0
                        or src.getframerate() <= 0 or src.getcomptype() != 'NONE'):
                    raise ValueError('PCM 16')
                pcm = src.readframes(frames + 1)
                if len(pcm) != frames * channels * 2:
                    raise ValueError('Incomplete PCM')
                output = io.BytesIO()
                with wave.open(output, 'wb') as dst:
                    dst.setparams(src.getparams())
                    dst.writeframes(audioop.mul(pcm, 2, self.volume.value() / 100))
        except (wave.Error, EOFError):
            raise ValueError('PCM 16') from None
        self.audio = ctypes.create_string_buffer(output.getvalue())
        if not self.player(self.audio, None, 7):
            self.audio = None
            raise ValueError('audio output')

    def stop_audio(self):
        if self.audio is not None:
            self.player(None, None, 0)
            self.audio = None

    def _notice(self, text, *, bubble=False):
        self.hint.setText(text)
        if hasattr(self, 'input_state'):
            self.input_state.setText(text)
        if (bubble and not self.shutdown and hasattr(self, 'pet') and self.pet.isVisible()
                and self.store.data['bubble']):
            self.pet.say(text, 4)

    def _cue(self, phase):
        if self.muted.isChecked() or not self.volume.value() or self.shutdown:
            return False
        try:
            self.play(self._cues[phase])
            return True
        except (KeyError, OSError, ValueError):
            if hasattr(self, 'cue_status'):
                self.cue_status.setText('提示音播放失败。请检查输出设备和 cues 文件夹。')
            return False

    def preview_cues(self):
        if self.capturing or self.recognizing or self.busy or self.reading:
            self.cue_status.setText('请等录音、请求或朗读结束后再试听。')
            return
        self._preview_end.stop()
        if self.muted.isChecked() or not self.volume.value():
            self.cue_status.setText('电脑端已静音或音量为零。请到「语音」页调整。')
        elif self._cue('start'):
            self.cue_status.setText('先听开始音，再听结束音。试听不会打开麦克风。')
            self._preview_end.start(480)

    def _preview_finish(self):
        if not (self.capturing or self.recognizing or self.busy or self.reading):
            self._cue('end')

    def _recipient(self):
        d = self.store.data
        return (d['profile'], dict(self.store.chat()), d.get('role_id'), d['persona'], d['notes'])

    def start_record(self, source='button'):
        if self.capturing or self.recognizing or self.shutdown:
            return
        if self.busy:
            self._notice('还有请求正在进行。请等回复或点「停止」，再重新按住说话。',
                         bubble=source == 'shortcut')
            return
        self._preview_end.stop()
        self.stop_reading()
        self._source = source
        self._target = self._recipient() if source == 'shortcut' else None
        self._opened = self._start_sound = False
        self.capturing = True
        self._record_generation += 1
        generation = self._record_generation
        self._notice('正在打开麦克风，请稍候…')

        async def arm():
            if not self.capturing or generation != self._record_generation or self.shutdown:
                return
            try:
                self.mic.start(13 * 32000, lambda: self.record_error(generation))
            except Exception:
                self.record_error(generation)
                return
            if not self.capturing or generation != self._record_generation:
                self.mic.stop()
                return
            self._opened = True
            self.end_hold.start(12000)
            self._start_sound = self._cue('start')
            action = '松开任一键发送' if source == 'shortcut' else '松开转成草稿'
            self._notice(f'正在收音 · {action} · Esc 取消', bubble=source == 'shortcut')
        self.loop.create_task(arm())

    def record_error(self, generation=None):
        if not self.capturing or generation is not None and generation != self._record_generation:
            return
        shortcut = self._source == 'shortcut'
        self.cancel_recording()
        self._notice('录音未完成。请检查麦克风权限和占用情况，再按住说话。', bubble=shortcut)

    def cancel_recording(self):
        self.held.clear()
        if self.capturing:
            self.finish_record(True)
            return True
        if self.recognizing:
            self._record_generation += 1
            shortcut = self._source == 'shortcut'
            self._source = self._target = None
            self.recognizing = False
            if self._transcription is not None:
                self._transcription.cancel()
                self._transcription = None
            self._notice('已取消转写，未发送。原草稿已保留。', bubble=shortcut)
            return True
        return False

    def release_button_record(self):
        if self._source == 'button':
            self.finish_record()

    def finish_record(self, cancel=False, *, timeout=False):
        if not self.capturing:
            if cancel and self.recognizing:
                self.cancel_recording()
            return
        self.capturing = False
        self.end_hold.stop()
        self._record_generation += 1
        generation = self._record_generation
        shortcut = self._source == 'shortcut'
        opened, self._opened = self._opened, False
        try:
            data = self.mic.stop() if opened else None
        except Exception:
            data = None
        if opened:
            self._cue('end')
        send = shortcut and not timeout and hasattr(self, 'send_transcript')
        if cancel or not data or (send and len(data) < 6400):
            self._source = self._target = None
            text = ('已取消收音，未发送。' if cancel else
                    '收音太短。请按住双键，听到开始音后再说话。' if shortcut and (data or not opened) else
                    '没有录到声音。请检查麦克风后重新按住说话。')
            self._notice(text, bubble=shortcut)
            return
        # Exclude the 70 ms start chime from a real recording. The end
        # chime is played only after the input stream is closed.
        if self._start_sound and len(data) >= 6400:
            data = data[2240:]
        self.recognizing = True
        released = monotonic()
        draft_rev = self.edit.document().revision()
        self._notice('已达 12 秒，只转草稿。按 Esc 取消。' if timeout else
                     '本机 CapsWriter 正在转写，按 Esc 取消。', bubble=shortcut)

        async def transcribe():
            try:
                text = terms.rewrite(await client.transcribe_async(data)).strip()
            except Exception:
                if generation == self._record_generation and not self.shutdown:
                    self._notice('转写失败。请检查本机 CapsWriter 6016 服务，再按住说话。',
                                 bubble=shortcut)
                return
            finally:
                if generation == self._record_generation:
                    target = self._target
                    self._source = self._target = self._transcription = None
                    self.recognizing = False
            if generation != self._record_generation or self.shutdown:
                return
            if not text:
                self._notice('没有识别到文字，未发送。请靠近麦克风后再试。', bubble=shortcut)
                return
            if send:
                if self._native is not None and (self._native(True)[2] or not self._allowed()):
                    self._notice('当前收音已取消，未发送。', bubble=True)
                    return
                self._stt_elapsed = monotonic() - released
                try:
                    self.send_transcript(text, target)
                finally:
                    self._stt_elapsed = None
                return
            if self.edit.document().revision() != draft_rev:
                self._notice('草稿已编辑，未插入转写。请重新按住说话。', bubble=shortcut)
                return
            cursor = self.edit.textCursor()
            cursor.clearSelection()
            cursor.insertText(text)
            self.edit.setTextCursor(cursor)
            self._notice('已达 12 秒，只转成草稿。请到常规页核对并发送。' if timeout else
                         '转写已加入草稿。请核对后点「发送」。', bubble=shortcut)
        self._transcription = self.loop.create_task(transcribe())
