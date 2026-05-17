"""一次性探针:写一条记录、立刻拉回来看真实数据格式。

确认 datetime 字段在读/写两端各是什么形态(字符串 vs 毫秒)、select 字段是
对象还是字符串、record_id 在哪一层。结果决定调度器的解析逻辑。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark  # noqa: E402

cfg = lark.load_config()
TOK = cfg["app_token"]
TBL = cfg["table_id"]

print("=== 写一条探针记录 ===")
created = lark.record_upsert(TOK, TBL, {
    "事项名称": "PROBE-自动删除我",
    "提醒时间": "2026-05-12 23:59:00",
    "状态": "未提醒",
    "备注": "format probe",
    "分类": "工作",
    "优先级": "低",
    "重复规则": "一次性",
})
print(json.dumps(created, ensure_ascii=False, indent=2))
rec_id = created.get("record", {}).get("record_id") or created.get("record_id")
print(f"\n[OK] record_id = {rec_id}")

print("\n=== 拉回来看格式 ===")
recs = lark.record_list(TOK, TBL, limit=5)
print(f"共 {len(recs)} 条")
for r in recs[:3]:
    print(json.dumps(r, ensure_ascii=False, indent=2))
    print("---")
