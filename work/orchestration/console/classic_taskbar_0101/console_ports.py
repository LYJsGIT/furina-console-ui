"""r3.15 控制台前端适配层协议、阶段语义与默认离线兜底实现。

只定义界面调用约定与可替换端口，不直接连接真实服务，也不授予外部操作权限。
日用模式下未接入后端时，默认端口返回 offline / unsupported 并给出原因，
绝不把模拟成功写入正式配置。
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable, Literal, Mapping, Protocol, TypedDict

Slot = Literal["gi_a", "gi_b", "sr", "zzz"]
Phase = Literal[
    "idle",
    "unconfigured",
    "unsupported",
    "offline",
    "denied",
    "pending_confirmation",
    "accepted",
    "running",
    "saved",
    "applied",
    "partial",
    "completed",
    "cancelling",
    "cancelled",
    "revoked",
    "conflict",
    "expired",
    "failed",
    "unknown",
]


class UiResult(TypedDict):
    phase: Phase
    request_id: str | None
    revision: int | None
    reason: str | None
    payload: Mapping[str, object]


class DailyRow(TypedDict):
    slot: Slot
    included: bool
    start: int
    window: int
    goal: Literal["none", "gi_auto", "gi_artifact", "gi_onslaught", "sr_training", "zzz_disc"]
    routine: bool
    pass_mail: bool
    events: bool
    home: bool
    encounters: bool


# 统一阶段语义：badge 类型只能是 legacy_ui.badge 支持的 idle / saved / ok / err
PHASE_META: dict[str, tuple[str, str, str]] = {
    "idle": ("idle", "空闲", "尚未发起操作。"),
    "unconfigured": ("idle", "未配置", "请先完成必要配置后再试。"),
    "unsupported": ("idle", "暂不支持", "当前版本或宿主未开放此能力。"),
    "offline": ("err", "服务离线", "未连接到后台服务，操作未执行。"),
    "denied": ("err", "无权限", "缺少所需授权，操作已拦截。"),
    "pending_confirmation": ("saved", "等待确认", "请核对影响范围后再确认。"),
    "accepted": ("saved", "已受理", "请求已受理，正在排队。"),
    "running": ("saved", "执行中", "操作正在进行，请勿重复提交。"),
    "saved": ("saved", "已保存", "已保存草稿或配置，尚未自动执行。"),
    "applied": ("ok", "已应用", "配置已生效。"),
    "partial": ("saved", "部分完成", "部分步骤已完成，请核对未决项。"),
    "completed": ("ok", "已完成", "操作已核实完成。"),
    "cancelling": ("saved", "取消中", "已发送取消请求，等待后台停止回执。"),
    "cancelled": ("idle", "已取消", "操作已取消。"),
    "revoked": ("err", "已撤权", "授权已撤销，后续投递或执行已停用。"),
    "conflict": ("err", "保存冲突", "配置版本已变化，已保留当前草稿，请先核对。"),
    "expired": ("err", "已过期", "确认或断点已过期，请重新检查。"),
    "failed": ("err", "失败", "操作未成功，已保留原状态或回退。"),
    "unknown": ("err", "结果未知", "请求超时或连接中断，已保留草稿，请先按请求号核查结果。"),
}


def phase_badge(phase: str) -> tuple[str, str]:
    kind, label, _ = PHASE_META.get(phase, ("err", "结果未知", ""))
    return kind, label


def phase_hint(result: Mapping[str, Any]) -> str:
    phase = str(result.get("phase", "unknown"))
    _, label, default_hint = PHASE_META.get(phase, ("err", "结果未知", "请核对状态。"))
    reason = result.get("reason")
    req = result.get("request_id")
    parts = [f"[{label}]"]
    if reason:
        parts.append(str(reason))
    else:
        parts.append(default_hint)
    if req:
        parts.append(f"（请求号：{req}）")
    return " ".join(parts)


def make_result(
    phase: Phase,
    *,
    request_id: str | None = None,
    revision: int | None = None,
    reason: str | None = None,
    payload: Mapping[str, object] | None = None,
) -> UiResult:
    return {
        "phase": phase,
        "request_id": request_id,
        "revision": revision,
        "reason": reason,
        "payload": dict(payload or {}),
    }


class RuntimePort(Protocol):
    async def status_get(self) -> UiResult: ...
    async def settings_get(self) -> UiResult: ...
    async def settings_patch(self, *, revision: int, patch: Mapping[str, object]) -> UiResult: ...
    async def shell_start(self) -> UiResult: ...
    async def shell_stop(self) -> UiResult: ...
    async def request_cancel(self, *, target: str) -> UiResult: ...
    async def request_status(self, *, request_id: str) -> UiResult: ...
    async def runtime_controls(self, *, control: str, enabled: bool, revision: int) -> UiResult: ...
    async def assets_stage(self, *, kind: str) -> UiResult: ...


class PresetsPort(Protocol):
    async def skins_list(self) -> UiResult: ...
    async def skins_import(self, *, staged_ref: str, revision: int) -> UiResult: ...
    async def preset_catalog(self, *, cursor: str | None = None) -> UiResult: ...
    async def preset_preview(self, *, preset: str, revision: int) -> UiResult: ...
    async def preset_switch(self, *, preset: str, revision: int) -> UiResult: ...
    async def pet_move(self, *, screen_ref: str | None = None) -> UiResult: ...


class ChatPort(Protocol):
    async def chat_history(self, *, role_id: str, conversation: str, cursor: str | None = None) -> UiResult: ...
    async def chat_retry(self, *, conversation: str, turn_id: str) -> UiResult: ...
    async def chat_command(self, *, command_id: str, conversation: str) -> UiResult: ...


class MemoryPort(Protocol):
    async def role_get(self) -> UiResult: ...
    async def background_import(self, *, staged_ref: str, revision: int) -> UiResult: ...
    async def memory_timeline(self, *, role_id: str, event_id: str) -> UiResult: ...
    async def memory_reconcile(self, *, role_id: str, candidate_ref: str, decision: str, revision: int) -> UiResult: ...
    async def memory_visibility(self, *, role_id: str, item_id: str, policy: Mapping[str, object], revision: int) -> UiResult: ...
    async def memory_trash(self, *, role_id: str, item_id: str, confirmation: str, revision: int) -> UiResult: ...
    async def memory_restore(self, *, role_id: str, trash_ref: str, revision: int) -> UiResult: ...


class SpeechInputPort(Protocol):
    async def audio_devices(self) -> UiResult: ...
    async def stt_probe(self, *, mode: str) -> UiResult: ...
    async def audio_test(self, *, action: str, device_ref: str | None = None, sample_ref: str | None = None) -> UiResult: ...
    async def wake_mode(self, *, revision: int, mode: Literal["press", "call", "free"]) -> UiResult: ...
    async def wake_samples(self) -> UiResult: ...
    async def wake_record(self, *, word_id: str) -> UiResult: ...
    async def wake_play(self, *, word_id: str) -> UiResult: ...
    async def wake_directory(self) -> UiResult: ...
    async def stt_rewritePreview(self, *, sample_text: str, rules_ref: str) -> UiResult: ...


class SpeechOutputPort(Protocol):
    async def voices_list(self) -> UiResult: ...
    async def voice_reload(self, *, voice_id: str) -> UiResult: ...
    async def voice_audition(self, *, voice_id: str, emotion: str, output_ref: str | None = None) -> UiResult: ...


class BubblePort(Protocol):
    async def bubble_preview(self, *, category: Literal["awake", "listen", "think", "reply", "click"], content: str) -> UiResult: ...


class ShortcutsPort(Protocol):
    async def hotkeys_validate(self, *, bindings: Mapping[str, object], revision: int) -> UiResult: ...


class QQPort(Protocol):
    async def binding_status(self, *, channel: str) -> UiResult: ...
    async def binding_confirm(self, *, pair_ref: str, confirmation: str, revision: int) -> UiResult: ...
    async def binding_revoke(self, *, binding_version: int, confirmation: str) -> UiResult: ...
    async def notify_policy(self, *, binding_version: int, policy: Mapping[str, object], revision: int) -> UiResult: ...
    async def notify_outbox(self, *, binding_version: int, cursor: str | None = None, event_id: str | None = None) -> UiResult: ...
    async def notify_cancel(self, *, event_id: str, binding_version: int) -> UiResult: ...
    async def memory_share(self, *, binding_version: int, role_id: str, scope: Mapping[str, object], revision: int) -> UiResult: ...


class CompanionPort(Protocol):
    async def presence_set(self, *, mode: str, revision: int) -> UiResult: ...
    async def companion_preview(self, *, scenario: str) -> UiResult: ...
    async def screen_preview(self, *, source_ref: str, consent_ref: str) -> UiResult: ...
    async def screen_permission(self, *, scope: Mapping[str, object], destination: str, expires_at: str | None = None, confirmation: str = "") -> UiResult: ...


class RemindersPort(Protocol):
    async def reminder_parse(self, *, text: str, timezone: str) -> UiResult: ...
    async def reminder_list(self, *, filter: Mapping[str, object], cursor: str | None = None) -> UiResult: ...
    async def reminder_save(self, *, draft: Mapping[str, object], revision: int) -> UiResult: ...
    async def reminder_action(self, *, id: str, action: str, revision: int) -> UiResult: ...


class TasksPort(Protocol):
    async def assistant_list(self, *, cursor: str | None = None) -> UiResult: ...
    async def assistant_grant(self, *, adapter_id: str, scope: Mapping[str, object], expires_at: str, confirmation: str) -> UiResult: ...
    async def assistant_revoke(self, *, grant_id: str, revision: int) -> UiResult: ...
    async def task_plan(self, *, adapter_id: str, request_ref: str, grant_id: str) -> UiResult: ...
    async def task_submit(self, *, plan_ref: str, approval_ref: str, grant_id: str) -> UiResult: ...
    async def task_decide(self, *, task_id: str, step_ref: str, decision: str, revision: int) -> UiResult: ...
    async def task_list(self, *, filter: Mapping[str, object], cursor: str | None = None) -> UiResult: ...
    async def task_read(self, *, task_id: str) -> UiResult: ...
    async def task_cancel(self, *, task_id: str, revision: int) -> UiResult: ...
    async def emergency_set(self, *, active: bool) -> UiResult: ...
    async def audit_list(self, *, filter: Mapping[str, object], cursor: str | None = None) -> UiResult: ...


class DraftsPort(Protocol):
    async def draft_prepare(self, *, source_ref: str, operation: str, tone: str | None = None) -> UiResult: ...
    async def draft_target(self, *, grant_id: str, conversation_ref: str) -> UiResult: ...
    async def draft_submit(self, *, target_ref: str, final_ref: str, approval_ref: str) -> UiResult: ...


class DailyPort(Protocol):
    async def daily_read(self) -> UiResult: ...
    async def daily_save(self, *, revision: int, rows: list[DailyRow]) -> UiResult: ...
    async def daily_bind(self, *, slot: Slot, profile_ref: str, revision: int) -> UiResult: ...
    async def daily_schedule(self, *, slot: Slot, enabled: bool, window: Mapping[str, object], grant_id: str | None = None, revision: int = 0) -> UiResult: ...
    async def daily_preflight(self, *, slots: list[Slot], plan_revision: int) -> UiResult: ...
    async def daily_start(self, *, preflight_ref: str, approval_ref: str) -> UiResult: ...
    async def daily_control(self, *, run_id: str, action: str, checkpoint_ref: str | None = None) -> UiResult: ...
    async def daily_progress(self, *, run_id: str | None = None, slot: Slot | None = None, game_day: str | None = None) -> UiResult: ...
    async def daily_help(self, *, issue_id: str) -> UiResult: ...
    async def daily_answer(self, *, issue_id: str, choice: str, checkpoint_ref: str, revision: int) -> UiResult: ...


class DiagnosticsPort(Protocol):
    async def autostart_set(self, *, enabled: bool) -> UiResult: ...
    async def diagnostics_summary(self) -> UiResult: ...
    async def service_restart(self) -> UiResult: ...
    async def diagnostics_preview(self, *, category: str, period: str) -> UiResult: ...
    async def diagnostics_export(self, *, preview_ref: str, destination_ref: str) -> UiResult: ...
    async def recovery_inspect(self, *, version_ref: str | None = None) -> UiResult: ...


class NoticesPort(Protocol):
    async def notices_read(self, *, section: str, entry_id: str | None = None) -> UiResult: ...


class ConsolePorts(Protocol):
    is_mock: bool
    runtime: RuntimePort
    presets: PresetsPort
    chat: ChatPort
    memory: MemoryPort
    speech_input: SpeechInputPort
    speech_output: SpeechOutputPort
    bubble: BubblePort
    shortcuts: ShortcutsPort
    qq: QQPort
    companion: CompanionPort
    reminders: RemindersPort
    tasks: TasksPort
    drafts: DraftsPort
    daily: DailyPort
    diagnostics: DiagnosticsPort
    notices: NoticesPort


class _OfflinePortStub:
    """日用模式下未接入真实后台时的安全兜底端口。"""

    def __init__(self, group_name: str, reason: str = "后台服务尚未接入，日用模式下已禁用外部动作。"):
        self._group = group_name
        self._reason = reason

    def __getattr__(self, name: str):
        async def _call(*_args: Any, **_kwargs: Any) -> UiResult:
            return make_result(
                "offline",
                reason=f"{self._group}.{name}：{self._reason}",
                payload={"available": False, "group": self._group, "method": name},
            )
        return _call


class UnavailableConsolePorts:
    """默认日用适配层：所有未接入服务均返回 offline，绝不伪造成功写入正式状态。"""

    is_mock: bool = False

    def __init__(self) -> None:
        self.runtime = _OfflinePortStub("runtime")
        self.presets = _OfflinePortStub("presets")
        self.chat = _OfflinePortStub("chat")
        self.memory = _OfflinePortStub("memory")
        self.speech_input = _OfflinePortStub("speech_input")
        self.speech_output = _OfflinePortStub("speech_output")
        self.bubble = _OfflinePortStub("bubble")
        self.shortcuts = _OfflinePortStub("shortcuts")
        self.qq = _OfflinePortStub("qq")
        self.companion = _OfflinePortStub("companion")
        self.reminders = _OfflinePortStub("reminders")
        self.tasks = _OfflinePortStub("tasks")
        self.drafts = _OfflinePortStub("drafts")
        self.daily = _OfflinePortStub("daily")
        self.diagnostics = _OfflinePortStub("diagnostics")
        self.notices = _OfflinePortStub("notices", reason="本机声明文件待接入，离线仅展示内置条目。")


class PortRunner:
    """管理界面异步端口调用，并在切换角色/账号/模型/绑定后自动丢弃过期回调。"""

    def __init__(self, owner: Any, loop: asyncio.AbstractEventLoop) -> None:
        self.owner = owner
        self.loop = loop
        self.epochs: dict[str, int] = {
            "global": 0,
            "role": 0,
            "account": 0,
            "model": 0,
            "binding": 0,
        }
        self._tasks: dict[str, asyncio.Task[Any]] = {}
        self.dropped_callbacks: int = 0

    def bump(self, *scopes: str) -> int:
        latest = 0
        for scope in scopes:
            self.epochs[scope] = self.epochs.get(scope, 0) + 1
            latest = self.epochs[scope]
        return latest

    def snapshot(self, scopes: tuple[str, ...]) -> tuple[int, ...]:
        return tuple(self.epochs.get(s, 0) for s in scopes)

    def run(
        self,
        key: str,
        coro_fn: Callable[[], Any],
        on_done: Callable[[UiResult], None],
        *,
        scopes: tuple[str, ...] = ("global",),
    ) -> asyncio.Task[Any]:
        old = self._tasks.get(key)
        if old is not None and not old.done():
            old.cancel()
        token = self.snapshot(scopes)

        async def _worker() -> None:
            try:
                result = await coro_fn()
            except asyncio.CancelledError:
                return
            except asyncio.TimeoutError:
                result = make_result(
                    "unknown",
                    reason="请求超时，草稿已保留。请先核对结果，不要盲目重试。",
                )
            except Exception as exc:
                result = make_result("failed", reason=f"调用异常：{exc}")
            if getattr(self.owner, "shutdown", False):
                return
            if self.snapshot(scopes) != token:
                self.dropped_callbacks += 1
                return
            on_done(result)

        task = self.loop.create_task(_worker())
        self._tasks[key] = task
        return task

    def cancel_all(self) -> None:
        for task in list(self._tasks.values()):
            if not task.done():
                task.cancel()
        self._tasks.clear()
