"""Bind the original widgets to offline interactions without changing work/."""
from pathlib import Path

from PySide6.QtCore import QTime

import classic_app
import game_panel
from legacy_ui import nav_glyph
from qq_reactions import Choices
from mock_ports import MockConsolePorts, SCENARIOS
from panels import ArrowCombo, row


class PreviewGames(game_panel.GamePanel):
    def __init__(self, folder):
        super().__init__(folder, root=Path(folder) / "empty-receipts")


game_panel.GamePanel = PreviewGames
classic_app.desktop_icon = lambda: nav_glyph("person")


class PreviewWindow(classic_app.Window):
    def __init__(self, *args, ports=None):
        self.mock_ports = ports if ports is not None else MockConsolePorts()
        super().__init__(*args, ports=self.mock_ports)
        self.preview_scenario = ArrowCombo()
        for key, label in SCENARIOS:
            self.preview_scenario.addItem(label, key)
        self.preview_scenario.currentIndexChanged.connect(self._change_preview_scenario)
        row(self.home_runtime_card, "离线预览场景", self.preview_scenario, None)
        self.setWindowTitle("芙宁娜控制台 · r3.15 离线预览 · 退出后清空")
        self.pet.setWindowTitle("静态外观示例")
        self.hint.setText("离线预览 · 可以试发一条消息。输入只在本次会话中使用。")
        self.input_mode.setText("离线预览不会注册全局快捷键或打开麦克风。")
        self.input_state.setText("预览中 · 麦克风未连接")
        self.qq_state.setText("仅演示设置和布局。不会登录 QQ、接收或发送消息。")
        self.listen_hint.setText("预览中可切换选项，不加载模型或播放声音。")
        self.qq_keep.setEnabled(False)
        self.qq_keep_note.setText("预览中，自动接收已禁用。")
        self.reaction_state.setText("公开仓库不包含原版表情素材。")
        self.resource_clock.stop()
        self.voice_clock.stop()
        for form in (self.chat_api, self.tts):
            form.key.setEnabled(False)
            form.key.setPlaceholderText("离线预览，请勿输入密钥")
            form.status.setText("本页使用模拟数据，保存只在本次预览生效。")

    def _footer(self):
        self.footer.setText("离线预览 · 不联网\n关闭后清空演示设置")

    def send(self):
        text = self.edit.toPlainText().strip()
        if not text or text.startswith(("查人设", "查背景", "查记忆", "查旧对话", "查我的记忆",
                                        "记住：", "记住:", "记一下：", "记一下:")):
            return super().send()
        reply = "收到啦！这是离线示例回复。你可以去「外观」试试调整大小和透明度。"
        self.transcript.append_turn(text, reply, self.name, QTime.currentTime().toString("HH:mm"))
        self.edit.clear()
        self.hint.setText("内容仅在当前窗口显示，未发送到任何服务。")
        if self.pet.isVisible() and self.store.data["bubble"]:
            self.pet.say(reply, self.seconds.value())

    def after_pet_launch(self):
        self.hint.setText("图标用于预览大小和位置。语音、全局热键与 QQ 未启动。")

    def speak(self, text, status, **kwargs):
        status.setText("离线预览不播放声音。")

    def prewarm(self):
        self.listen_hint.setText("离线预览不加载语音模型。")

    def prime_on_launch(self, **kwargs):
        self.prewarm()

    def _qq_run(self, action, **kwargs):
        self.qq_state.setText("未执行。预览版未连接 QQ。")
        self._qq_send_note("离线预览不会发出消息。")

    def _login_page(self):
        self.qq_state.setText("预览版不会启动 QQ 或打开登录页。")

    def _qq_forget(self):
        self.qq_reply_state.setText("预览版没有私聊记录。")

    def _edit_social(self, *_):
        self._apply_social(None, self._chosen_social())
        self.qq_social_status.setText("仅预览回复规则，未开启接收。")
        self.qq_social_saved.setText("选项仅在本次预览中有效。")

    def _view_social(self, kind):
        self.qq_social_saved.setText("离线预览没有消息记录。")

    def _clear_social(self, kind):
        self._view_social(kind)

    def _load_reactions(self):
        self._set_reactions(None, self._reaction_options)
        self.reaction_state.setText("预览版不包含表情图片，不调用模型。")

    def _change_reactions(self):
        self._set_reactions(None, Choices(self.reaction_dm.isChecked(), self.reaction_group.isChecked()))

    def _open_gallery(self):
        self.reaction_state.setText("原版表情图片不随公开仓库分发。")

    def _test_reaction(self):
        self.reaction_state.setText("未连接模型，不会发送消息。")

    def _change_preview_scenario(self, *_):
        key = str(self.preview_scenario.currentData() or "normal")
        self.mock_ports.scenario = key
        self.runtime_detail.setText(f"离线预览场景已切换为「{self.preview_scenario.currentText()}」。所有首轮操作将按此场景返回模拟结果。")
