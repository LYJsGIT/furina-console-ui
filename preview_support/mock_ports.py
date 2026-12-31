"""r3.15 隔离离线预览模拟适配层。

完整覆盖首轮 30 项前端操作，仅在预览进程内使用内存模拟数据，
绝不触碰真实服务、个人资料、QQ 或游戏进程。
支持切换 7 种演示场景：normal / unconfigured / offline / denied / conflict / timeout / rollback。
"""
from __future__ import annotations

import asyncio
from typing import Any, Mapping

from console_ports import DailyRow, UiResult, UnavailableConsolePorts, make_result

SCENARIOS = (
    ("normal", "正常演示"),
    ("unconfigured", "未配置"),
    ("offline", "服务离线"),
    ("denied", "无权限"),
    ("conflict", "保存冲突"),
    ("timeout", "超时（结果未知）"),
    ("rollback", "失败回退"),
)


class _MockRuntime:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.revision = 3
        self.controls = {"mic_mute": False, "focus": False, "mute_all": False}
        self._last_mic_before_mute_all = False

    async def status_get(self) -> UiResult:
        guard = self.root.guard("status.get")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            revision=self.revision,
            reason="离线预览模拟状态（非本机真实服务）。",
            payload={
                "observed_at": "2027-01-01 05:00:00",
                "available_actions": ["shell.start", "shell.stop", "runtime.controls", "settings.patch"],
                "services": {
                    "stt": {"state": "ready", "label": "CapsWriter 就绪"},
                    "tts": {"state": "ready", "label": "本地音色就绪"},
                    "qq": {"state": "standby", "label": "桥未启动"},
                    "tasks": {"state": "ready", "label": "受控网关空闲"},
                },
            },
        )

    async def settings_get(self) -> UiResult:
        guard = self.root.guard("settings.get")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            revision=self.revision,
            reason="已读取离线预览脱敏设置。",
            payload={"visible_fields": ["size", "opacity", "focus"], "effective_fields": dict(self.controls)},
        )

    async def settings_patch(self, *, revision: int, patch: Mapping[str, object]) -> UiResult:
        req = self.root.next_req("patch")
        if self.root.scenario == "conflict":
            return make_result(
                "conflict",
                request_id=req,
                revision=self.revision + 1,
                reason="另一窗口已提交较新版本，当前草稿已保留，请核对差异后再提交。",
                payload={"conflicts": list(patch.keys())},
            )
        if self.root.scenario == "timeout":
            return make_result(
                "unknown",
                request_id=req,
                revision=revision,
                reason="提交超时，草稿已保留。请点「核查结果」按请求号确认，切勿盲目重复写入。",
                payload={"submission_state": "unknown"},
            )
        guard = self.root.guard("settings.patch", req=req)
        if guard is not None:
            return guard
        self.revision += 1
        return make_result(
            "applied",
            request_id=req,
            revision=self.revision,
            reason="离线预览设置组已应用。",
            payload={"applied": list(patch.keys()), "restart_required": [], "conflicts": []},
        )

    async def shell_start(self) -> UiResult:
        guard = self.root.guard("shell.start")
        if guard is not None:
            return guard
        return make_result(
            "applied",
            request_id=self.root.next_req("shell"),
            revision=self.revision,
            reason="离线预览：已连接已有桌宠实例（未重复加载语音）。",
            payload={"instance_state": "running", "progress": 100},
        )

    async def shell_stop(self) -> UiResult:
        guard = self.root.guard("shell.stop")
        if guard is not None:
            return guard
        return make_result(
            "pending_confirmation",
            request_id=self.root.next_req("stop"),
            revision=self.revision,
            reason="离线预览：仅停止桌宠前检测到 1 个待核对任务，需确认影响范围。",
            payload={"affected": ["pet_shell"], "stopped": False, "pending": ["task-demo-01"]},
        )

    async def request_cancel(self, *, target: str) -> UiResult:
        guard = self.root.guard("request.cancel")
        if guard is not None:
            return guard
        return make_result(
            "cancelled",
            request_id=target,
            reason="已取消本窗口未提交操作（不等同于取消外部后台任务）。",
            payload={"submission_state": "cancelled"},
        )

    async def request_status(self, *, request_id: str) -> UiResult:
        if self.root.scenario == "timeout":
            return make_result(
                "unknown",
                request_id=request_id,
                reason="仍未查到最终回执，保持未知状态，禁止自动重发。",
                payload={"submission_state": "unknown"},
            )
        guard = self.root.guard("request.status", req=request_id)
        if guard is not None:
            return guard
        return make_result(
            "completed",
            request_id=request_id,
            revision=self.revision,
            reason="已核查到该请求号在离线预览中的最终状态。",
            payload={"submission_state": "completed", "result_ref": request_id},
        )

    async def runtime_controls(self, *, control: str, enabled: bool, revision: int) -> UiResult:
        if self.root.scenario == "conflict":
            return make_result("conflict", revision=self.revision + 1, reason="版本冲突，开关已回退。")
        guard = self.root.guard("runtime.controls")
        if guard is not None:
            return guard
        if control == "mute_all":
            if enabled:
                self._last_mic_before_mute_all = self.controls["mic_mute"]
                self.controls["mute_all"] = True
                self.controls["mic_mute"] = True
            else:
                self.controls["mute_all"] = False
                self.controls["mic_mute"] = self._last_mic_before_mute_all
        else:
            self.controls[control] = enabled
        self.revision += 1
        return make_result(
            "applied",
            revision=self.revision,
            reason=f"离线预览：{control} 已设为 {'开启' if enabled else '关闭'}（QQ 语音单独控制）。",
            payload={
                "capture_enabled": not self.controls["mic_mute"],
                "playback_enabled": not self.controls["mute_all"],
                "focus_enabled": self.controls["focus"],
            },
        )


class _MockPresets:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.active = "preset-furina"
        self.revision = 1

    async def preset_catalog(self, *, cursor: str | None = None) -> UiResult:
        guard = self.root.guard("preset.catalog")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            revision=self.revision,
            reason="离线预览：已列出整套角色预设（区别于仅换肤）。",
            payload={
                "current_preset": self.active,
                "items": [
                    {"id": "preset-furina", "label": "芙宁娜 · 完整预设 v3.15"},
                    {"id": "preset-march", "label": "三月 · 示例预设 v1.0"},
                    {"id": "preset-broken-voice", "label": "损坏音色包（演示缺失/回退）"},
                ],
            },
        )

    async def preset_preview(self, *, preset: str, revision: int) -> UiResult:
        guard = self.root.guard("preset.preview")
        if guard is not None:
            return guard
        if preset == "preset-broken-voice":
            return make_result(
                "failed",
                revision=self.revision,
                reason="检测到关键情感音色缺失，已禁止确认切换。",
                payload={
                    "changes": ["形象", "七种情感音色", "人设与记忆域"],
                    "missing_resources": ["voice/angry.wav", "voice/shy.wav"],
                    "can_switch": False,
                },
            )
        return make_result(
            "pending_confirmation",
            revision=self.revision,
            reason="预检通过。全局关麦、静音与专注不会被新角色覆盖。",
            payload={
                "changes": ["形象", "七种情感音色", "人设", "背景", "唤醒词", "记忆域"],
                "missing_resources": [],
                "can_switch": True,
            },
        )

    async def preset_switch(self, *, preset: str, revision: int) -> UiResult:
        if self.root.delay_seconds > 0:
            await asyncio.sleep(self.root.delay_seconds)
        req = self.root.next_req("preset")
        if self.root.scenario == "rollback" or preset == "preset-broken-voice":
            return make_result(
                "failed",
                request_id=req,
                revision=self.revision,
                reason="音色文件校验失败，已自动回退到上一可用预设。",
                payload={
                    "operation_id": req,
                    "stage": "rolled_back",
                    "active_preset": self.active,
                    "rollback": True,
                },
            )
        guard = self.root.guard("preset.switch", req=req)
        if guard is not None:
            return guard
        self.active = preset
        self.revision += 1
        return make_result(
            "applied",
            request_id=req,
            revision=self.revision,
            reason=f"离线预览：已切换完整预设至 {preset}，旧角色回调已隔离。",
            payload={"operation_id": req, "stage": "done", "active_preset": preset, "rollback": False},
        )


class _MockSpeechInput:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root

    async def audio_devices(self) -> UiResult:
        guard = self.root.guard("audio.devices")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：已枚举模拟输入与输出设备（不访问本机真实麦克风）。",
            payload={
                "inputs": [
                    {"id": "mic-default", "label": "默认麦克风（离线模拟）"},
                    {"id": "mic-usb", "label": "USB 桌面麦克风（离线模拟）"},
                ],
                "outputs": [
                    {"id": "spk-default", "label": "默认扬声器（离线模拟）"},
                    {"id": "spk-headset", "label": "头戴式耳机（离线模拟）"},
                ],
                "default_input": "mic-default",
                "default_output": "spk-default",
            },
        )

    async def stt_probe(self, *, mode: str) -> UiResult:
        guard = self.root.guard("stt.probe")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：模拟 CapsWriter 127.0.0.1:6016 重连成功（仅重连，不启停外部服务）。",
            payload={"connection_state": "connected", "latency_ms": 18},
        )

    async def audio_test(self, *, action: str, device_ref: str | None = None, sample_ref: str | None = None) -> UiResult:
        guard = self.root.guard("audio.test")
        if guard is not None:
            return guard
        levels = {"record": 64, "play": 48, "cancel": 0, "stop": 0}
        phase = "running" if action == "record" else ("cancelled" if action == "cancel" else "completed")
        return make_result(
            phase,
            reason=f"离线预览：本机试录动作「{action}」已完成（不发送给模型）。",
            payload={"level": levels.get(action, 0), "sample_ref": "local-sample-demo"},
        )


class _MockSpeechOutput:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root

    async def voices_list(self) -> UiResult:
        guard = self.root.guard("voices.list")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：已获取可用音源与七种情感支持清单。",
            payload={
                "providers": ["cosy3", "system", "api"],
                "voices": [
                    {"id": "cosy3", "label": "芙宁娜 · CosyVoice 3 0.5B"},
                    {"id": "sys-zh", "label": "Windows 中文女声"},
                ],
                "current_voice": "cosy3",
                "emotions": ["正常", "骄傲", "慵懒", "低落", "害羞", "担心", "生气"],
            },
        )


class _MockQQ:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.binding_version = 2
        self.revoked = False

    async def binding_status(self, *, channel: str) -> UiResult:
        guard = self.root.guard("binding.status")
        if guard is not None:
            return guard
        if self.revoked:
            return make_result(
                "revoked",
                revision=self.binding_version,
                reason="离线预览：绑定已撤销，已停止后续投递。",
                payload={
                    "account_hint": "已撤权",
                    "binding_version": self.binding_version,
                    "bridge_state": "桥已连接（模拟）",
                    "login_state": "已登录（模拟）",
                    "receive_state": "已撤权",
                },
            )
        return make_result(
            "completed",
            revision=self.binding_version,
            reason="离线预览：已登录但不等于接收中，群聊不会继承本人私聊授权。",
            payload={
                "account_hint": "本人私聊（脱敏 ****1234）",
                "binding_version": self.binding_version,
                "bridge_state": "桥已连接（模拟）",
                "login_state": "已登录（模拟）",
                "receive_state": "已登录未接收",
                "permissions": ["private_notify_preview"],
            },
        )

    async def binding_confirm(self, *, pair_ref: str, confirmation: str, revision: int) -> UiResult:
        guard = self.root.guard("binding.confirm")
        if guard is not None:
            return guard
        self.revoked = False
        self.binding_version += 1
        return make_result(
            "applied",
            revision=self.binding_version,
            reason="离线预览：已确认唯一本人私聊对象（禁止按昵称匹配）。",
            payload={
                "binding_version": self.binding_version,
                "bridge_state": "桥已连接（模拟）",
                "login_state": "已登录（模拟）",
                "receive_state": "接收中（离线模拟）",
                "scope": "self_private_only",
            },
        )

    async def binding_revoke(self, *, binding_version: int, confirmation: str) -> UiResult:
        guard = self.root.guard("binding.revoke")
        if guard is not None:
            return guard
        self.revoked = True
        self.binding_version += 1
        return make_result(
            "revoked",
            revision=self.binding_version,
            reason="离线预览：已撤销绑定并作废待发队列（不能收回已发消息）。",
            payload={"revoked": True, "cancelled_count": 1, "pending_count": 0},
        )

    async def notify_policy(self, *, binding_version: int, policy: Mapping[str, object], revision: int) -> UiResult:
        if self.root.scenario == "conflict":
            return make_result("conflict", revision=revision + 1, reason="通知策略版本冲突，草稿已保留。")
        guard = self.root.guard("notify.policy")
        if guard is not None:
            return guard
        return make_result(
            "saved",
            revision=revision + 1,
            reason="离线预览：任务通知、问候与求助策略已分别保存（仅限本人私聊）。",
            payload={"effective_policy": dict(policy)},
        )

    async def notify_outbox(self, *, binding_version: int, cursor: str | None = None, event_id: str | None = None) -> UiResult:
        guard = self.root.guard("notify.outbox")
        if guard is not None:
            return guard
        return make_result(
            "partial",
            reason="离线预览：平台接受不等于已送达或实听，未知状态不自动补发。",
            payload={
                "events": [
                    {"id": "evt-01", "category": "任务通知", "stage": "平台已接受（待送达回执）"},
                    {"id": "evt-02", "category": "离席问候", "stage": "结果未知（不补发）"},
                ]
            },
        )


class _MockTasks:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.emergency = False

    async def assistant_list(self, *, cursor: str | None = None) -> UiResult:
        guard = self.root.guard("assistant.list")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：DSH、Codex、gsh 已分别探测，未知适配器默认不启用。",
            payload={
                "adapters": [
                    {"id": "dsh", "name": "DSH", "state": "已探测 · 仅只读示例", "capability": "只读查询（未授写权）"},
                    {"id": "codex", "name": "Codex", "state": "未连接", "capability": "需单独授权"},
                    {"id": "gsh", "name": "gsh（待核实）", "state": "未知 · 已禁用", "capability": "禁止启用"},
                ]
            },
        )

    async def task_list(self, *, filter: Mapping[str, object], cursor: str | None = None) -> UiResult:
        guard = self.root.guard("task.list")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：以下为模拟只读任务列表。",
            payload={
                "items": [
                    {"task_id": "task-demo-01", "title": "模拟只读目录核对", "phase": "pending_confirmation"},
                    {"task_id": "task-demo-02", "title": "模拟日志摘要任务", "phase": "running"},
                    {"task_id": "task-demo-03", "title": "模拟已取消任务", "phase": "cancelled"},
                ]
            },
        )

    async def task_read(self, *, task_id: str) -> UiResult:
        guard = self.root.guard("task.read")
        if guard is not None:
            return guard
        return make_result(
            "running",
            request_id=task_id,
            reason="离线预览：仅拿到任务号不算完成，请以最终核实步骤为准。",
            payload={
                "task_id": task_id,
                "current_step": "步骤 2/3 · 等待人工确认只读范围",
                "artifacts": ["preview-summary.txt（模拟引用）"],
                "outcome": "等待确认",
            },
        )

    async def task_cancel(self, *, task_id: str, revision: int) -> UiResult:
        guard = self.root.guard("task.cancel")
        if guard is not None:
            return guard
        return make_result(
            "cancelling",
            request_id=task_id,
            revision=revision,
            reason="离线预览：已发送取消请求（取消中，等待停止回执，不撤销已执行的外部动作）。",
            payload={"task_id": task_id, "stop_state": "cancelling"},
        )

    async def emergency_set(self, *, active: bool) -> UiResult:
        guard = self.root.guard("emergency.set")
        if guard is not None:
            return guard
        self.emergency = active
        return make_result(
            "applied",
            reason=(
                "离线预览：全局急停已触发，拒绝新外部操作。"
                if active
                else "离线预览：全局急停已显式解除，旧动作不会自动续跑。"
            ),
            payload={"active": active, "affected": ["gateway"], "pending": []},
        )


class _MockDaily:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.revision = 4

    async def daily_read(self) -> UiResult:
        guard = self.root.guard("daily.read")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            revision=self.revision,
            reason="离线预览：已读取四槽位后台计划版本（仅计划，不代表执行状态）。",
            payload={"rows": ["gi_a", "gi_b", "sr", "zzz"]},
        )

    async def daily_save(self, *, revision: int, rows: list[DailyRow]) -> UiResult:
        req = self.root.next_req("daily")
        if self.root.scenario == "conflict":
            return make_result(
                "conflict",
                request_id=req,
                revision=self.revision + 1,
                reason="四槽位计划版本冲突，当前表单草稿已保留，未覆盖。",
            )
        guard = self.root.guard("daily.save", req=req)
        if guard is not None:
            return guard
        self.revision += 1
        return make_result(
            "saved",
            request_id=req,
            revision=self.revision,
            reason=f"离线预览：已保存 {len(rows)} 个槽位计划（仅保存，不会启动游戏）。",
            payload={"rows": rows, "changed_fields": ["plan"]},
        )

    async def daily_progress(self, *, run_id: str | None = None, slot: str | None = None, game_day: str | None = None) -> UiResult:
        guard = self.root.guard("daily.progress")
        if guard is not None:
            return guard
        return make_result(
            "partial",
            reason="离线预览：部分槽位待核实，无回执不标完成。",
            payload={
                "runs": [
                    {"slot": "gi_a（原神大号）", "stage": "已核实树脂消耗 · 余 40", "elapsed_s": 182},
                    {"slot": "sr（崩铁）", "stage": "结算画面待核实", "elapsed_s": 95},
                ],
                "interventions": {"auto_retry": 1, "ai": 0, "manual": 1},
            },
        )


class _MockDiagnostics:
    def __init__(self, root: "MockConsolePorts") -> None:
        self.root = root
        self.autostart = False

    async def autostart_set(self, *, enabled: bool) -> UiResult:
        guard = self.root.guard("autostart.set")
        if guard is not None:
            return guard
        self.autostart = enabled
        return make_result(
            "applied",
            reason=f"离线预览：系统读回开机自启为「{'开启' if enabled else '关闭'}」（未改动真实注册表）。",
            payload={"enabled": enabled, "launch_target": "pet_only"},
        )

    async def diagnostics_summary(self) -> UiResult:
        if self.root.scenario == "unconfigured":
            return make_result(
                "unconfigured",
                reason="离线预览：部分传感器未配置，缺测指标标为「未知」，不报正常。",
                payload={"cpu_percent": None, "memory_mib": None, "vram_mib": None, "first_audio_ms": None, "stt_ms": None, "observed_at": "未知"},
            )
        guard = self.root.guard("diagnostics.summary")
        if guard is not None:
            return guard
        return make_result(
            "completed",
            reason="离线预览：模拟资源与延迟摘要（语音资源自动管理，无策略选择器）。",
            payload={
                "cpu_percent": 11.4,
                "memory_mib": 412,
                "vram_mib": 1480,
                "first_audio_ms": 920,
                "stt_ms": 340,
                "observed_at": "2027-01-01 05:00:00",
            },
        )


class MockConsolePorts(UnavailableConsolePorts):
    """隔离离线预览端口集合：实现首轮 30 项并支持 7 种故障/状态演示场景。"""

    is_mock: bool = True

    def __init__(self) -> None:
        super().__init__()
        self.scenario: str = "normal"
        self.delay_seconds: float = 0.0
        self._seq: int = 0
        self.runtime = _MockRuntime(self)
        self.presets = _MockPresets(self)
        self.speech_input = _MockSpeechInput(self)
        self.speech_output = _MockSpeechOutput(self)
        self.qq = _MockQQ(self)
        self.tasks = _MockTasks(self)
        self.daily = _MockDaily(self)
        self.diagnostics = _MockDiagnostics(self)

    def next_req(self, prefix: str) -> str:
        self._seq += 1
        return f"mock-{prefix}-{self._seq:03d}"

    def guard(self, op: str, *, req: str | None = None) -> UiResult | None:
        sc = self.scenario
        if sc == "unconfigured":
            return make_result("unconfigured", request_id=req, reason=f"{op}：离线预览演示「未配置」状态。")
        if sc == "offline":
            return make_result("offline", request_id=req, reason=f"{op}：离线预览演示「服务离线」状态，操作未执行。")
        if sc == "denied":
            return make_result("denied", request_id=req, reason=f"{op}：离线预览演示「无权限」状态，已拦截。")
        if sc == "timeout":
            return make_result("unknown", request_id=req or self.next_req("to"), reason=f"{op}：离线预览演示「超时结果未知」，草稿已保留，请先核查。")
        if sc == "rollback":
            return make_result("failed", request_id=req, reason=f"{op}：离线预览演示「失败回退」，已保留原状态。", payload={"rollback": True})
        return None
