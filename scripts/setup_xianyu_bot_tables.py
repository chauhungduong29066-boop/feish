"""自动在飞书 Base 下创建 xianyu_bot CRM 需要的 3 个表：
- xianyu_bot_派单流水
- xianyu_bot_报价表
- xianyu_bot_线索CRM

并把得到的 table_id 自动追加到 E:\\Hermes\\.hermes\\.env。

Usage:
    python d:\\feishu\\scripts\\setup_xianyu_bot_tables.py            # 实际执行
    python d:\\feishu\\scripts\\setup_xianyu_bot_tables.py --dry-run  # 只打印 schema 不建表
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

# 直接 import lib.lark 复用现有封装
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from lib.lark import LARK_CLI, LarkError, _run, load_config  # noqa: E402

ENV_FILE = Path(r"E:\Hermes\.hermes\.env")

# lark-cli 接受的 field type 字符串（不是飞书原生整数）
# 全集: text | number | select | datetime | created_at | updated_at |
#       user | group_chat | created_by | updated_by | link | formula |
#       lookup | auto_number | attachment | location | checkbox
FT_TEXT = "text"
FT_NUMBER = "number"
FT_SINGLE_SELECT = "select"     # 多选/单选通过 property.multiple 区分（lark-cli 风格）
FT_MULTI_SELECT = "select"
FT_DATETIME = "datetime"
FT_CHECKBOX = "checkbox"
FT_USER = "user"
FT_URL = "link"                  # lark-cli 把 URL 字段叫 link
FT_FORMULA = "formula"
FT_CREATED_TIME = "created_at"
FT_MODIFIED_TIME = "updated_at"


def _opt(*names: str) -> list[dict]:
    return [{"name": n} for n in names]


# ===========================================================================
# 表 1：派单流水表（运营核心，21 字段）
# ===========================================================================
TABLE_DISPATCH = {
    "name": "xianyu_bot_派单流水",
    "default_view_name": "全部派单",
    "fields": [
        {"name": "日期", "type": FT_DATETIME},
        {"name": "闲鱼订单号", "type": FT_TEXT},
        {"name": "闲鱼ID", "type": FT_TEXT},
        {"name": "微信号", "type": FT_TEXT},
        {"name": "客户实付价", "type": FT_NUMBER},
        {"name": "派单价", "type": FT_NUMBER},
        # 利润 = 实付价 - 派单价，建表后手动在 Web UI 设公式
        {"name": "利润(后填公式)", "type": FT_NUMBER},
        {"name": "接单写手", "type": FT_TEXT},
        {"name": "稿件类型", "type": FT_SINGLE_SELECT, "property": {"options": _opt("小红书", "公众号", "演讲稿", "工作报告", "竞聘材料", "PPT", "论文", "数据分析", "其他")}},
        {"name": "字数", "type": FT_NUMBER},
        {"name": "客户档位", "type": FT_SINGLE_SELECT, "property": {"options": _opt("学生", "职场", "体制内", "留学生", "企业")}},
        {"name": "报价档位", "type": FT_SINGLE_SELECT, "property": {"options": _opt("标准级", "专业级", "资深级")}},
        {"name": "加急", "type": FT_CHECKBOX},
        {"name": "状态", "type": FT_SINGLE_SELECT, "property": {"options": _opt("接单", "写作中", "已交付", "确认收货", "7天质保期", "已结算", "退款")}},
        {"name": "7天质保到期", "type": FT_DATETIME},
        {"name": "是否有售后修改", "type": FT_CHECKBOX},
        {"name": "退款金额", "type": FT_NUMBER},
        {"name": "差评", "type": FT_CHECKBOX},
        {"name": "备注", "type": FT_TEXT},
        {"name": "录入时间", "type": FT_CREATED_TIME},
        {"name": "更新时间", "type": FT_MODIFIED_TIME},
    ],
}

# ===========================================================================
# 表 2：报价表（cs-writing-sop 读取）
# ===========================================================================
TABLE_PRICING = {
    "name": "xianyu_bot_报价表",
    "default_view_name": "全部报价",
    "fields": [
        {"name": "sku", "type": FT_TEXT},
        {"name": "industry", "type": FT_SINGLE_SELECT, "property": {"options": _opt("writing-sop", "xianyu", "saas-deploy", "generic")}},
        {"name": "name_zh", "type": FT_TEXT},
        {"name": "price_range", "type": FT_TEXT},
        {"name": "unit", "type": FT_TEXT},
        {"name": "lead_time", "type": FT_TEXT},
        {"name": "notes", "type": FT_TEXT},
        {"name": "修改次数", "type": FT_NUMBER},
        {"name": "客户档位", "type": FT_SINGLE_SELECT, "property": {"multiple": True, "options": _opt("学生", "职场", "体制内", "留学生", "企业")}},
        {"name": "最后更新", "type": FT_MODIFIED_TIME},
    ],
}

# ===========================================================================
# 表 3：线索 CRM（feishu_write_lead 写入）
# ===========================================================================
TABLE_LEAD = {
    "name": "xianyu_bot_线索CRM",
    "default_view_name": "全部线索",
    "fields": [
        {"name": "created_at", "type": FT_DATETIME},
        {"name": "source_corp", "type": FT_SINGLE_SELECT, "property": {"options": _opt("wecom_callback:external-sales", "weixin", "其他")}},
        {"name": "customer_wxid", "type": FT_TEXT},
        {"name": "customer_name", "type": FT_TEXT},
        {"name": "industry", "type": FT_SINGLE_SELECT, "property": {"options": _opt("cs-writing-sop", "cs-saas-deploy", "cs-ecommerce-xianyu", "cs-generic-fallback")}},
        {"name": "intent_level", "type": FT_SINGLE_SELECT, "property": {"options": _opt("high", "medium", "low", "transfer", "complaint")}},
        {"name": "summary", "type": FT_TEXT},
        {"name": "quantity", "type": FT_NUMBER},
        {"name": "budget", "type": FT_TEXT},
        {"name": "timeline", "type": FT_TEXT},
        {"name": "next_action", "type": FT_SINGLE_SELECT, "property": {"options": _opt("ai_continue", "human_followup", "sales_followup", "urgent")}},
        {"name": "assignee", "type": FT_TEXT},
        {"name": "跟进状态", "type": FT_SINGLE_SELECT, "property": {"options": _opt("未跟进", "已跟进", "已成交", "已流失")}},
        {"name": "跟进备注", "type": FT_TEXT},
    ],
}

TABLES = [
    ("FEISHU_DISPATCH", TABLE_DISPATCH),
    ("FEISHU_PRICING", TABLE_PRICING),
    ("FEISHU_LEAD", TABLE_LEAD),
]


def create_table(base_token: str, spec: dict, dry_run: bool = False) -> str | None:
    """用 +table-create 一次性建表 + 字段。返回 table_id 或 None。"""
    fields_json = json.dumps(spec["fields"], ensure_ascii=False)
    args = [
        "base", "+table-create",
        "--base-token", base_token,
        "--name", spec["name"],
        "--fields", fields_json,
        "--as", "user",
    ]
    if dry_run:
        print(f"[DRY] base +table-create --name {spec['name']!r} --fields <{len(spec['fields'])} fields>")
        return None
    try:
        res = _run(args, timeout=60)
    except LarkError as exc:
        print(f"[FAIL] {spec['name']}: {exc}")
        return None
    data = res.get("data", {})
    table_id = data.get("table_id") or data.get("tableId")
    print(f"[OK]   {spec['name']} -> table_id={table_id}")
    return table_id


def append_to_env(updates: dict[str, str]) -> None:
    """把 KEY=VALUE 追加到 .env（若 KEY 已存在则替换）。"""
    if not ENV_FILE.exists():
        print(f"⚠️  {ENV_FILE} 不存在，跳过写入")
        return
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    keys = set(updates)
    new_lines: list[str] = []
    seen: set[str] = set()
    for line in lines:
        replaced = False
        for k in keys:
            if line.startswith(f"{k}="):
                new_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                replaced = True
                break
        if not replaced:
            new_lines.append(line)
    # 没替换到的当作新增
    if seen != keys:
        new_lines.append("")
        new_lines.append("# xianyu_bot CRM tables (added by setup_xianyu_bot_tables.py)")
        for k in sorted(keys - seen):
            new_lines.append(f"{k}={updates[k]}")
    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print(f"[OK]   wrote {len(updates)} keys to {ENV_FILE}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    base_token = cfg["app_token"]
    print(f"Base token: {base_token}")
    print(f"Base URL  : {cfg.get('base_url')}")
    print(f"Mode      : {'DRY-RUN' if args.dry_run else 'EXECUTE'}")
    print()

    env_updates: dict[str, str] = {"FEISHU_PRICING_BASE_TOKEN": base_token,
                                    "FEISHU_LEAD_BASE_TOKEN": base_token,
                                    "FEISHU_DISPATCH_BASE_TOKEN": base_token}

    for prefix, spec in TABLES:
        table_id = create_table(base_token, spec, dry_run=args.dry_run)
        if table_id:
            env_updates[f"{prefix}_TABLE_ID"] = table_id

    if not args.dry_run and len(env_updates) > 3:  # 至少有一个 table_id 加入
        print()
        append_to_env(env_updates)

    print()
    print("=== Summary ===")
    for k, v in sorted(env_updates.items()):
        print(f"  {k}={v}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
