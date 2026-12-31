"""Reuse just the anonymous slot labels and time calculations."""
from datetime import datetime, timezone, timedelta, time
from dataclasses import dataclass

ACCOUNTS = {"gi_a":"原神 A", "gi_b":"原神 B", "sr":"崩坏：星穹铁道", "zzz":"绝区零"}


@dataclass(frozen=True)
class Plan:
    slot: str
    at: time
    reset: time
    offset_minutes: int
    window_minutes: int = 120

    def __post_init__(self):
        if self.slot not in ACCOUNTS or any(type(t) is not time or t.tzinfo is not None
            or t.second or t.microsecond for t in (self.at,self.reset)):
            raise ValueError("invalid plan")
        if type(self.offset_minutes) is not int or not -720<=self.offset_minutes<=840:
            raise ValueError("invalid zone")
        if type(self.window_minutes) is not int or not 1<=self.window_minutes<=1440:
            raise ValueError("invalid window")

    def period(self, now):
        if now.utcoffset() is None or self.slot not in ACCOUNTS:
            raise ValueError("invalid schedule")
        if not 1 <= self.window_minutes <= 1440:
            raise ValueError("invalid window")
        zone = timezone(timedelta(minutes=self.offset_minutes))
        local = now.astimezone(zone)
        day = local.date() - timedelta(days=local.time() < self.reset)
        start = datetime.combine(day,self.at,zone) + timedelta(days=self.at < self.reset)
        stop = min(start + timedelta(minutes=self.window_minutes),
                   datetime.combine(day+timedelta(days=1),self.reset,zone))
        return day.isoformat(), start, stop

    def next_start(self, now):
        _, start, stop = self.period(now)
        if now >= stop:
            return start + timedelta(days=1)
        return max(now.astimezone(start.tzinfo),start)
