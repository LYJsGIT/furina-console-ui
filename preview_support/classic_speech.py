"""Preview only. No global listener, audio device or microphone is opened."""
from PySide6.QtCore import QTimer


class Speech:
    def setup_speech(self):
        self.capturing = self.recognizing = False
        self.audio = None
        self._preview_end = QTimer(self)

    def start_record(self):
        self.hint.setText("离线预览不会打开麦克风。请用键盘输入。")

    def preview_cues(self):
        self.cue_status.setText("预览版不播放声音。")

    def stop_audio(self):
        self.audio = None

    def cancel_recording(self):
        return False

    def eventFilter(self, obj, event):
        return False

    def leave_local_input(self):
        pass

    def shutdown_ptt(self):
        pass

    def release_button_record(self):
        pass
