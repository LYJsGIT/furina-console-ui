"""r3.15 新增三个一级页（陪伴与提醒、任务与权限、系统与诊断）及首轮 30 项适配层卡片。

所有外部动作默认受权限与服务能力约束：
- 日用模式未接真实服务时，显示禁用原因，不将模拟成功写入正式配置。
- 离线预览模式明确标注「离线预览」，可完整演示正常、未配置、离线、无权限、保存冲突、超时未知与失败回退。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QApplication,
    QFrame, QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from console_ports import phase_badge, phase_hint
from legacy_ui import SectionStack
from memory_page_r3 import ChoiceTabs
from panels import ArrowCombo, Card, Slider, Tick, badge, button, message, row


def _wrap_label(text: str = "") -> QLabel:
    lbl = message(text)
    lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    lbl.setMinimumWidth(0)
    return lbl


def _disabled_btn(text: str, reason: str, style: str = ""):
    btn = button(text, lambda: None, style)
    btn.setEnabled(False)
    btn.setToolTip(reason)
    btn.setAccessibleDescription(reason)
    return btn


def _combo() -> ArrowCombo:
    c = ArrowCombo()
    c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    c.setMinimumWidth(0)
    return c


class ExtendedPages:
    """Mixin for classic_app.Window providing the 3 new top-level pages and Round-1 port cards."""

    def _mode_tag(self) -> str:
        return "离线预览" if getattr(self.ports, "is_mock", False) else "日用模式"

    def _set_phase(self, badge_lbl: QLabel, detail_lbl: QLabel, result: dict) -> None:
        kind, text = phase_badge(result.get("phase", "unknown"))
        badge(badge_lbl, kind, f"{self._mode_tag()} · {text}" if getattr(self.ports, "is_mock", False) else text)
        detail_lbl.setText(phase_hint(result))

    # ------------------------------------------------------------------
    # Group 1 (常规页): 桌宠与控制台分开运行 · 8 项首轮操作
    # status.get, settings.get, settings.patch, shell.start, shell.stop,
    # request.cancel, request.status, runtime.controls
    # ------------------------------------------------------------------
    def _build_home_runtime_card(self) -> Card:
        self._runtime_revision = 1
        self._last_request_id: str | None = None
        card = Card(
            "独立运行与服务状态",
            "桌宠可独立于控制台继续运行。异常项可直接跳往对应设置页；版本冲突或超时会保留当前草稿。",
        )
        card.box.setContentsMargins(14, 11, 14, 11)
        card.box.setSpacing(7)
        self.runtime_phase = QLabel()
        badge(self.runtime_phase, "idle", "待检查")
        card.header.addWidget(self.runtime_phase, 0, Qt.AlignVCenter)

        # Service status chips + jump links on abnormal items
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        self.svc_badges: dict[str, QLabel] = {}
        self.svc_jumps: dict[str, object] = {}
        svc_meta = (
            ("stt", "收音", 6),
            ("tts", "播报", 5),
            ("qq", "QQ", 9),
            ("tasks", "任务", 13),
        )
        for idx, (key, title, target_page) in enumerate(svc_meta):
            r, c = divmod(idx, 2)
            tile = QFrame()
            tile.setObjectName("serviceTile")
            lbl = QLabel(title)
            lbl.setObjectName("label")
            b = QLabel()
            badge(b, "idle", "未知")
            jump_btn = button("设置", lambda p=target_page: self.jump(p), "ghost")
            jump_btn.setToolTip(f"跳转到「{title}」对应设置页")
            self.svc_badges[key] = b
            self.svc_jumps[key] = jump_btn
            cell = QHBoxLayout(tile)
            cell.setContentsMargins(10, 6, 8, 6)
            cell.setSpacing(6)
            cell.addWidget(lbl)
            cell.addWidget(b)
            cell.addStretch(1)
            cell.addWidget(jump_btn)
            grid.addWidget(tile, r, c)
        card.box.addLayout(grid)

        # Lifecycle buttons (separate hide / close panel / start pet / stop pet)
        self.rt_refresh_btn = button("刷新状态", self._rt_refresh_status)
        self.rt_start_btn = button("独立启动/唤回", self._rt_shell_start)
        self.rt_stop_btn = button("仅停桌宠", self._rt_shell_stop)
        self.rt_close_panel_btn = button("仅关面板", self.hide, "ghost")
        self.rt_close_panel_btn.setToolTip("关闭控制台面板窗口，桌宠与后台任务继续运行。")
        row(card, self.rt_refresh_btn, self.rt_start_btn, self.rt_stop_btn, self.rt_close_panel_btn, None)

        # Independent runtime controls: mic mute, focus mode, mute all
        self.rt_mic_mute = Tick("关麦")
        self.rt_mic_mute.setToolTip("停止麦克风采集，恢复全部静音时保留此项状态。")
        self.rt_focus = Tick("专注模式")
        self.rt_focus.setToolTip("暂停主动打扰，保留用户主动发起的对话。")
        self.rt_mute_all = Tick("全部静音")
        self.rt_mute_all.setToolTip("同时停止桌宠朗读与采集，解除后恢复此前关麦状态。")
        self.rt_mic_mute.toggled.connect(lambda on: self._rt_control("mic_mute", on))
        self.rt_focus.toggled.connect(lambda on: self._rt_control("focus", on))
        self.rt_mute_all.toggled.connect(lambda on: self._rt_control("mute_all", on))
        row(card, self.rt_mic_mute, self.rt_focus, self.rt_mute_all, None)

        # Settings revision + request status / cancel row
        self.rt_settings_get_btn = button("读取版本", self._rt_settings_get, "ghost")
        self.rt_settings_patch_btn = button("提交设置组", self._rt_settings_patch)
        self.rt_req_status_btn = button("核查结果", self._rt_request_status, "ghost")
        self.rt_req_cancel_btn = button("取消本窗操作", self._rt_request_cancel, "ghost")
        row(card, self.rt_settings_get_btn, self.rt_settings_patch_btn,
            self.rt_req_status_btn, self.rt_req_cancel_btn, None)

        self.runtime_detail = _wrap_label("未读取后台状态。点「刷新状态」核对服务与版本。")
        card.box.addWidget(self.runtime_detail)
        return card

    def _rt_refresh_status(self):
        self.port_runner.run(
            "runtime.status",
            lambda: self.ports.runtime.status_get(),
            self._on_rt_status,
            scopes=("global",),
        )

    def _on_rt_status(self, result: dict):
        self._set_phase(self.runtime_phase, self.runtime_detail, result)
        payload = result.get("payload") or {}
        services = payload.get("services") or {}
        observed = payload.get("observed_at") or "未知"
        for key, b in self.svc_badges.items():
            info = services.get(key) if isinstance(services, dict) else None
            if isinstance(info, dict):
                st = str(info.get("state", "unknown"))
                label = str(info.get("label", st))
                kind = "ok" if st in ("ok", "ready", "running") else ("saved" if st in ("idle", "standby") else "err")
                badge(b, kind, label)
            else:
                badge(b, "err" if result.get("phase") == "offline" else "idle", "未知")
        if result.get("revision") is not None:
            self._runtime_revision = int(result["revision"])
        self.runtime_detail.setText(f"{phase_hint(result)} · 最近观测：{observed} · 版本 r{self._runtime_revision}")

    def _rt_settings_get(self):
        self.port_runner.run(
            "runtime.settings_get",
            lambda: self.ports.runtime.settings_get(),
            self._on_rt_settings_get,
            scopes=("global",),
        )

    def _on_rt_settings_get(self, result: dict):
        if result.get("revision") is not None:
            self._runtime_revision = int(result["revision"])
        self._set_phase(self.runtime_phase, self.runtime_detail, result)

    def _rt_settings_patch(self):
        patch = {
            "size": self.store.data.get("size", 360),
            "opacity": self.store.data.get("opacity", 100),
            "focus": self.rt_focus.isChecked(),
        }
        self.port_runner.run(
            "runtime.settings_patch",
            lambda: self.ports.runtime.settings_patch(revision=self._runtime_revision, patch=patch),
            self._on_rt_settings_patch,
            scopes=("global",),
        )

    def _on_rt_settings_patch(self, result: dict):
        if result.get("request_id"):
            self._last_request_id = str(result["request_id"])
        if result.get("phase") in ("applied", "saved") and result.get("revision") is not None:
            self._runtime_revision = int(result["revision"])
        self._set_phase(self.runtime_phase, self.runtime_detail, result)

    def _rt_shell_start(self):
        self.port_runner.run(
            "runtime.shell_start",
            lambda: self.ports.runtime.shell_start(),
            lambda res: self._set_phase(self.runtime_phase, self.runtime_detail, res),
            scopes=("global",),
        )

    def _rt_shell_stop(self):
        self.port_runner.run(
            "runtime.shell_stop",
            lambda: self.ports.runtime.shell_stop(),
            lambda res: self._set_phase(self.runtime_phase, self.runtime_detail, res),
            scopes=("global",),
        )

    def _rt_request_cancel(self):
        target = self._last_request_id or "current_window"
        self.port_runner.run(
            "runtime.request_cancel",
            lambda: self.ports.runtime.request_cancel(target=target),
            lambda res: self._set_phase(self.runtime_phase, self.runtime_detail, res),
            scopes=("global",),
        )

    def _rt_request_status(self):
        req_id = self._last_request_id or "req-last"
        self.port_runner.run(
            "runtime.request_status",
            lambda: self.ports.runtime.request_status(request_id=req_id),
            lambda res: self._set_phase(self.runtime_phase, self.runtime_detail, res),
            scopes=("global",),
        )

    def _rt_control(self, control: str, enabled: bool):
        if getattr(self, "_syncing_rt_controls", False):
            return
        self.port_runner.run(
            f"runtime.control.{control}",
            lambda: self.ports.runtime.runtime_controls(
                control=control, enabled=enabled, revision=self._runtime_revision
            ),
            lambda res: self._on_rt_control(control, enabled, res),
            scopes=("global",),
        )

    def _on_rt_control(self, control: str, enabled: bool, result: dict):
        if result.get("phase") not in ("applied", "completed", "saved"):
            # Revert UI toggle if backend refused / offline / conflict
            widget = {"mic_mute": self.rt_mic_mute, "focus": self.rt_focus, "mute_all": self.rt_mute_all}.get(control)
            if widget is not None:
                with QSignalBlocker(widget):
                    widget.setChecked(not enabled)
        elif result.get("revision") is not None:
            self._runtime_revision = int(result["revision"])
        self._set_phase(self.runtime_phase, self.runtime_detail, result)

    # ------------------------------------------------------------------
    # Group 2 (皮肤页): 完整角色预设切换 · 3 项首轮操作
    # preset.catalog, preset.preview, preset.switch (+ skins.import 占位)
    # ------------------------------------------------------------------
    def _build_preset_card(self) -> Card:
        self._preset_revision = 1
        self._preset_can_switch = False
        card = Card(
            "完整角色预设切换",
            "区别于上方「仅换肤」：完整预设联动形象、七种情感音色、人设、背景、唤醒词与记忆域。切换前须预检，失败自动回退。",
        )
        self.preset_phase = QLabel()
        badge(self.preset_phase, "idle", "待预检")
        card.header.addWidget(self.preset_phase, 0, Qt.AlignVCenter)

        self.preset_combo = _combo()
        self.preset_combo.addItem("芙宁娜 · 完整预设 v3.15", "preset-furina")
        self.preset_combo.addItem("三月 · 示例预设 v1.0", "preset-march")
        self.preset_combo.addItem("损坏音色包（用于演示回退）", "preset-broken-voice")
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selection_changed)

        self.preset_catalog_btn = button("刷新预设目录", self._preset_load_catalog)
        self.preset_preview_btn = button("预检差异", self._preset_preview)
        self.preset_switch_btn = button("确认切换预设", self._preset_switch, "primary")
        self.preset_switch_btn.setEnabled(False)
        self.preset_switch_btn.setToolTip("请先点击「预检差异」，无关键资源缺失后才可确认切换。")
        row(card, "角色预设", self.preset_combo)
        row(card, self.preset_catalog_btn, self.preset_preview_btn, self.preset_switch_btn, None)

        self.preset_detail = _wrap_label("只换皮不影响人设与记忆；切换完整角色预设会隔离旧角色回调与缓存。")
        card.box.addWidget(self.preset_detail)

        # Round-2 disabled entry for skins.import
        self.skin_import_btn = _disabled_btn(
            "导入皮肤目录（后续）",
            "需先接入本机资产暂存（assets.stage）与 skins.import 校验服务，当前已禁用。",
        )
        row(card, self.skin_import_btn, _wrap_label("皮肤导入校验完成后开放，失败沿用当前皮肤。"))
        return card

    def _on_preset_selection_changed(self, *_):
        self.port_runner.bump("role")
        self._preset_can_switch = False
        self.preset_switch_btn.setEnabled(False)
        self.preset_detail.setText("已更换候选预设，旧预检结果已作废。请重新点「预检差异」。")

    def _preset_load_catalog(self):
        self.port_runner.run(
            "preset.catalog",
            lambda: self.ports.presets.preset_catalog(),
            self._on_preset_catalog,
            scopes=("role",),
        )

    def _on_preset_catalog(self, result: dict):
        self._set_phase(self.preset_phase, self.preset_detail, result)
        items = (result.get("payload") or {}).get("items")
        if isinstance(items, list) and items:
            with QSignalBlocker(self.preset_combo):
                self.preset_combo.clear()
                for it in items:
                    if isinstance(it, dict):
                        self.preset_combo.addItem(str(it.get("label", it.get("id", "预设"))), str(it.get("id", "")))

    def _preset_preview(self):
        preset_id = str(self.preset_combo.currentData() or "")
        self.port_runner.run(
            "preset.preview",
            lambda: self.ports.presets.preset_preview(preset=preset_id, revision=self._preset_revision),
            self._on_preset_preview,
            scopes=("role",),
        )

    def _on_preset_preview(self, result: dict):
        payload = result.get("payload") or {}
        can_switch = bool(payload.get("can_switch")) and result.get("phase") in ("completed", "pending_confirmation", "applied", "saved")
        self._preset_can_switch = can_switch
        self.preset_switch_btn.setEnabled(can_switch)
        changes = payload.get("changes") or []
        missing = payload.get("missing_resources") or []
        self._set_phase(self.preset_phase, self.preset_detail, result)
        if changes or missing:
            extra = []
            if changes:
                extra.append("变更范围：" + "、".join(str(x) for x in changes))
            if missing:
                extra.append("缺失资源（禁止切换）：" + "、".join(str(x) for x in missing))
            self.preset_detail.setText(f"{phase_hint(result)}\n" + "；".join(extra))

    def _preset_switch(self):
        preset_id = str(self.preset_combo.currentData() or "")
        self.port_runner.bump("role")
        self.port_runner.run(
            "preset.switch",
            lambda: self.ports.presets.preset_switch(preset=preset_id, revision=self._preset_revision),
            self._on_preset_switch,
            scopes=("role",),
        )

    def _on_preset_switch(self, result: dict):
        payload = result.get("payload") or {}
        if result.get("revision") is not None:
            self._preset_revision = int(result["revision"])
        self._set_phase(self.preset_phase, self.preset_detail, result)
        if payload.get("rollback"):
            self.preset_detail.setText(
                f"{phase_hint(result)} · 已自动回退至上一可用预设：{payload.get('active_preset', '原预设')}。"
            )

    # ------------------------------------------------------------------
    # Group 3 (语音输入页): 麦克风、共享识别与试录 · 3 项首轮操作
    # audio.devices, stt.probe, audio.test (+ wake.* / stt.rewritePreview 占位)
    # ------------------------------------------------------------------
    def _build_speech_diag_card(self) -> tuple[Card, Card]:
        diag = Card(
            "麦克风设备、共享识别与试录",
            "复用本机共享 CapsWriter（仅重连，不启停外部识别服务）。试录与电平仅在本机运行，不发给模型。",
        )
        self.stt_phase = QLabel()
        badge(self.stt_phase, "idle", "待检测")
        diag.header.addWidget(self.stt_phase, 0, Qt.AlignVCenter)

        self.mic_device_combo = _combo()
        self.mic_device_combo.addItem("默认输入设备（待枚举）", "default")
        self.audio_refresh_btn = button("枚举设备", self._speech_enum_devices)
        self.stt_probe_btn = button("探测/重连 CapsWriter", self._speech_probe_stt)
        row(diag, "输入设备", self.mic_device_combo)
        row(diag, self.audio_refresh_btn, self.stt_probe_btn, None)

        self.mic_level = QProgressBar()
        self.mic_level.setRange(0, 100)
        self.mic_level.setValue(0)
        self.mic_level.setTextVisible(True)
        self.mic_level.setFormat("输入电平 %p%")
        self.mic_level.setMaximumHeight(18)
        diag.box.addWidget(self.mic_level)

        self.audio_rec_btn = button("本机试录", lambda: self._speech_audio_test("record"))
        self.audio_play_btn = button("回放样本", lambda: self._speech_audio_test("play"))
        self.audio_stop_btn = button("停止/取消", lambda: self._speech_audio_test("cancel"), "ghost")
        row(diag, self.audio_rec_btn, self.audio_play_btn, self.audio_stop_btn, None)

        self.stt_diag_detail = _wrap_label("未执行设备枚举或 CapsWriter 探测。设备缺失时仍可打字对话。")
        diag.box.addWidget(self.stt_diag_detail)

        # Round-2 placeholder card for wake & rewrite preview
        wake_card = Card(
            "呼名唤醒与专名改写（后续接入）",
            "保留组合键按住说话；呼名、参考录音与专名对照试验需等本机唤醒服务就绪后启用，不引入第二套识别模型。",
        )
        wake_mode = _combo()
        wake_mode.addItems(["按键按住说话（当前可用）", "呼名唤醒（待接入）", "免按键（待接入）"])
        wake_mode.setEnabled(False)
        wake_mode.setToolTip("wake.mode 属于后续轮次，当前保持按键模式。")
        row(wake_card, "触发模式", wake_mode)
        row(
            wake_card,
            _disabled_btn("参考录音管理（后续）", "wake.samples / wake.record / wake.play / wake.directory 尚未接入真实服务。"),
            _disabled_btn("专名改写试验（后续）", "stt.rewritePreview 尚未接入真实服务，仅影响电脑桌宠语音转写。"),
            None,
        )
        return diag, wake_card

    def _speech_enum_devices(self):
        self.port_runner.run(
            "speech.devices",
            lambda: self.ports.speech_input.audio_devices(),
            self._on_audio_devices,
            scopes=("global",),
        )

    def _on_audio_devices(self, result: dict):
        self._set_phase(self.stt_phase, self.stt_diag_detail, result)
        payload = result.get("payload") or {}
        inputs = payload.get("inputs") or []
        outputs = payload.get("outputs") or []
        if isinstance(inputs, list) and inputs:
            with QSignalBlocker(self.mic_device_combo):
                self.mic_device_combo.clear()
                for dev in inputs:
                    if isinstance(dev, dict):
                        self.mic_device_combo.addItem(str(dev.get("label", dev.get("id", "设备"))), str(dev.get("id", "")))
        if isinstance(outputs, list) and outputs and hasattr(self, "speaker_device_combo"):
            with QSignalBlocker(self.speaker_device_combo):
                self.speaker_device_combo.clear()
                for dev in outputs:
                    if isinstance(dev, dict):
                        self.speaker_device_combo.addItem(str(dev.get("label", dev.get("id", "设备"))), str(dev.get("id", "")))

    def _speech_probe_stt(self):
        self.port_runner.run(
            "speech.stt_probe",
            lambda: self.ports.speech_input.stt_probe(mode="reconnect"),
            lambda res: self._set_phase(self.stt_phase, self.stt_diag_detail, res),
            scopes=("global",),
        )

    def _speech_audio_test(self, action: str):
        dev = str(self.mic_device_combo.currentData() or "default")
        self.port_runner.run(
            "speech.audio_test",
            lambda: self.ports.speech_input.audio_test(action=action, device_ref=dev),
            self._on_audio_test,
            scopes=("global",),
        )

    def _on_audio_test(self, result: dict):
        self._set_phase(self.stt_phase, self.stt_diag_detail, result)
        level = (result.get("payload") or {}).get("level")
        if isinstance(level, (int, float)):
            self.mic_level.setValue(max(0, min(100, int(level))))

    # ------------------------------------------------------------------
    # Group 4 (语音页): 音源目录、输出设备与七种情感入口 · 1 项首轮操作
    # voices.list (+ voice.reload / voice.audition 占位，绝不加显存策略选择器)
    # ------------------------------------------------------------------
    def _build_voice_catalog_card(self) -> Card:
        card = Card(
            "输出设备、可用音源与情感试听",
            "资源预热与卸载由系统自动管理（不提供策略选择器）。语音服务不可用时仍可正常文字聊天。",
        )
        self.voice_catalog_phase = QLabel()
        badge(self.voice_catalog_phase, "idle", "待刷新")
        card.header.addWidget(self.voice_catalog_phase, 0, Qt.AlignVCenter)

        self.speaker_device_combo = _combo()
        self.speaker_device_combo.addItem("默认输出设备（与输入共用枚举）", "default")
        self.voices_refresh_btn = button("刷新可用音源", self._voice_list_refresh)
        self.voice_devices_btn = button("枚举输出设备", self._speech_enum_devices, "ghost")
        row(card, "输出设备", self.speaker_device_combo)
        row(card, self.voices_refresh_btn, self.voice_devices_btn, None)

        self.emotion_combo = _combo()
        for emo in ("正常", "骄傲", "慵懒", "低落", "害羞", "担心", "生气"):
            self.emotion_combo.addItem(emo, emo)
        self.voice_audition_btn = _disabled_btn(
            "试听情感与表情（后续）",
            "voice.audition 属于后续轮次，仅本机试听，不发 QQ，打断后回待机。",
        )
        self.voice_reload_btn = _disabled_btn(
            "检查并重载音色（后续）",
            "voice.reload 属于后续轮次，失败将保留上一可用音色。",
        )
        row(card, "情感", self.emotion_combo, self.voice_audition_btn)
        row(card, self.voice_reload_btn, None)

        self.voice_catalog_detail = _wrap_label("点「刷新可用音源」查询当前可用音源、音色与情感支持。")
        card.box.addWidget(self.voice_catalog_detail)
        return card

    def _voice_list_refresh(self):
        self.port_runner.run(
            "voice.list",
            lambda: self.ports.speech_output.voices_list(),
            self._on_voices_list,
            scopes=("role",),
        )

    def _on_voices_list(self, result: dict):
        self._set_phase(self.voice_catalog_phase, self.voice_catalog_detail, result)
        payload = result.get("payload") or {}
        voices = payload.get("voices") or []
        emotions = payload.get("emotions") or []
        if voices:
            names = "、".join(str(v.get("label", v) if isinstance(v, dict) else v) for v in voices[:5])
            emo_text = "、".join(str(e) for e in emotions) if emotions else "正常"
            self.voice_catalog_detail.setText(f"{phase_hint(result)}\n可用音色：{names}；支持情感：{emo_text}")

    # ------------------------------------------------------------------
    # Group 5 (QQ 页): 绑定分层状态、撤权、主动通知策略与回执 · 5 项首轮操作
    # binding.status, binding.confirm, binding.revoke, notify.policy, notify.outbox
    # ------------------------------------------------------------------
    def _build_qq_handover_card(self) -> Card:
        self._qq_binding_version = 1
        self._qq_policy_revision = 1
        card = Card(
            "绑定状态、主动通知策略与投递回执",
            "分层展示桥接、登录与接收状态（已登录 ≠ 接收中）。主动通知仅限已绑定本人私聊，未知结果不补发。",
        )
        self.qq_bind_phase = QLabel()
        badge(self.qq_bind_phase, "idle", "待核对")
        card.header.addWidget(self.qq_bind_phase, 0, Qt.AlignVCenter)

        # Layered status badges
        self.qq_layer_bridge = QLabel()
        self.qq_layer_login = QLabel()
        self.qq_layer_recv = QLabel()
        badge(self.qq_layer_bridge, "idle", "桥未启动")
        badge(self.qq_layer_login, "idle", "待登录")
        badge(self.qq_layer_recv, "idle", "未接收")
        row(card, "分层状态", self.qq_layer_bridge, self.qq_layer_login, self.qq_layer_recv, None)

        self.qq_bind_status_btn = button("查询绑定状态", self._qq_binding_status)
        self.qq_bind_confirm_btn = button("确认唯一私聊对象", self._qq_binding_confirm, "primary")
        self.qq_bind_revoke_btn = button("撤销绑定", self._qq_binding_revoke, "danger")
        row(card, self.qq_bind_status_btn, self.qq_bind_confirm_btn, self.qq_bind_revoke_btn, None)

        # Independent notification policy controls
        self.qq_notify_task = Tick("任务结果通知")
        self.qq_notify_greet = Tick("离席问候")
        self.qq_notify_help = Tick("游戏截图求助")
        self.qq_notify_dnd = Tick("免打扰")
        row(card, self.qq_notify_task, self.qq_notify_greet, None)
        row(card, self.qq_notify_help, self.qq_notify_dnd, None)

        self.qq_policy_save_btn = button("保存通知策略", self._qq_notify_policy_save)
        self.qq_outbox_btn = button("查看发送队列与回执", self._qq_notify_outbox)
        row(card, self.qq_policy_save_btn, self.qq_outbox_btn, None)

        # Round-2 disabled entries
        row(
            card,
            _disabled_btn("取消未发通知（后续）", "notify.cancel 尚未接入真实投递队列，越过提交点只查结果。"),
            _disabled_btn("双端共享范围（后续）", "memory.share 尚未接入，群聊不得读取本人私聊记忆。"),
            None,
        )

        self.qq_bind_detail = _wrap_label("点「查询绑定状态」检查当前绑定版本、桥接状态与发送队列。")
        card.box.addWidget(self.qq_bind_detail)
        return card

    def _qq_binding_status(self):
        self.port_runner.run(
            "qq.binding_status",
            lambda: self.ports.qq.binding_status(channel="qq_private"),
            self._on_qq_binding_status,
            scopes=("binding",),
        )

    def _on_qq_binding_status(self, result: dict):
        self._set_phase(self.qq_bind_phase, self.qq_bind_detail, result)
        payload = result.get("payload") or {}
        if payload.get("binding_version") is not None:
            self._qq_binding_version = int(payload["binding_version"])
        bridge_s = str(payload.get("bridge_state", "桥未启动"))
        login_s = str(payload.get("login_state", "待登录"))
        recv_s = str(payload.get("receive_state", "未接收"))
        badge(self.qq_layer_bridge, "ok" if "已连接" in bridge_s or "运行" in bridge_s else "idle", bridge_s)
        badge(self.qq_layer_login, "ok" if "已登录" in login_s else "idle", login_s)
        badge(self.qq_layer_recv, "ok" if "接收中" in recv_s else ("err" if "撤权" in recv_s or "掉线" in recv_s else "saved"), recv_s)

    def _qq_binding_confirm(self):
        self.port_runner.bump("binding")
        self.port_runner.run(
            "qq.binding_confirm",
            lambda: self.ports.qq.binding_confirm(
                pair_ref="pair-self-demo",
                confirmation="user_confirmed",
                revision=self._qq_binding_version,
            ),
            self._on_qq_binding_status,
            scopes=("binding",),
        )

    def _qq_binding_revoke(self):
        self.port_runner.bump("binding")
        self.port_runner.run(
            "qq.binding_revoke",
            lambda: self.ports.qq.binding_revoke(
                binding_version=self._qq_binding_version,
                confirmation="user_revoked",
            ),
            self._on_qq_binding_revoke,
            scopes=("binding",),
        )

    def _on_qq_binding_revoke(self, result: dict):
        self._set_phase(self.qq_bind_phase, self.qq_bind_detail, result)
        if result.get("phase") == "revoked":
            badge(self.qq_layer_recv, "err", "已撤权")

    def _qq_notify_policy_save(self):
        policy = {
            "task": self.qq_notify_task.isChecked(),
            "greeting": self.qq_notify_greet.isChecked(),
            "game_help": self.qq_notify_help.isChecked(),
            "dnd": self.qq_notify_dnd.isChecked(),
        }
        self.port_runner.run(
            "qq.notify_policy",
            lambda: self.ports.qq.notify_policy(
                binding_version=self._qq_binding_version,
                policy=policy,
                revision=self._qq_policy_revision,
            ),
            self._on_qq_policy,
            scopes=("binding",),
        )

    def _on_qq_policy(self, result: dict):
        if result.get("revision") is not None:
            self._qq_policy_revision = int(result["revision"])
        self._set_phase(self.qq_bind_phase, self.qq_bind_detail, result)

    def _qq_notify_outbox(self):
        self.port_runner.run(
            "qq.notify_outbox",
            lambda: self.ports.qq.notify_outbox(binding_version=self._qq_binding_version),
            self._on_qq_outbox,
            scopes=("binding",),
        )

    def _on_qq_outbox(self, result: dict):
        self._set_phase(self.qq_bind_phase, self.qq_bind_detail, result)
        events = (result.get("payload") or {}).get("events") or []
        if isinstance(events, list) and events:
            lines = [f"• {e.get('id', '?')} [{e.get('category', '')}] {e.get('stage', '未知')}" for e in events[:4] if isinstance(e, dict)]
            self.qq_bind_detail.setText(f"{phase_hint(result)}\n" + "\n".join(lines))

    # ------------------------------------------------------------------
    # Group 7 (游戏日常页): 后台计划同步与运行回执 · 3 项首轮操作
    # daily.read, daily.save, daily.progress (+ 后续 7 项禁用入口；不恢复「监督领奖」)
    # ------------------------------------------------------------------
    def _build_daily_handover_card(self) -> Card:
        self._daily_revision = 1
        card = Card(
            "后台计划同步与运行回执",
            "「保存计划」不会启动游戏。无回执时显示待核实；普通重试、AI 介入与人工代操分别计数。",
        )
        self.daily_phase = QLabel()
        badge(self.daily_phase, "idle", "待同步")
        card.header.addWidget(self.daily_phase, 0, Qt.AlignVCenter)

        self.daily_read_btn = button("读取后台计划", self._daily_port_read)
        self.daily_save_btn = button("同步保存计划", self._daily_port_save, "primary")
        self.daily_progress_btn = button("查询运行进度", self._daily_port_progress)
        row(card, self.daily_read_btn, self.daily_save_btn, self.daily_progress_btn, None)

        # Round-2 disabled actions (explicitly no game launch from frontend)
        row(
            card,
            _disabled_btn("角色与区服绑定（后续）", "daily.bind 尚未接入，禁止从前端直接读取游戏账号信息。"),
            _disabled_btn("启停后台定时（后续）", "daily.schedule 尚未接入，保存计划不等于启用定时执行。"),
            None,
        )
        row(
            card,
            _disabled_btn("启动前预检（后续）", "daily.preflight 需先完成授权链，当前禁用。"),
            _disabled_btn("执行 / 暂停 / 求助（后续）", "daily.start / control / help / answer 均在授权链完整前禁用。"),
            None,
        )

        self.daily_detail = _wrap_label("点「读取后台计划」核对四槽位版本，或点「查询运行进度」查看断点与回执。")
        card.box.addWidget(self.daily_detail)
        return card

    def _daily_port_read(self):
        self.port_runner.run(
            "daily.read",
            lambda: self.ports.daily.daily_read(),
            self._on_daily_read,
            scopes=("account",),
        )

    def _on_daily_read(self, result: dict):
        if result.get("revision") is not None:
            self._daily_revision = int(result["revision"])
        self._set_phase(self.daily_phase, self.daily_detail, result)

    def _daily_port_save(self):
        rows = []
        for slot in ("gi_a", "gi_b", "sr", "zzz"):
            form = self.games.forms.get(slot)
            if form is not None:
                rows.append(form.row())
        self.port_runner.run(
            "daily.save",
            lambda: self.ports.daily.daily_save(revision=self._daily_revision, rows=rows),
            self._on_daily_save,
            scopes=("account",),
        )

    def _on_daily_save(self, result: dict):
        if result.get("phase") in ("saved", "applied") and result.get("revision") is not None:
            self._daily_revision = int(result["revision"])
        self._set_phase(self.daily_phase, self.daily_detail, result)

    def _daily_port_progress(self):
        self.port_runner.run(
            "daily.progress",
            lambda: self.ports.daily.daily_progress(),
            self._on_daily_progress,
            scopes=("account",),
        )

    def _on_daily_progress(self, result: dict):
        self._set_phase(self.daily_phase, self.daily_detail, result)
        payload = result.get("payload") or {}
        runs = payload.get("runs") or []
        inter = payload.get("interventions") or {}
        if isinstance(runs, list) and runs:
            lines = [f"• {r.get('slot', '?')}：{r.get('stage', '待核实')}（耗时 {r.get('elapsed_s', '?')}s）" for r in runs[:4] if isinstance(r, dict)]
            if isinstance(inter, dict) and inter:
                lines.append(
                    f"接手计数：自动重试 {inter.get('auto_retry', 0)} · AI 介入 {inter.get('ai', 0)} · 人工代操 {inter.get('manual', 0)}"
                )
            self.daily_detail.setText(f"{phase_hint(result)}\n" + "\n".join(lines))

    # ------------------------------------------------------------------
    # NEW PAGE 12: 「陪伴与提醒」 (companion)
    # ------------------------------------------------------------------
    def companion_page(self):
        self.companion_tabs = ChoiceTabs({"companion": "主动陪伴与屏幕", "reminders": "本地日程与提醒"}, "memoryMode")
        self.companion_stack = SectionStack()

        # --- Sub-tab 0: 主动陪伴、专注与屏幕权限 ---
        comp_box = QWidget()
        comp_lay = QVBoxLayout(comp_box)
        comp_lay.setContentsMargins(0, 0, 0, 0)
        comp_lay.setSpacing(12)

        proactive = Card(
            "主动陪伴策略（草稿入口）",
            "控制主动搭话频率、安静时段与触达渠道（桌面或手机择一）。用户开始说话或切角色时立即取消待发内容。",
        )
        self.comp_phase = QLabel()
        badge(self.comp_phase, "idle", "后续接入")
        proactive.header.addWidget(self.comp_phase, 0, Qt.AlignVCenter)

        self.comp_enable = Tick("允许主动陪伴（草稿）")
        self.comp_backoff = Tick("未回应自动降频")
        self.comp_backoff.setChecked(True)
        row(proactive, self.comp_enable, self.comp_backoff, None)

        self.comp_daily_cap = Slider("每日上限", 0, 10, 3, note="次")
        self.comp_interval = Slider("最短间隔", 15, 240, 60, note="分钟")
        proactive.box.addWidget(self.comp_daily_cap)
        proactive.box.addWidget(self.comp_interval)

        self.comp_presence = _combo()
        self.comp_presence.addItems(["自动检测离席", "手动离席（仅手机）", "已返回电脑"])
        self.comp_channel = _combo()
        self.comp_channel.addItems(["桌面与手机择一触达", "仅桌面气泡/语音", "仅已绑定本人 QQ"])
        row(proactive, "在席状态", self.comp_presence)
        row(proactive, "触达渠道", self.comp_channel)
        row(
            proactive,
            _disabled_btn("应用在席状态（后续）", "presence.set 属于后续轮次，真实触达未启用。"),
            _disabled_btn("模拟搭话判定（后续）", "companion.preview 属于后续轮次，仅用于解释静默原因，不发消息。"),
            None,
        )
        comp_lay.addWidget(proactive)

        screen = Card(
            "看屏幕权限（默认关闭）",
            "本机屏幕预览、游戏截图求助与发送云端完全分开授权。无视觉模型时仅按文字工作，撤销后立即停止采集。",
        )
        self.screen_status = QLabel()
        badge(self.screen_status, "idle", "已关闭")
        screen.header.addWidget(self.screen_status, 0, Qt.AlignVCenter)
        screen.box.addWidget(_wrap_label("当前采集区域：未选择 · 使用目的：无 · 目标去向：未授权"))
        row(
            screen,
            _disabled_btn("预览本地采集区域（后续）", "screen.preview 尚未接入，默认不采集屏幕。"),
            _disabled_btn("授予限期屏幕权限（后续）", "screen.permission 尚未接入，禁止自动上传截图。"),
            _disabled_btn("立即停止采集", "当前未开启屏幕采集。"),
            None,
        )
        comp_lay.addWidget(screen)
        self.companion_stack.addWidget(comp_box)

        # --- Sub-tab 1: 本地日程与主动提醒 ---
        rem_box = QWidget()
        rem_lay = QVBoxLayout(rem_box)
        rem_lay.setContentsMargins(0, 0, 0, 0)
        rem_lay.setSpacing(12)

        rem_create = Card(
            "自然语言提醒草稿（扩展轮次）",
            "先解析为未生效草稿并展示绝对日期与时区，确认后才写入。睡眠恢复后最多补一次符合条件的最近提醒。",
        )
        self.rem_phase = QLabel()
        badge(self.rem_phase, "idle", "扩展预留")
        rem_create.header.addWidget(self.rem_phase, 0, Qt.AlignVCenter)

        self.rem_input = QLineEdit()
        self.rem_input.setPlaceholderText("例如：下周五晚上八点提醒我整理周报（当前仅作草稿示例）")
        rem_create.box.addWidget(self.rem_input)
        row(
            rem_create,
            _disabled_btn("解析草稿（扩展）", "reminder.parse 属于扩展轮次，尚未接入本地提醒服务。"),
            _disabled_btn("确认保存提醒（扩展）", "reminder.save 属于扩展轮次，需先解析并核对绝对日期。"),
            None,
        )
        rem_lay.addWidget(rem_create)

        rem_list = Card("待办、已完成与错过记录", "支持单次/重复、每日清单重置时间、延期、完成与取消。")
        rem_list.box.addWidget(_wrap_label("当前暂无本地日程记录（扩展轮次 reminder.list / reminder.action 待接入）。"))
        rem_lay.addWidget(rem_list)
        self.companion_stack.addWidget(rem_box)

        self.companion_tabs.currentIndexChanged.connect(self.companion_stack.setCurrentIndex)
        self.companion_tabs.setCurrentIndex(0)

        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(self.companion_tabs)
        lay.addWidget(self.companion_stack)
        return [holder]

    # ------------------------------------------------------------------
    # NEW PAGE 13: 「任务与权限」 (tasks) · 5 项首轮操作 + 消息草稿子页
    # assistant.list, task.list, task.read, task.cancel, emergency.set
    # ------------------------------------------------------------------
    def tasks_page(self):
        self._emergency_active = False
        self._task_revision = 1
        self.tasks_tabs = ChoiceTabs({"assistants": "助手与任务中心", "drafts": "第三方消息草稿"}, "memoryMode")
        self.tasks_stack = SectionStack()

        # --- Sub-tab 0: 助手与任务 ---
        t_box = QWidget()
        t_lay = QVBoxLayout(t_box)
        t_lay.setContentsMargins(0, 0, 0, 0)
        t_lay.setSpacing(12)

        # Global Emergency Stop
        estop = Card(
            "全局急停",
            "一键停止受控任务与外部动作。显式解除急停后不会自动续跑旧任务。",
        )
        self.estop_badge = QLabel()
        badge(self.estop_badge, "ok", "未触发")
        estop.header.addWidget(self.estop_badge, 0, Qt.AlignVCenter)
        self.estop_activate_btn = button("触发全局急停", lambda: self._tasks_emergency(True), "danger")
        self.estop_release_btn = button("显式解除急停", lambda: self._tasks_emergency(False))
        self.estop_release_btn.setEnabled(False)
        row(estop, self.estop_activate_btn, self.estop_release_btn, None)
        self.estop_detail = _wrap_label("当前未触发急停。原型范围仅覆盖受控网关，扩大覆盖前请核对范围。")
        estop.box.addWidget(self.estop_detail)
        t_lay.addWidget(estop)

        # Installed Assistants (assistant.list)
        asst = Card(
            "外部助手与权限",
            "DSH、Codex、待核实的 gsh 分开探测。默认只读且未授权，授权链完整前禁止执行外部写入或发送。",
        )
        self.asst_phase = QLabel()
        badge(self.asst_phase, "idle", "待探测")
        asst.header.addWidget(self.asst_phase, 0, Qt.AlignVCenter)
        self.asst_refresh_btn = button("探测已安装助手", self._tasks_list_assistants)
        row(
            asst,
            self.asst_refresh_btn,
            _disabled_btn("授予有限范围（后续）", "assistant.grant 需与任务预览/审批成组交付，当前禁用。"),
            _disabled_btn("撤销权限（后续）", "assistant.revoke 属于后续轮次。"),
            None,
        )
        self.asst_detail = _wrap_label("点「探测已安装助手」列出各适配器的连接状态、版本与可授权能力。")
        asst.box.addWidget(self.asst_detail)
        t_lay.addWidget(asst)

        # Task Center (task.list, task.read, task.cancel)
        tc = Card(
            "任务队列与详情",
            "区分取消中（cancelling）与已停止（cancelled）。仅拿到任务号不等于完成。",
        )
        self.task_phase = QLabel()
        badge(self.task_phase, "idle", "待查询")
        tc.header.addWidget(self.task_phase, 0, Qt.AlignVCenter)

        self.task_filter = _combo()
        for label, val in (("全部任务", "all"), ("运行中", "running"), ("待审批", "pending_confirmation"), ("历史任务", "history")):
            self.task_filter.addItem(label, val)
        self.task_picker = _combo()
        self.task_picker.addItem("请先刷新任务列表", "")
        self.task_list_btn = button("刷新任务", self._tasks_list)
        self.task_read_btn = button("查看详情", self._tasks_read, "primary")
        self.task_cancel_btn = button("取消所选任务", self._tasks_cancel, "danger")
        row(tc, "筛选", self.task_filter, self.task_list_btn)
        row(tc, "任务", self.task_picker)
        row(tc, self.task_read_btn, self.task_cancel_btn, None)
        row(
            tc,
            _disabled_btn("预览计划（后续）", "task.plan 属于后续轮次，不执行外部动作。"),
            _disabled_btn("确认提交（后续）", "task.submit 需在授权链完整后开放。"),
            _disabled_btn("审批步骤（后续）", "task.decide 属于后续轮次。"),
            None,
        )
        row(
            tc,
            _disabled_btn("查看审计记录（后续）", "audit.list 属于后续轮次，不返回凭据或聊天正文。"),
            None,
        )
        self.task_detail = _wrap_label("点「刷新任务」查看运行中、待审批和历史任务。")
        tc.box.addWidget(self.task_detail)
        t_lay.addWidget(tc)
        self.tasks_stack.addWidget(t_box)

        # --- Sub-tab 1: 第三方消息草稿 ---
        d_box = QWidget()
        d_lay = QVBoxLayout(d_box)
        d_lay.setContentsMargins(0, 0, 0, 0)
        d_lay.setSpacing(12)

        draft_card = Card(
            "手动粘贴草稿助手（仅本地编辑与复制）",
            "默认只出草稿，不连接外部应用或代发消息。未来接入指定应用后也须逐条确认收件人与正文。",
        )
        self.draft_src = QPlainTextEdit()
        self.draft_src.setPlaceholderText("在此粘贴需要摘要、拟回复或改语气的文字…")
        self.draft_src.setFixedHeight(88)
        draft_card.box.addWidget(self.draft_src)

        self.draft_op = _combo()
        self.draft_op.addItems(["摘要要点", "拟定回复", "改柔和语气", "改正式语气"])
        self.draft_gen_btn = button("生成离线草稿", self._draft_local_preview, "primary")
        self.draft_copy_btn = button("复制草稿", self._draft_copy, "ghost")
        row(draft_card, "操作", self.draft_op, self.draft_gen_btn, self.draft_copy_btn)

        self.draft_out = QPlainTextEdit()
        self.draft_out.setPlaceholderText("生成的草稿将显示在这里，可自由修改后手动复制。")
        self.draft_out.setFixedHeight(88)
        draft_card.box.addWidget(self.draft_out)
        self.draft_status = _wrap_label("草稿仅停留在当前窗口，不会发送给任何外部应用。")
        draft_card.box.addWidget(self.draft_status)
        row(
            draft_card,
            _disabled_btn("核对获准会话（扩展）", "draft.target 属于扩展轮次，禁止凭昵称推定收件人。"),
            _disabled_btn("确认发送（默认禁用）", "draft.submit 默认禁用，改字或换人后确认立即失效。"),
            None,
        )
        d_lay.addWidget(draft_card)
        self.tasks_stack.addWidget(d_box)

        self.tasks_tabs.currentIndexChanged.connect(self.tasks_stack.setCurrentIndex)
        self.tasks_tabs.setCurrentIndex(0)

        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(self.tasks_tabs)
        lay.addWidget(self.tasks_stack)
        return [holder]

    def _tasks_emergency(self, active: bool):
        self.port_runner.run(
            "tasks.emergency",
            lambda: self.ports.tasks.emergency_set(active=active),
            lambda res: self._on_tasks_emergency(active, res),
            scopes=("global",),
        )

    def _on_tasks_emergency(self, active: bool, result: dict):
        self._set_phase(self.estop_badge, self.estop_detail, result)
        if result.get("phase") in ("applied", "completed"):
            self._emergency_active = active
            self.estop_release_btn.setEnabled(active)
            if active:
                badge(self.estop_badge, "err", "急停生效中")
            else:
                badge(self.estop_badge, "ok", "已解除 · 不续跑旧动作")

    def _tasks_list_assistants(self):
        self.port_runner.run(
            "tasks.assistants",
            lambda: self.ports.tasks.assistant_list(),
            self._on_tasks_assistants,
            scopes=("global",),
        )

    def _on_tasks_assistants(self, result: dict):
        self._set_phase(self.asst_phase, self.asst_detail, result)
        adapters = (result.get("payload") or {}).get("adapters") or []
        if isinstance(adapters, list) and adapters:
            lines = [
                f"• {a.get('name', a.get('id', '?'))}（{a.get('state', '未知')}）· 能力：{a.get('capability', '未授权')}"
                for a in adapters if isinstance(a, dict)
            ]
            self.asst_detail.setText(f"{phase_hint(result)}\n" + "\n".join(lines))

    def _tasks_list(self):
        f = {"status": str(self.task_filter.currentData() or "all")}
        self.port_runner.run(
            "tasks.list",
            lambda: self.ports.tasks.task_list(filter=f),
            self._on_tasks_list,
            scopes=("global",),
        )

    def _on_tasks_list(self, result: dict):
        self._set_phase(self.task_phase, self.task_detail, result)
        items = (result.get("payload") or {}).get("items") or []
        if isinstance(items, list) and items:
            with QSignalBlocker(self.task_picker):
                self.task_picker.clear()
                for it in items:
                    if isinstance(it, dict):
                        tid = str(it.get("task_id", ""))
                        self.task_picker.addItem(f"{tid} · {it.get('title', '任务')}（{it.get('phase', '未知')}）", tid)

    def _tasks_read(self):
        tid = str(self.task_picker.currentData() or "task-demo-01")
        self.port_runner.run(
            "tasks.read",
            lambda: self.ports.tasks.task_read(task_id=tid),
            self._on_tasks_read,
            scopes=("global",),
        )

    def _on_tasks_read(self, result: dict):
        self._set_phase(self.task_phase, self.task_detail, result)
        payload = result.get("payload") or {}
        if payload.get("task_id"):
            self.task_detail.setText(
                f"{phase_hint(result)}\n任务：{payload.get('task_id')} · 当前步骤：{payload.get('current_step', '未知')} · 结果：{payload.get('outcome', '待核实')}"
            )

    def _tasks_cancel(self):
        tid = str(self.task_picker.currentData() or "task-demo-01")
        self.port_runner.run(
            "tasks.cancel",
            lambda: self.ports.tasks.task_cancel(task_id=tid, revision=self._task_revision),
            lambda res: self._set_phase(self.task_phase, self.task_detail, res),
            scopes=("global",),
        )

    def _draft_local_preview(self):
        src = self.draft_src.toPlainText().strip()
        if not src:
            self.draft_status.setText("请先在上方粘贴需要处理的文本。")
            return
        op = self.draft_op.currentText()
        preview_text = f"[{op} · 本地草稿示例]\n{src[:120]}" + ("…" if len(src) > 120 else "")
        self.draft_out.setPlainText(preview_text)
        self.draft_status.setText("已生成本地草稿（未连接外部模型或应用）。请核对后手动复制。")

    def _draft_copy(self):
        text = self.draft_out.toPlainText().strip()
        if not text:
            self.draft_status.setText("草稿为空，无可复制内容。")
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(text)
        self.draft_status.setText("已复制到剪贴板，未发送至任何外部会话。")

    # ------------------------------------------------------------------
    # NEW PAGE 14: 「系统与诊断」 (system) · 2 项首轮操作
    # autostart.set, diagnostics.summary (+ service.restart / preview / export / recovery)
    # ------------------------------------------------------------------
    def system_page(self):
        boot = Card(
            "开机自启与启动对象",
            "显示系统实际读回状态。只开控制台面板与同时启动桌宠分开设置。",
        )
        self.autostart_phase = QLabel()
        badge(self.autostart_phase, "idle", "待读回")
        boot.header.addWidget(self.autostart_phase, 0, Qt.AlignVCenter)

        self.autostart_toggle = Tick("开机自动启动")
        self.autostart_target = _combo()
        self.autostart_target.addItems(["仅启动桌宠（推荐）", "仅打开控制台面板", "同时启动桌宠与面板"])
        self.autostart_apply_btn = button("应用开机自启", self._sys_autostart_apply, "primary")
        row(boot, self.autostart_toggle, self.autostart_apply_btn, None)
        row(boot, "启动对象", self.autostart_target)
        self.autostart_detail = _wrap_label("未读取系统自启项。点「应用开机自启」提交并读回系统实际状态。")
        boot.box.addWidget(self.autostart_detail)

        diag = Card(
            "资源占用、延迟与服务健康",
            "缺测或过期指标标为「未知」，不伪报绿色正常。语音资源自动管理，不提供显存策略选择器。",
        )
        self.diag_phase = QLabel()
        badge(self.diag_phase, "idle", "待采集")
        diag.header.addWidget(self.diag_phase, 0, Qt.AlignVCenter)

        metrics_grid = QGridLayout()
        metrics_grid.setHorizontalSpacing(14)
        metrics_grid.setVerticalSpacing(6)
        self.diag_vals: dict[str, QLabel] = {}
        for idx, (k, title) in enumerate((
            ("cpu_percent", "CPU 占用"),
            ("memory_mib", "内存占用"),
            ("vram_mib", "显存占用"),
            ("first_audio_ms", "首音耗时"),
            ("stt_ms", "识别耗时"),
            ("observed_at", "最近采集"),
        )):
            r, c = divmod(idx, 2)
            lbl = QLabel(title)
            lbl.setObjectName("sub")
            val = QLabel("未知")
            val.setObjectName("label")
            self.diag_vals[k] = val
            metrics_grid.addWidget(lbl, r, c * 2)
            metrics_grid.addWidget(val, r, c * 2 + 1)
        metrics_grid.setColumnStretch(1, 1)
        metrics_grid.setColumnStretch(3, 1)
        diag.box.addLayout(metrics_grid)

        self.diag_refresh_btn = button("刷新诊断摘要", self._sys_diag_refresh, "primary")
        row(diag, self.diag_refresh_btn, None)
        self.diag_detail = _wrap_label("点「刷新诊断摘要」获取服务健康、资源占用与降级原因。")
        diag.box.addWidget(self.diag_detail)

        recover = Card(
            "受控恢复、脱敏日志导出与版本回退（后续接入）",
            "仅重启本项目自管服务（CapsWriter 仅重连）。日志导出默认排除账号、密钥、聊天、音频与截图，须先预览再导出。",
        )
        row(
            recover,
            _disabled_btn("重启自管服务（后续）", "service.restart 尚未核定目标服务，禁止重启外部 CapsWriter。"),
            _disabled_btn("预览脱敏报告（后续）", "diagnostics.preview 属于后续轮次。"),
            None,
        )
        row(
            recover,
            _disabled_btn("导出已审阅报告（后续）", "diagnostics.export 需先完成预览，且范围变化后须重新预览。"),
            _disabled_btn("查看备份与回退条件（后续）", "recovery.inspect 仅只读，安装迁移交由受控发布工具执行。"),
            None,
        )
        return [boot, diag, recover]

    def _sys_autostart_apply(self):
        enabled = self.autostart_toggle.isChecked()
        self.port_runner.run(
            "system.autostart",
            lambda: self.ports.diagnostics.autostart_set(enabled=enabled),
            self._on_sys_autostart,
            scopes=("global",),
        )

    def _on_sys_autostart(self, result: dict):
        self._set_phase(self.autostart_phase, self.autostart_detail, result)
        payload = result.get("payload") or {}
        if result.get("phase") not in ("applied", "saved", "completed"):
            # Do not claim applied if offline/denied/failed
            return
        if "enabled" in payload:
            with QSignalBlocker(self.autostart_toggle):
                self.autostart_toggle.setChecked(bool(payload["enabled"]))

    def _sys_diag_refresh(self):
        self.port_runner.run(
            "system.diagnostics",
            lambda: self.ports.diagnostics.diagnostics_summary(),
            self._on_sys_diag,
            scopes=("global",),
        )

    def _on_sys_diag(self, result: dict):
        self._set_phase(self.diag_phase, self.diag_detail, result)
        payload = result.get("payload") or {}
        fmt = {
            "cpu_percent": lambda v: f"{v}%",
            "memory_mib": lambda v: f"{v} MiB",
            "vram_mib": lambda v: f"{v} MiB",
            "first_audio_ms": lambda v: f"{v} ms",
            "stt_ms": lambda v: f"{v} ms",
            "observed_at": lambda v: str(v),
        }
        for key, lbl in self.diag_vals.items():
            val = payload.get(key)
            lbl.setText("未知" if val is None else fmt[key](val))
