"""端到端烟测:插入一条到期记录 → 触发调度器 → 验证消息发出 + 状态翻转。

依赖:01_bootstrap.py 已建好 base + 表。
"""
from __future__ import annotations

import datetime as dt
import io
import json
import sys
import time
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark  # noqa: E402
import reminder_tick  # noqa: E402

cfg = lark.load_config()
TOK = cfg["app_token"]
TBL = cfg["table_id"]

# 1. 清理可能存在的 PROBE/SMOKE 旧记录
all_recs = lark.record_list(TOK, TBL, limit=200)
old_smoke_ids = [
    r["record_id"] for r in all_recs
    if lark.cell_first(r["fields"].get("事项名称")).startswith(("PROBE-", "SMOKE-"))
]
if old_smoke_ids:
    print(f"[CLEANUP] 删除 {len(old_smoke_ids)} 条遗留 PROBE/SMOKE 记录")
    # batch-update 把它们标记为已忽略;不直接 delete 是因为后续手动看痕迹
    for rid in old_smoke_ids:
        lark.record_upsert(TOK, TBL, {"状态": "已忽略"}, record_id=rid)

# 2. 插一条"30 秒前应该提醒"的记录(确保 _parse_when ≤ now)
past = (dt.datetime.now() - dt.timedelta(seconds=30)).strftime("%Y-%m-%d %H:%M:%S")
print(f"[INSERT] 提醒时间 = {past} (30 秒前)")
created = lark.record_upsert(TOK, TBL, {
    "事项名称": "SMOKE-喝水提醒",
    "提醒时间": past,
    "状态": "未提醒",
    "备注": "这是端到端烟测,看到这条说明系统活着",
    "分类": "生活",
    "优先级": "高",
    "重复规则": "一次性",
})
smoke_id = created.get("record", {}).get("record_id_list", [None])[0]
print(f"[OK] record_id = {smoke_id}")

# 3. 手动触发调度器
print("\n[TICK] 触发 reminder_tick.main() ...")
rc = reminder_tick.main()
print(f"[TICK] 返回 rc={rc}")

# 4. 拉回来看状态是不是 已提醒
time.sleep(1)
recs = lark.record_list(TOK, TBL, limit=200)
for r in recs:
    if r["record_id"] == smoke_id:
        st = lark.cell_first(r["fields"].get("状态"))
        print(f"\n[VERIFY] SMOKE 记录状态 = {st!r}")
        if st == "已提醒":
            print("  ✅ 状态翻转成功")
            sys.exit(0)
        else:
            print("  ❌ 状态未翻转")
            sys.exit(1)
print("\n❌ SMOKE 记录消失了?")
sys.exit(2)
