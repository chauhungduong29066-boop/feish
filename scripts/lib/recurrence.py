"""重复规则解析 + 算下一次提醒时间。

支持:
- "一次性"     → None (不再触发)
- "每日"       → 当天同时刻 + 1 day
- "每周一"     → 下个周一同时刻
- "每月1号"    → 下个月 1 号同时刻
- "自定义RRULE" → 读"自定义RRULE"列,iCal RRULE 子集

iCal RRULE 子集支持:
- FREQ = DAILY | WEEKLY | MONTHLY
- INTERVAL = 整数(默认 1)
- BYDAY = MO,TU,WE,TH,FR,SA,SU 之一或多个(逗号分隔,仅 WEEKLY)
- BYMONTHDAY = 1..31 之一或多个(仅 MONTHLY)

例:
    FREQ=WEEKLY;BYDAY=TU,TH    → 每周二、周四
    FREQ=DAILY;INTERVAL=2      → 每两天
    FREQ=MONTHLY;BYMONTHDAY=15 → 每月 15 号

设计原则:计算永远基于"上次触发时间",不是"now",这样脚本暂停一段时间
后重启不会跳号或重复触发(reminder_tick 会反复 advance 直到超过 now)。
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

WEEKDAY_MAP = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def next_occurrence(
    rule: str,
    last_time: dt.datetime,
    custom_rrule: str = "",
) -> Optional[dt.datetime]:
    """根据 rule 算下次触发时间。无下次返回 None。

    Args:
        rule: 重复规则单选值,如 "一次性" / "每日" / "每周一" / "每月1号" / "自定义RRULE"
        last_time: 上次触发时间(精度到分钟)
        custom_rrule: 当 rule == "自定义RRULE" 时使用,iCal RRULE 字符串

    Returns:
        下一次触发时间,或 None(不再触发)
    """
    rule = (rule or "").strip()
    if rule in ("", "一次性"):
        return None
    if rule == "每日":
        return last_time + dt.timedelta(days=1)
    if rule == "每周一":
        return _next_weekday(last_time, target_wd=0)  # 周一 = 0
    if rule == "每月1号":
        return _next_monthday(last_time, target_md=1)
    if rule == "自定义RRULE":
        return _parse_rrule(custom_rrule, last_time)
    raise ValueError(f"未知重复规则: {rule!r}")


def _next_weekday(last: dt.datetime, target_wd: int) -> dt.datetime:
    """从 last 开始找下一个目标星期几(同时刻)。target_wd: 0=周一,6=周日。"""
    days_ahead = (target_wd - last.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7  # 同一天就推到下周
    return last + dt.timedelta(days=days_ahead)


def _next_monthday(last: dt.datetime, target_md: int) -> dt.datetime:
    """从 last 开始找下一个 target_md 号(同时刻)。月底兜底用最后一天。"""
    year, month = last.year, last.month
    # 先试这个月的同一天
    try_this_month = _safe_replace_day(last, year, month, target_md)
    if try_this_month and try_this_month > last:
        return try_this_month
    # 否则下个月
    if month == 12:
        year, month = year + 1, 1
    else:
        month += 1
    nxt = _safe_replace_day(last, year, month, target_md)
    if nxt is None:
        # target_md 例如 31,但 2 月没有,fallback 到月底
        nxt = _last_day_of_month(year, month, last.hour, last.minute, last.second)
    return nxt


def _safe_replace_day(
    base: dt.datetime, year: int, month: int, day: int
) -> Optional[dt.datetime]:
    try:
        return base.replace(year=year, month=month, day=day)
    except ValueError:
        return None


def _last_day_of_month(
    year: int, month: int, hour: int, minute: int, second: int
) -> dt.datetime:
    if month == 12:
        first_next = dt.datetime(year + 1, 1, 1)
    else:
        first_next = dt.datetime(year, month + 1, 1)
    last = first_next - dt.timedelta(days=1)
    return last.replace(hour=hour, minute=minute, second=second)


def _parse_rrule(rrule_str: str, last: dt.datetime) -> Optional[dt.datetime]:
    """解析 iCal RRULE 子集。"""
    if not rrule_str:
        return None
    parts = dict(
        kv.split("=", 1) for kv in rrule_str.strip().upper().split(";") if "=" in kv
    )
    freq = parts.get("FREQ")
    interval = int(parts.get("INTERVAL", "1"))

    if freq == "DAILY":
        return last + dt.timedelta(days=interval)

    if freq == "WEEKLY":
        byday = parts.get("BYDAY", "")
        if byday:
            wds = [WEEKDAY_MAP[d.strip()] for d in byday.split(",") if d.strip() in WEEKDAY_MAP]
            if not wds:
                return last + dt.timedelta(weeks=interval)
            # 找最近一个未来的目标星期几
            best = None
            for wd in wds:
                cand = _next_weekday(last, wd)
                if best is None or cand < best:
                    best = cand
            return best
        return last + dt.timedelta(weeks=interval)

    if freq == "MONTHLY":
        bymonthday = parts.get("BYMONTHDAY", "")
        if bymonthday:
            mds = [int(d.strip()) for d in bymonthday.split(",") if d.strip().isdigit()]
            if not mds:
                return _add_months(last, interval)
            # 找最近一个未来的目标日
            best = None
            for md in sorted(mds):
                cand = _next_monthday(last, md)
                if best is None or cand < best:
                    best = cand
            return best
        return _add_months(last, interval)

    raise ValueError(f"不支持的 RRULE: {rrule_str!r}")


def _add_months(d: dt.datetime, n: int) -> dt.datetime:
    """加 n 个月,溢出月底则取月底。"""
    total = d.month - 1 + n
    year = d.year + total // 12
    month = total % 12 + 1
    nxt = _safe_replace_day(d, year, month, d.day)
    if nxt is None:
        nxt = _last_day_of_month(year, month, d.hour, d.minute, d.second)
    return nxt


def advance_until_future(
    rule: str,
    last_time: dt.datetime,
    custom_rrule: str = "",
    *,
    now: Optional[dt.datetime] = None,
    max_iter: int = 1000,
) -> Optional[dt.datetime]:
    """反复 next_occurrence 直到超过 now,处理"脚本停了几天后重启"的场景。

    一次性规则:返回 None
    其他规则:返回第一个 > now 的时间
    """
    now = now or dt.datetime.now()
    cur = last_time
    for _ in range(max_iter):
        nxt = next_occurrence(rule, cur, custom_rrule)
        if nxt is None:
            return None
        if nxt > now:
            return nxt
        cur = nxt
    raise RuntimeError(f"advance_until_future 超过 {max_iter} 次仍未追上 now")


if __name__ == "__main__":
    # 自测
    base = dt.datetime(2026, 5, 12, 9, 0)
    print(f"base = {base} (Tuesday)")
    print(f"  每日       → {next_occurrence('每日', base)}")
    print(f"  每周一     → {next_occurrence('每周一', base)}")
    print(f"  每月1号    → {next_occurrence('每月1号', base)}")
    print(f"  WEEKLY MO  → {next_occurrence('自定义RRULE', base, 'FREQ=WEEKLY;BYDAY=MO,WE,FR')}")
    print(f"  DAILY/2    → {next_occurrence('自定义RRULE', base, 'FREQ=DAILY;INTERVAL=2')}")
    print(f"  MONTHLY/15 → {next_occurrence('自定义RRULE', base, 'FREQ=MONTHLY;BYMONTHDAY=15')}")
    print(f"  一次性     → {next_occurrence('一次性', base)}")

    # advance test
    long_ago = dt.datetime(2026, 1, 1, 9, 0)
    print(f"\nadvance 每日 from {long_ago} until now:")
    print(f"  → {advance_until_future('每日', long_ago)}")
