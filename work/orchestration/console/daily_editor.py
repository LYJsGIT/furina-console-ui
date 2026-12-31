"""Anonymous game-day draft editor for an authorized, independent panel."""
from datetime import datetime, timedelta, timezone
from html import escape

from PySide6.QtCore import Qt, QTime
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QSpinBox, QStackedWidget, QTabWidget,
                               QTextBrowser, QTimeEdit, QVBoxLayout, QWidget)

from daily_rules import ACCOUNTS, defaults, describe, plan, validate


_GOALS = {
    "gi_auto": "紊乱爆发期刷幽境危战，其余时间刷最新圣遗物",
    "gi_artifact": "最新圣遗物秘境",
    "gi_onslaught": "幽境危战",
    "sr_training": "开拓力 240 点 · 突破、培养、遗器",
    "zzz_disc": "咖啡加 80 电量 · 最新驱动盘",
    "none": "不花体力",
}
_FIELDS = dict(included="排入计划", start="开始时间", window="启动窗口", goal="体力目标")
_TABLE = "<table width='96%' cellpadding='4' cellspacing='0' bgcolor='#f1f6fc'>"


def _tasks(slot):
    routine, rewards = {
        "sr": ("委托与每日实训五档", "无名勋礼"),
        "zzz": ("录像店、刮刮卡与手册活跃度", "丽都城募"),
    }.get(slot, ("每日委托或历练点、派遣", "纪行"))
    tasks = dict(routine=routine, pass_mail=rewards + "奖励与邮件附件", events="检查活动并领免费奖励")
    if slot in ("gi_a", "gi_b"):
        tasks["home"] = "尘歌壶周一、三、六计划"
    if slot == "gi_a":
        tasks["encounters"] = "每日两项千星奇遇与奖励"
    return tasks


def _display(key, value):
    if key == "goal":
        return _GOALS[value]
    if key == "start":
        return "%02d:%02d" % divmod(value, 60)
    if key == "window":
        return f"{value} 分钟"
    return "是" if value else "否"


def _differences(stored, current):
    lines = []
    for before, after in zip(stored, current):
        slot = before["slot"]
        for key, name in (_FIELDS | _tasks(slot)).items():
            if before[key] != after[key]:
                lines.append(f"<tr><td>{ACCOUNTS[slot]}</td><td>{name}</td>"
                             f"<td>{_display(key, before[key])}</td>"
                             f"<td><b>{_display(key, after[key])}</b></td></tr>")
    return ("<p style='color:#914814'><b>保存将替换以下内容，请确认每项差异</b></p>" + _TABLE
            + "<tr><th align='left'>账号槽位</th><th align='left'>项目</th>"
            "<th align='left'>已存草稿</th><th align='left'>当前输入</th></tr>"
            + "".join(lines) + "</table>")


def _sequence(rows, now):
    # Open windows all return 'now'. Use their actual start, preserving
    # the same fixed order as the time trial when two windows open together.
    planned = []
    for row in rows:
        if row["included"]:
            schedule = plan(row)
            when = schedule.next_start(now)
            planned.append((schedule.period(when)[1], row))
    return [row for _, row in sorted(planned, key=lambda item: item[0])]


def _review(rows, now):
    planned = _sequence(rows, now)
    lines = []
    if planned:
        lines.append(_TABLE + "<tr><th align='left'>账号顺序</th><th align='left'>下次启动时段</th>"
                     "<th align='left'>设置时长</th><th align='left'>体力目标</th></tr>")
        for i, row in enumerate(planned, 1):
            schedule = plan(row)
            _, start, stop = schedule.period(schedule.next_start(now))
            end = stop.strftime("%H:%M" if start.date() == stop.date() else "次日 %H:%M")
            lines.append(f"<tr><td>{i:02d}　{ACCOUNTS[row['slot']]}</td>"
                         f"<td>{start:%m-%d %H:%M}–{end}</td>"
                         f"<td>{_display('window', row['window'])}</td>"
                         f"<td>{_GOALS[row['goal']]}</td></tr>")
        lines.append("</table>")
    for i, row in enumerate(planned, 1):
        title, _, body = escape(describe(row, now)).partition("。")
        lines.append(f"<p style='color:#244f89'><b>{i:02d}　{title}</b></p>")
        lines.append("<ul>" + "".join(f"<li>{text}。</li>" for text in body.split("。") if text)
                     + "</ul>")
    for row in rows:
        if not row["included"]:
            lines.append(f"<p style='color:#536679'>{escape(describe(row, now))}</p>")
    return "".join(lines)


def _clock():
    return datetime.now(timezone(timedelta(hours=8)))


class SlotForm(QWidget):
    def __init__(self, row, changed):
        super().__init__()
        self.slot = slot = row["slot"]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        self.included = QCheckBox("排入计划")
        self.included.setObjectName("includeSlot")
        top = QHBoxLayout()
        top.addWidget(self.included)
        top.addSpacing(14)
        tip = QLabel({
            "gi_a": "A 按大号规划，可选千星奇遇。取消勾选会跳过，保留设置。",
            "gi_b": "B 按小号规划，不含千星奇遇。取消勾选会跳过，保留设置。",
        }.get(slot, "取消勾选会跳过这个槽位，保留以下设置。"))
        tip.setObjectName("hint")
        top.addWidget(tip, 1)
        layout.addLayout(top)
        self.options = QWidget()
        layout.addWidget(self.options)
        grid = QGridLayout(self.options)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(7)
        grid.setHorizontalSpacing(20)
        self.start = QTimeEdit()
        self.start.setDisplayFormat("HH:mm")
        self.window_minutes = QSpinBox()
        self.window_minutes.setRange(1, 120)
        self.window_minutes.setSuffix(" 分钟")
        self.goal = QComboBox()
        goals = {"sr": ("sr_training",), "zzz": ("zzz_disc",)}.get(
            slot, ("gi_auto", "gi_artifact", "gi_onslaught"))
        for key in (*goals, "none"):
            self.goal.addItem(_GOALS[key], key)
        for col, (label, control) in enumerate(zip(("开始时间", "启动窗口", "体力目标"),
                                                   (self.start, self.window_minutes, self.goal))):
            control.setAccessibleName(ACCOUNTS[slot] + " " + label)
            grid.addWidget(QLabel(label), 0, col)
            grid.addWidget(control, 1, col)
        grid.setColumnMinimumWidth(0, 102)
        grid.setColumnMinimumWidth(1, 126)
        grid.setColumnStretch(2, 1)
        grid.setRowMinimumHeight(2, 2)
        self.tasks = {}
        for i, (key, name) in enumerate(_tasks(slot).items()):
            check = self.tasks[key] = QCheckBox(name)
            grid.addWidget(check, 3 + i // 2, 0 if i % 2 == 0 else 2, 1, 2 if i % 2 == 0 else 1)
            check.toggled.connect(changed)
        layout.addStretch()
        self.included.toggled.connect(self.options.setEnabled)
        self.included.toggled.connect(changed)
        self.start.timeChanged.connect(changed)
        self.window_minutes.valueChanged.connect(changed)
        self.goal.currentIndexChanged.connect(changed)
        self.install(row)

    def install(self, row):
        self.included.setChecked(row["included"])
        self.options.setEnabled(row["included"])
        self.start.setTime(QTime(*divmod(row["start"], 60)))
        self.window_minutes.setValue(row["window"])
        self.goal.setCurrentIndex(self.goal.findData(row["goal"]))
        for key, check in self.tasks.items():
            check.setChecked(row[key])

    def row(self):
        stamp = self.start.time()
        result = dict(slot=self.slot, included=self.included.isChecked(),
                      start=stamp.hour() * 60 + stamp.minute(), window=self.window_minutes.value(),
                      goal=self.goal.currentData(), home=False, encounters=False)
        result.update({key: item.isChecked() for key, item in self.tasks.items()})
        return result


_STYLE = """
QDialog { background:#f4f7fb; color:#1e3654; }
QLabel#heading { font-size:16pt; font-weight:bold; }
QLabel#hint { color:#526883; font-size:10pt; }
QLabel#order { color:#244f89; font-weight:bold; padding:4px 0; }
QLabel#state { color:#365476; }
QLabel#badge { background:#e0ebfb; color:#204f88; border-radius:8px; padding:4px 10px; }
QTabWidget::pane, QTextBrowser { border:1px solid #d8e2ef; background:white; border-radius:7px; }
QTabBar::tab { padding:8px 13px; color:#546882; }
QTabBar::tab:selected { background:#dce9fc; color:#173c6f; }
QScrollArea, QScrollArea QWidget { background:white; }
QCheckBox#includeSlot { font-weight:bold; }
QCheckBox { spacing:7px; }
QCheckBox:disabled, QScrollArea QLabel:disabled { color:#718197; }
QSpinBox, QTimeEdit, QComboBox { min-height:29px; background:#f7faff; }
QSpinBox:disabled, QTimeEdit:disabled, QComboBox:disabled { color:#718197; background:#edf1f6; }
QTextBrowser { padding:7px 12px; }
QPushButton { padding:7px 15px; text-align:center; }
QPushButton#primary:enabled { background:#265ca1; color:white; border-color:#265ca1; }
QPushButton#primary:enabled:hover { background:#1a497e; }
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus { border-color:#2161ad; }
"""


class DailyEditor(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.setWindowModality(Qt.WindowModal)
        self.setWindowTitle("游戏日常 · 编辑草稿")
        self.setStyleSheet(_STYLE)
        self.resize(766, 526)
        self.client = panel.daily_client
        self.epoch = self.client.epoch
        self.revision = self.baseline = self.pending = self.expected = None
        self.reviewed = None
        self.stale = self.loading = True
        self.conflict = self.uncertain = self.retired = False
        self.incident = None
        self.seed = defaults()
        for row in self.seed:
            check, clock, _ = panel.daily[row["slot"]]
            row.update(included=check.isChecked(), start=clock.time().hour() * 60 + clock.time().minute())
        self._build()
        self.loading = False
        self._sync("等待读取草稿…")
        self.client.result.connect(self._received)
        self.client.available.connect(self._availability)
        self.finished.connect(self._detach)

    def _build(self):
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 17, 22, 16)
        box.setSpacing(9)
        title = QHBoxLayout()
        self.heading = QLabel("四账号日常草稿")
        self.heading.setObjectName("heading")
        title.addWidget(self.heading, 1)
        self.progress_button = QPushButton("查看断点")
        self.progress_button.setAutoDefault(False)
        self.progress_button.setToolTip("仅读取本机的看门狗记录，不会启动游戏或发送消息")
        self.progress_button.clicked.connect(self._progress)
        title.addWidget(self.progress_button)
        badge = QLabel("未启用 · 不执行")
        badge.setObjectName("badge")
        title.addWidget(badge)
        box.addLayout(title)
        hint = QLabel("UTC+8 每日 04:00 重置，启动窗口到此截止。区服和角色未绑定。")
        hint.setObjectName("hint")
        box.addWidget(hint)
        self.order = QLabel()
        self.order.setObjectName("order")
        self.order.setWordWrap(True)
        box.addWidget(self.order)
        self.pages = QStackedWidget()
        self.tabs = QTabWidget()
        self.forms = {}
        for row in defaults():
            form = self.forms[row["slot"]] = SlotForm(row, self._edited)
            scroll = QScrollArea()
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setWidget(form)
            self.tabs.addTab(scroll, ACCOUNTS[form.slot])
        self.pages.addWidget(self.tabs)
        self.details = QTextBrowser()
        self.details.setOpenLinks(False)
        self.details.setOpenExternalLinks(False)
        self.details.setAccessibleName("草稿差异和计划详情")
        self.pages.addWidget(self.details)
        box.addWidget(self.pages, 1)
        self.status = QLabel()
        self.status.setObjectName("state")
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        retention = QLabel("保存后可在本轮桌宠中重开，退出整个隔离预览后清空。")
        retention.setObjectName("hint")
        box.addWidget(retention)
        bar = QHBoxLayout()

        def button(label, handler):
            item = QPushButton(label)
            item.setAutoDefault(False)
            item.clicked.connect(handler)
            bar.addWidget(item)
            return item

        self.reload = button("重新读取", self.read)
        self.adopt = button("采用已存草稿", self._adopt)
        bar.addStretch()
        self.close_button = button("关闭", self.reject)
        self.back = button("返回编辑", self._back)
        self.preview = button("核对计划", self._preview)
        self.confirm = button("确认保存草稿", self._commit)
        self.preview.setObjectName("primary")
        self.confirm.setObjectName("primary")
        box.addLayout(bar)

    def rows(self):
        return [form.row() for form in self.forms.values()]

    def _progress(self):
        if self.incident is not None or not self._live() or self.pending is not None:
            return
        dialog = self.incident = QDialog(self)
        dialog.setWindowTitle("游戏日常 · 监督断点")
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.resize(516,390)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(20,18,20,18)
        heading = QLabel("本机监督记录")
        heading.setObjectName("heading")
        box.addWidget(heading)
        info = QLabel()
        info.setObjectName("gameStepSummary")
        info.setTextFormat(Qt.PlainText)
        info.setWordWrap(True)
        info.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(info)
        box.addWidget(scroll,1)
        bar = QHBoxLayout()
        note = QLabel("只读 · 不会执行或解锁")
        note.setObjectName("hint")
        bar.addWidget(note,1)
        refresh, back = QPushButton("刷新"), QPushButton("返回")
        for button in (refresh,back):
            button.setAutoDefault(False)
            bar.addWidget(button)
        box.addLayout(bar)

        def update_summary():
            if not self._live():
                dialog.reject()
                return
            try:
                from game_daily_bridge import local_status
                text = local_status()
            except (ImportError,OSError,ValueError):
                text = "当前版本无法读取监督记录。请先核实原始回执，勿重复执行。"
            if self._live():
                info.setText(text)
                scroll.verticalScrollBar().setValue(0)
                scroll.horizontalScrollBar().setValue(0)
            else:
                dialog.reject()

        def clear(*_):
            info.clear()
            self.incident = None
        dialog.finished.connect(clear)
        refresh.clicked.connect(update_summary)
        back.clicked.connect(dialog.reject)
        dialog.open()
        update_summary()

    def dirty(self):
        return self.uncertain or (self.baseline is not None and self.rows() != self.baseline)

    def _live(self):
        return not self.retired and self.client.fresh() and self.epoch == self.client.epoch

    def _sync(self, message, *, warning=False):
        live = self._live() and self.pending is None
        ready = live and self.baseline is not None and not self.stale
        review = self.pages.currentWidget() is self.details
        self.status.setText(message)
        self.status.setStyleSheet("color:#924511" if warning else "")
        self.heading.setText("核对四账号草稿" if review else "编辑四账号草稿")
        self.tabs.setEnabled(ready)
        self.progress_button.setEnabled(live)
        self.reload.setEnabled(live)
        self.adopt.setVisible(self.conflict)
        self.adopt.setEnabled(ready and self.conflict)
        self.back.setVisible(review)
        self.back.setEnabled(self.pending is None)
        self.preview.setVisible(not review)
        self.preview.setEnabled(ready)
        self.confirm.setVisible(review)
        self.confirm.setText("确认覆盖草稿" if self.conflict else "确认保存草稿")
        self.confirm.setEnabled(ready and review and self.reviewed is not None
                                and self.dirty() and self.revision < 2**53 - 1)
        self.close_button.setEnabled(self.pending not in ("save", "verify"))

    def _install(self, rows):
        self.loading = True
        try:
            for row in rows:
                self.forms[row["slot"]].install(row)
        finally:
            self.loading = False

    def _edited(self, *_):
        if self.loading:
            return
        self.reviewed = None
        for i, form in enumerate(self.forms.values()):
            suffix = "已选" if form.included.isChecked() else "跳过"
            self.tabs.setTabText(i, f"{ACCOUNTS[form.slot]} · {suffix}")
        if self.pending is not None or self.stale:
            self.confirm.setEnabled(False)
            return
        try:
            self._order(validate(self.rows()), _clock())
        except ValueError as exc:
            self.order.setText("顺序待核对")
            self._sync(str(exc), warning=True)
            self.preview.setEnabled(False)
            return
        if not self.dirty():
            self.conflict = False
            message = self._baseline_message()
        elif self.conflict:
            message = "已保留当前输入。请核对差异后再保存，或采用已存草稿。"
        else:
            message = "当前输入尚未保存，请先核对顺序和任务。"
        self._sync(message, warning=self.conflict)

    def _order(self, rows, now):
        queue = "  →  ".join(ACCOUNTS[r["slot"]] for r in _sequence(rows, now))
        self.order.setText("顺序　" + (queue or "尚未排入账号，四个槽位都将跳过"))

    def _baseline_message(self):
        return (f"已读取第 {self.revision} 版草稿。" if self.revision
                else "暂无已存草稿，已带入本窗口的时间试排。")

    def _back(self):
        if self.pending is None:
            self.pages.setCurrentWidget(self.tabs)
            self._sync(self.status.text(), warning=self.stale or self.conflict)
            self._edited()

    def _preview(self):
        if not self._live() or self.pending or self.stale or self.baseline is None:
            return
        try:
            rows = validate(self.rows())
        except ValueError:
            self._back()
            return
        now = _clock()
        self._order(rows, now)
        report = _review(rows, now)
        self.reviewed = (self.revision, rows, report)
        self.pages.setCurrentWidget(self.details)
        self.details.setHtml((_differences(self.baseline, rows) if self.conflict else "") + report)
        self.details.verticalScrollBar().setValue(0)
        if self.dirty() and self.revision >= 2**53 - 1:
            self._sync("草稿版本已达上限，无法保存。", warning=True)
        elif self.conflict:
            self._sync(f"第 {self.revision} 版与输入不同。请核对差异，确认后将覆盖整份草稿。", warning=True)
        elif self.dirty():
            self._sync("本次只保存四个槽位的设置。不会启用计划、启动游戏或领取奖励。")
        else:
            self._sync("当前没有待保存的改动。")

    def _commit(self):
        if not (self.confirm.isEnabled() and self._live() and self.pending is None
                and self.pages.currentWidget() is self.details and not self.stale and self.dirty()):
            return
        rows = validate(self.rows())
        if self.reviewed != (self.revision, rows, _review(rows, _clock())):
            self._preview()
            self._sync("启动窗口或计划已变化，请重新核对后再确认。", warning=True)
            return
        self.expected = (self.revision + 1, rows)
        self.pending = "save"
        self.uncertain = True
        self._sync("正在提交草稿，请稍候…")
        if not self.client.save(self.revision, rows) and self.pending:
            self._failed("草稿提交结果未确认，请重新读取。不会自动重发。")

    def read(self):
        if self.pending or not self._live():
            return
        self.pending = "read"
        self.reviewed = None
        self._sync("正在读取草稿…")
        if not self.client.read() and self.pending:
            self._failed("无法读取草稿，请稍后重新读取。")

    def _failed(self, message):
        self.pending = self.expected = self.reviewed = None
        self.stale = True
        self._sync(message, warning=True)

    def _availability(self, live):
        if self.incident is not None:
            self.incident.reject()
        if live and self.client.epoch != self.epoch:
            self.retired = True
        if self.retired:
            self._failed("角色已变化，旧输入不能提交。请关闭此窗口后重新打开草稿。")
        elif live:
            self._failed("授权已更新，请重新读取后核对。不会自动提交。")
        else:
            self._failed("草稿授权已失效，当前输入无法提交。等待重新授权或关闭窗口。")

    def _received(self, method, data):
        if not self.pending or not self._live():
            return
        if method == "conflict":
            self.uncertain = False
            self._failed("其他窗口已修改草稿。已保留输入，请重新读取并核对差异。")
        elif method == "busy":
            if self.pending == "save":
                self.uncertain = False
            self._failed("草稿正在被其他窗口使用。请稍后重新读取，不会自动重发。")
        elif self.pending == "save" and method == "daily.save" and data == self.expected:
            self.pending = "verify"
            self._sync("正在读回并核对第 %d 版草稿…" % self.expected[0])
            if not self.client.read() and self.pending:
                self._failed("未能读回草稿，请重新读取核对。不会自动重发。")
        elif self.pending in ("read", "verify") and method == "daily.read":
            self._readback(*data)
        elif self.uncertain:
            self._failed("保存结果未确认，已保留输入。请重新读取，不会自动重发。")
        else:
            self._failed("无法核对草稿，请重新读取。")

    def _readback(self, revision, rows):
        if self.revision is not None and (revision < self.revision
                or (revision == self.revision and self.baseline != rows)):
            self._failed("已存版本异常，无法确认草稿。请重新读取。")
            return
        verifying = self.pending == "verify"
        confirmed = verifying and self.expected == (revision, rows)
        uncertain, first = self.uncertain, self.baseline is None
        retain = self.dirty()
        changed = revision != self.revision
        self.pending = self.expected = self.reviewed = None
        self.uncertain = self.stale = False
        self.revision, self.baseline = revision, rows
        if not retain:
            self._install(self.seed if first and revision == 0 else rows)
        self.conflict = self.dirty() and (self.conflict or (retain and changed))
        self.pages.setCurrentWidget(self.tabs)
        self._edited()
        if self.conflict:
            self._preview()
            if verifying:
                self._sync("读回结果与提交内容不符，未确认保存。请核对差异。", warning=True)
        elif confirmed and not self.dirty():
            self._sync(f"草稿已保存并读回核对 · 第 {revision} 版。计划未启用。")
        elif uncertain and not self.dirty():
            self._sync("读回的内容与当前输入一致。上次提交结果未确认。", warning=True)
        elif uncertain:
            self._sync("已保留输入。读回内容未变化，上次保存未确认，请重新核对计划。", warning=True)
        elif first and revision == 0:
            self._sync(self._baseline_message() + ("尚未保存。" if self.dirty() else ""))

    def _discard(self, message, action):
        prompt = QMessageBox(QMessageBox.Question, "放弃未保存的输入？", message, parent=self)
        cancel = prompt.addButton("继续编辑", QMessageBox.RejectRole)
        discard = prompt.addButton(action, QMessageBox.DestructiveRole)
        prompt.setDefaultButton(cancel)
        prompt.setEscapeButton(cancel)
        prompt.exec()
        return prompt.clickedButton() is discard

    def _adopt(self):
        if (self.adopt.isEnabled() and self.conflict and self._live()
                and self._discard("将用刚读回的整份草稿替换当前输入。", "放弃输入并采用草稿")
                and self._live() and not self.stale):
            self._install(self.baseline)
            self._back()

    def reject(self):
        if self.pending in ("save", "verify"):
            return
        if self.dirty() and not self._discard(
                "保存结果尚未确认。关闭会放弃当前输入，无法撤销已经提交的请求。" if self.uncertain
                else "关闭会放弃本窗口中未保存的四账号计划改动。", "放弃并关闭"):
            return
        super().reject()

    def _detach(self, *_):
        if self.incident is not None:
            self.incident.reject()
        self.client.available.disconnect(self._availability)
        self.client.result.disconnect(self._received)
        self.client.cancel()
        self.deleteLater()
