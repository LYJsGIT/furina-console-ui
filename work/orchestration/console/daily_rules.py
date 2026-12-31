"""Four fixed, anonymous draft slots. No identities, ledger or execution."""
from datetime import date, datetime, time
from pathlib import Path
import sys

_SCHEDULER = str(Path(__file__).resolve().parents[2] / "plugins/game_daily/scheduler")
if _SCHEDULER not in sys.path:
    sys.path.insert(0, _SCHEDULER)
from daily_plan import ACCOUNTS, Plan


SLOTS = ("gi_a", "gi_b", "sr", "zzz")
_GI = ("gi_auto", "gi_artifact", "gi_onslaught")
_GOALS = {"gi_a": _GI, "gi_b": _GI, "sr": ("sr_training",), "zzz": ("zzz_disc",)}
_TASKS = ("routine", "pass_mail", "events", "home", "encounters")
_FIELDS = frozenset(("slot", "included", "start", "window", "goal", *_TASKS))
_LIMITS = "仅草稿，不执行，不使用储备或付费资源，跳过自选奖励，不删除邮件。"


def defaults():
    return [dict(slot=slot, included=False, start=420 + 30 * i, window=120,
                 goal=_GOALS[slot][0], routine=True, pass_mail=True, events=True,
                 home=slot in SLOTS[:2], encounters=slot == "gi_a")
            for i, slot in enumerate(SLOTS)]


def _checked(row):
    if type(row) is not dict or len(row) != len(_FIELDS):
        raise ValueError("计划字段不完整或含有额外内容")
    row = row.copy()
    if any(type(k) is not str for k in row) or row.keys() != _FIELDS:
        raise ValueError("计划字段不完整或含有额外内容")
    slot, goal = row["slot"], row["goal"]
    if type(slot) is not str or slot not in SLOTS:
        raise ValueError("未知槽位")
    if type(goal) is not str or (goal != "none" and goal not in _GOALS[slot]):
        raise ValueError("请为该游戏选择有效的体力目标")
    if (type(row["start"]) is not int or not 0 <= row["start"] <= 1439
            or type(row["window"]) is not int or not 1 <= row["window"] <= 120):
        raise ValueError("请检查开始时间和启动窗口")
    if any(type(row[k]) is not bool for k in ("included", *_TASKS)):
        raise ValueError("任务开关必须为布尔值")
    if (row["home"] and slot not in SLOTS[:2]) or (row["encounters"] and slot != "gi_a"):
        raise ValueError("该槽位不支持所选任务")
    if row["included"] and goal == "none" and not any(row[k] for k in _TASKS):
        raise ValueError(f"{ACCOUNTS[slot]} 请至少选择一项任务")
    return row


def validate(rows):
    """Accept only the complete wire shape. Every leaf is a checked scalar."""
    if type(rows) is not list or len(rows) != len(SLOTS):
        raise ValueError("需要完整的四行计划")
    result = [_checked(row) for row in rows]
    if tuple(row["slot"] for row in result) != SLOTS:
        raise ValueError("请保留四个槽位的固定顺序")
    return result


def plan(row):
    """Use Plan.period(next_start) for the actual opening, including open ties."""
    return _plan(_checked(row))


def _plan(row):
    return Plan(row["slot"], time(*divmod(row["start"], 60)), time(4), 480, row["window"])


def _tasks(row, weekday):
    slot, goal = row["slot"], row["goal"]
    if goal in _GI:
        yield "先核对配方、材料、树脂余额和背包容量。本轮目标合成 3 个浓缩树脂，仅补差额"
    if row["routine"] and slot in SLOTS[:2]:
        yield "领取每日委托或历练点奖励、凯瑟琳额外奖励和探索派遣收益"
    if row["routine"] and slot == "zzz":
        yield "录像店收益、报刊亭刮刮卡"
    if goal == "none":
        yield "不花体力"
    elif goal in _GI:
        yield {"gi_auto": "幽境危战详情左下角「紊乱爆发期」和相邻正倒计时均核实后刷幽境危战，确认不在爆发期才刷最新圣遗物。读不清则暂停询问",
               "gi_artifact": "最新圣遗物秘境",
               "gi_onslaught": "幽境危战"}[goal]
        yield "先核对开放状态、关卡、掉落和树脂类型，不明则暂停"
        yield "用完本轮剩余浓缩树脂，逐次核对消耗和奖励到账"
    elif goal == "sr_training":
        yield "常规开拓力 240 点，按培养清单依次刷突破材料、培养素材、遗器"
    elif goal == "zzz_disc":
        yield "咖啡加 80 电量，复核电量、套装、关卡与单次成本，不明则暂停"
        yield "刷最新一套驱动盘，剩余电量不足一次即停"
    if slot == "sr" and row["routine"]:
        yield "领取并核对委托和每日实训五档奖励"
    if slot == "zzz" and row["routine"]:
        yield "快捷手册日常活跃度"
    if row["pass_mail"]:
        if slot == "zzz":
            yield "领取丽都城募成长任务奖励、等级回馈和邮件附件"
        else:
            name = "无名勋礼" if slot == "sr" else "纪行"
            yield f"领取{name}任务经验、已解锁等级奖励和邮件附件"
    if row["home"]:
        if weekday in (0, 2, 5):
            yield "尘歌壶收取洞天宝钱和角色好感度"
            if weekday == 0:
                yield "先领 10 个已完成摆设，再制作 10 个旧式水井"
                yield "仅用洞天宝钱购买 1 个须臾树脂（不使用）及本周剩余全部祝圣精华、祝圣油膏"
        else:
            yield "本游戏日跳过尘歌壶"
    if row["encounters"]:
        yield "F6 千星奇域按当日进度补至 2 关，核对本周任务、诸界纪游及最右侧绮衣珍赏"
    if row["events"]:
        yield "检查活动，仅领免费、已达成且无需选择的奖励"
    yield "核对回执后正常退出，确认进程退出和输入已释放，再交接下一号或结束"


def describe(row, now):
    """Preview the next available window in UTC+8 and its reset-relative weekday."""
    row = _checked(row)
    schedule = _plan(row)
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("需要带时区的当前时间")
    name = ACCOUNTS[schedule.slot]
    if not row["included"]:
        return f"{name} · 已跳过。{_LIMITS}"
    try:
        when = schedule.next_start(now)
        day, start, stop = schedule.period(when)
    except OverflowError:
        raise ValueError("时间超出预览范围") from None
    weekday = date.fromisoformat(day).weekday()
    end = stop.strftime("%H:%M" if start.date() == stop.date() else "%m-%d %H:%M")
    active = "（窗口内）" if when == now else ""
    tasks = "。".join(_tasks(row, weekday))
    return (f"{name} · {start:%m-%d %H:%M}–{end}{active} · 游戏日 {day} "
            f"周{'一二三四五六日'[weekday]}。{tasks}。{_LIMITS}")
