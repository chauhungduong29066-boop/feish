"""V2：检测已存在表 → 逐个 +field-create 加字段（避免 +table-create 部分写入）。

发现：之前 +table-create 失败但已建了空表壳子。这版直接给已知 table_id 逐个加字段。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from lib.lark import LarkError, _run, load_config  # noqa: E402

ENV_FILE = Path(r"E:\Hermes\.hermes\.env")

# 已知 table_id（从前次失败错误消息提取）
KNOWN_TABLES = {
    "FEISHU_DISPATCH": ("tblLYrkphujRCj9I", "xianyu_bot_派单流水"),
    "FEISHU_PRICING": ("tblacIdUYG17E9Df", "xianyu_bot_报价表"),
    "FEISHU_LEAD": ("tbl5uPS1j3uGgREV", "xianyu_bot_线索CRM"),
}


def _opt(*names: str) -> list[dict]:
    return [{"name": n} for n in names]


# Field specs (same as v1 but flat list per table_id)
FIELDS = {
    "tblLYrkphujRCj9I": [  # 派单流水
        ("日期", "datetime", None),
        ("闲鱼订单号", "text", None),
        ("闲鱼ID", "text", None),
        ("微信号", "text", None),
        ("客户实付价", "number", None),
        ("派单价", "number", None),
        ("利润(后填公式)", "number", None),
        ("接单写手", "text", None),
        ("稿件类型", "select", {"options": _opt("小红书", "公众号", "演讲稿", "工作报告", "竞聘材料", "PPT", "论文", "数据分析", "其他")}),
        ("字数", "number", None),
        ("客户档位", "select", {"options": _opt("学生", "职场", "体制内", "留学生", "企业")}),
        ("报价档位", "select", {"options": _opt("标准级", "专业级", "资深级")}),
        ("加急", "checkbox", None),
        ("状态", "select", {"options": _opt("接单", "写作中", "已交付", "确认收货", "7天质保期", "已结算", "退款")}),
        ("7天质保到期", "datetime", None),
        ("是否有售后修改", "checkbox", None),
        ("退款金额", "number", None),
        ("差评", "checkbox", None),
        ("备注", "text", None),
        ("录入时间", "created_at", None),
        ("更新时间", "updated_at", None),
    ],
    "tblacIdUYG17E9Df": [  # 报价表
        ("sku", "text", None),
        ("industry", "select", {"options": _opt("writing-sop", "xianyu", "saas-deploy", "generic")}),
        ("name_zh", "text", None),
        ("price_range", "text", None),
        ("unit", "text", None),
        ("lead_time", "text", None),
        ("notes", "text", None),
        ("修改次数", "number", None),
        ("客户档位", "select", {"multiple": True, "options": _opt("学生", "职场", "体制内", "留学生", "企业")}),
        ("最后更新", "updated_at", None),
    ],
    "tbl5uPS1j3uGgREV": [  # 线索 CRM
        ("created_at", "datetime", None),
        ("source_corp", "select", {"options": _opt("wecom_callback:external-sales", "weixin", "其他")}),
        ("customer_wxid", "text", None),
        ("customer_name", "text", None),
        ("industry", "select", {"options": _opt("cs-writing-sop", "cs-saas-deploy", "cs-ecommerce-xianyu", "cs-generic-fallback")}),
        ("intent_level", "select", {"options": _opt("high", "medium", "low", "transfer", "complaint")}),
        ("summary", "text", None),
        ("quantity", "number", None),
        ("budget", "text", None),
        ("timeline", "text", None),
        ("next_action", "select", {"options": _opt("ai_continue", "human_followup", "sales_followup", "urgent")}),
        ("assignee", "text", None),
        ("跟进状态", "select", {"options": _opt("未跟进", "已跟进", "已成交", "已流失")}),
        ("跟进备注", "text", None),
    ],
}


def list_existing_fields(base_token: str, table_id: str) -> set[str]:
    """获取已有字段名，跳过重复创建"""
    try:
        res = _run([
            "base", "+field-list",
            "--base-token", base_token,
            "--table-id", table_id,
            "--as", "user",
        ], timeout=30)
        items = res.get("data", {}).get("items", []) or []
        return {f.get("field_name") for f in items if f.get("field_name")}
    except Exception as exc:
        print(f"  ⚠️ 读字段列表失败: {type(exc).__name__}: {str(exc)[:100]}")
        return set()


def create_field(base_token: str, table_id: str, name: str, ftype: str, prop: dict | None) -> bool:
    payload = {"field_name": name, "type": ftype}
    if prop:
        payload["property"] = prop
    try:
        _run([
            "base", "+field-create",
            "--base-token", base_token,
            "--table-id", table_id,
            "--json", json.dumps(payload, ensure_ascii=False),
            "--as", "user",
        ], timeout=90)
        return True
    except Exception as exc:  # 捕获 TimeoutExpired + LarkError 等所有异常
        print(f"    ❌ {name}: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        return False


def append_to_env(updates: dict[str, str]) -> None:
    if not ENV_FILE.exists():
        return
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    keys = set(updates)
    seen: set[str] = set()
    new_lines: list[str] = []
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
    missing = keys - seen
    if missing:
        new_lines.append("")
        new_lines.append("# xianyu_bot CRM tables")
        for k in sorted(missing):
            new_lines.append(f"{k}={updates[k]}")
    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print(f"\n  ✅ 写入 {len(updates)} 个 KEY 到 {ENV_FILE}")


def main() -> int:
    cfg = load_config()
    base_token = cfg["app_token"]
    print(f"Base: {base_token}")
    print(f"URL : {cfg.get('base_url')}\n")

    env_updates: dict[str, str] = {
        "FEISHU_PRICING_BASE_TOKEN": base_token,
        "FEISHU_LEAD_BASE_TOKEN": base_token,
        "FEISHU_DISPATCH_BASE_TOKEN": base_token,
    }

    for prefix, (table_id, table_name) in KNOWN_TABLES.items():
        print(f"=== {table_name} ({table_id}) ===")
        env_updates[f"{prefix}_TABLE_ID"] = table_id
        existing = list_existing_fields(base_token, table_id)
        print(f"  已有字段: {len(existing)}")
        target_fields = FIELDS[table_id]
        added = 0
        skipped = 0
        failed = 0
        for name, ftype, prop in target_fields:
            if name in existing:
                skipped += 1
                continue
            if create_field(base_token, table_id, name, ftype, prop):
                added += 1
                print(f"    ✅ {name} ({ftype})")
            else:
                failed += 1
            time.sleep(0.25)  # rate limit
        print(f"  → 新增 {added} 个，跳过 {skipped} 个，失败 {failed} 个\n")

    append_to_env(env_updates)
    return 0


if __name__ == "__main__":
    sys.exit(main())
