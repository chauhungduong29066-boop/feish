"""V3：用 lark-cli api 直接调飞书原生 API 补齐 select / multi_select / formula 字段。

绕过 lark-cli +field-create 的简化 schema 问题——直接 POST 到
/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields
飞书原生 API 接受整数 type (3=select, 4=multi_select, 20=formula) 和完整 property。

公式字段创建后还需要单独 PATCH 把公式写入（因为公式引用其他字段必须等其他字段先存在）。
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

# 飞书原生整数 type
TYPE_TEXT = 1
TYPE_NUMBER = 2
TYPE_SELECT = 3
TYPE_MULTI_SELECT = 4
TYPE_DATETIME = 5
TYPE_CHECKBOX = 7
TYPE_FORMULA = 20

KNOWN_TABLES = {
    "tblLYrkphujRCj9I": "xianyu_bot_派单流水",
    "tblacIdUYG17E9Df": "xianyu_bot_报价表",
    "tbl5uPS1j3uGgREV": "xianyu_bot_线索CRM",
}


def _opt(*names: str) -> list[dict]:
    return [{"name": n} for n in names]


# 只列还没建的 select / 公式字段 + 1 个 timeout 失败的 number（派单价）
# v2 已经成功的字段不再重建
MISSING_FIELDS = {
    "tblLYrkphujRCj9I": [  # 派单流水
        {"field_name": "派单价", "type": TYPE_NUMBER, "property": {"formatter": "0.00"}},
        {"field_name": "稿件类型", "type": TYPE_SELECT, "property": {"options": _opt("小红书", "公众号", "演讲稿", "工作报告", "竞聘材料", "PPT", "论文", "数据分析", "其他")}},
        {"field_name": "客户档位", "type": TYPE_SELECT, "property": {"options": _opt("学生", "职场", "体制内", "留学生", "企业")}},
        {"field_name": "报价档位", "type": TYPE_SELECT, "property": {"options": _opt("标准级", "专业级", "资深级")}},
        {"field_name": "状态", "type": TYPE_SELECT, "property": {"options": _opt("接单", "写作中", "已交付", "确认收货", "7天质保期", "已结算", "退款")}},
    ],
    "tblacIdUYG17E9Df": [  # 报价表
        {"field_name": "industry", "type": TYPE_SELECT, "property": {"options": _opt("writing-sop", "xianyu", "saas-deploy", "generic")}},
        {"field_name": "客户档位", "type": TYPE_MULTI_SELECT, "property": {"options": _opt("学生", "职场", "体制内", "留学生", "企业")}},
    ],
    "tbl5uPS1j3uGgREV": [  # 线索 CRM
        {"field_name": "source_corp", "type": TYPE_SELECT, "property": {"options": _opt("wecom_callback:external-sales", "weixin", "其他")}},
        {"field_name": "industry", "type": TYPE_SELECT, "property": {"options": _opt("cs-writing-sop", "cs-saas-deploy", "cs-ecommerce-xianyu", "cs-generic-fallback")}},
        {"field_name": "intent_level", "type": TYPE_SELECT, "property": {"options": _opt("high", "medium", "low", "transfer", "complaint")}},
        {"field_name": "next_action", "type": TYPE_SELECT, "property": {"options": _opt("ai_continue", "human_followup", "sales_followup", "urgent")}},
        {"field_name": "跟进状态", "type": TYPE_SELECT, "property": {"options": _opt("未跟进", "已跟进", "已成交", "已流失")}},
    ],
}

# 公式字段（独立处理：先创建空 formula，再 PATCH 写公式，因为飞书 API 限制）
FORMULA_FIELDS = {
    "tblLYrkphujRCj9I": [
        {"field_name": "利润", "type": TYPE_FORMULA, "property": {"formula_expression": "[客户实付价]-[派单价]"}},
    ],
}


def list_existing_fields(app_token: str, table_id: str) -> set[str]:
    """用原生 API 拿字段列表"""
    try:
        res = _run([
            "api", "GET",
            f"/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields",
            "--as", "user",
        ], timeout=120)  # 飞书 API 慢，提高超时
        items = res.get("data", {}).get("items", []) or []
        return {f.get("field_name") for f in items if f.get("field_name")}
    except Exception as exc:
        print(f"  ⚠️ list fields failed: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        return set()


def create_field_native(app_token: str, table_id: str, payload: dict) -> bool:
    """用原生 API POST 创建字段，带重试"""
    for attempt in range(1, 3):
        try:
            _run([
                "api", "POST",
                f"/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields",
                "--data", json.dumps(payload, ensure_ascii=False),
                "--as", "user",
            ], timeout=180)  # 飞书 API 创建字段慢，需要 30-90s
            return True
        except Exception as exc:
            msg = str(exc)[:180]
            if "FieldNameDuplicated" in msg:
                print(f"    ⏭️  {payload['field_name']} 已存在（duplicated）", flush=True)
                return True  # 视为成功（已建过）
            if attempt < 2:
                print(f"    ⚠️ {payload['field_name']} 重试 {attempt}/2: {msg[:60]}", flush=True)
                time.sleep(3)
                continue
            print(f"    ❌ {payload['field_name']}: {msg}", flush=True)
            return False
    return False


def main() -> int:
    cfg = load_config()
    app_token = cfg["app_token"]
    print(f"App token: {app_token}\n", flush=True)

    total_added = 0
    total_failed = 0
    total_skipped = 0

    for table_id, table_name in KNOWN_TABLES.items():
        print(f"=== {table_name} ({table_id}) ===", flush=True)
        existing = list_existing_fields(app_token, table_id)
        print(f"  已有字段 {len(existing)} 个", flush=True)

        # 1. 补 select / number 字段
        for payload in MISSING_FIELDS.get(table_id, []):
            name = payload["field_name"]
            if name in existing:
                print(f"    ⏭️  {name} 已存在，跳过", flush=True)
                total_skipped += 1
                continue
            if create_field_native(app_token, table_id, payload):
                print(f"    ✅ {name} (type={payload['type']})", flush=True)
                total_added += 1
            else:
                total_failed += 1
            time.sleep(0.3)

        # 2. 公式字段（如果有，且依赖字段都已建好）
        for payload in FORMULA_FIELDS.get(table_id, []):
            name = payload["field_name"]
            if name in existing:
                print(f"    ⏭️  {name} 已存在，跳过", flush=True)
                total_skipped += 1
                continue
            # 重新查一次字段列表，确认引用字段都已建好
            refreshed = list_existing_fields(app_token, table_id)
            formula = payload.get("property", {}).get("formula_expression", "")
            referenced = []
            for part in formula.replace("[", "|").replace("]", "|").split("|"):
                if part and part not in refreshed and part not in "+-*/()" and not part.strip().isdigit():
                    referenced.append(part)
            missing_refs = [r for r in referenced if r not in refreshed]
            if missing_refs:
                print(f"    ⚠️  {name} 跳过：依赖字段尚未建好: {missing_refs}", flush=True)
                total_failed += 1
                continue
            if create_field_native(app_token, table_id, payload):
                print(f"    ✅ {name} (公式)", flush=True)
                total_added += 1
            else:
                total_failed += 1
            time.sleep(0.3)

        print(flush=True)

    print("=== Summary ===", flush=True)
    print(f"  新增: {total_added}", flush=True)
    print(f"  跳过: {total_skipped}", flush=True)
    print(f"  失败: {total_failed}", flush=True)
    return 0 if total_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
