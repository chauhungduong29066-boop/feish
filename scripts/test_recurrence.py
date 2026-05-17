"""验证重复规则:插一条'每日'记录,提醒时间在 30s 前,tick 后看是否:
1. 状态保持'未提醒'(因为重复,不能翻成已提醒)
2. 提醒时间被推到明天同时刻
"""
from __future__ import annotations

import datetime as dt
import io
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark  # noqa: E402
import reminder_tick  # noqa: E402

cfg = lark.load_config()
TOK = cfg["app_token"]
TBL = cfg["table_id"]

# 清掉旧的 RECUR_TEST
recs = lark.record_list(TOK, TBL, limit=200)
for r in recs:
    if lark.cell_first(r["fields"].get("事项名称")).startswith("RECUR_TEST"):
        lark.record_upsert(TOK, TBL, {"状态": "已忽略"}, record_id=r["record_id"])

past = (dt.datetime.now() - dt.timedelta(seconds=30)).replace(microsecond=0)
past_str = past.strftime("%Y-%m-%d %H:%M:%S")
expected_next = (past + dt.timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")

print(f"[INSERT] 提醒时间 = {past_str} (重复=每日)")
print(f"[EXPECT] 推进后提醒时间 = {expected_next}")

created = lark.record_upsert(TOK, TBL, {
    "事项名称": "RECUR_TEST-每日检查",
    "提醒时间": past_str,
    "状态": "未提醒",
    "备注": "验证重复规则推进",
    "分类": "工作",
    "优先级": "中",
    "重复规则": "每日",
})
rid = created.get("record", {}).get("record_id_list", [None])[0]
print(f"[OK] record_id = {rid}")

print("\n[TICK] 触发调度器 ...")
reminder_tick.main()

# 拉回来看状态 + 提醒时间
recs2 = lark.record_list(TOK, TBL, limit=200)
target = next((r for r in recs2 if r["record_id"] == rid), None)
if not target:
    print("\n❌ 记录消失")
    sys.exit(2)

st = lark.cell_first(target["fields"].get("状态"))
when = lark.cell_first(target["fields"].get("提醒时间"))

print(f"\n[VERIFY]")
print(f"  状态     = {st!r}      期望 = '未提醒'")
print(f"  提醒时间 = {when!r}    期望 = {expected_next!r}")

ok = (st == "未提醒") and (when == expected_next)
if ok:
    print("\n✅ 重复规则推进正确")
else:
    print("\n❌ 重复规则推进异常")
sys.exit(0 if ok else 1)
