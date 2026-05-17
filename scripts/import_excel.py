"""Excel → Bitable 批量导入。

读 template/reminder_template.xlsx 第一个 sheet,逐行解析后用 +record-batch-create
批量写入飞书多维表格。

使用:
    python scripts/import_excel.py                          # 用默认 template
    python scripts/import_excel.py D:\\path\\to\\your.xlsx  # 指定文件

校验:
- 必填:事项名称、提醒时间
- 时间格式必须能被 strptime("%Y-%m-%d %H:%M:%S") 或 "%Y-%m-%d %H:%M" 解析
- 单选字段值必须在白名单内,否则飞书会自动加新选项(不一定是坏事但会污染)

失败行不阻塞其他行,失败明细写到 logs/import_failures_<ts>.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark  # noqa: E402

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
DEFAULT_XLSX = ROOT / "template" / "reminder_template.xlsx"

EXPECTED_COLUMNS = [
    "事项名称", "提醒时间", "状态", "备注",
    "分类", "优先级", "重复规则", "自定义RRULE",
]

VALID_STATUS = {"未提醒", "已提醒", "已完成", "已忽略"}
VALID_CATEGORY = {"学习", "工作", "生活"}
VALID_PRIORITY = {"高", "中", "低"}
VALID_RECURRENCE = {"一次性", "每日", "每周一", "每月1号", "自定义RRULE"}


def _parse_datetime(s: str) -> str:
    """规整成 'YYYY-MM-DD HH:MM:SS'。可接受 datetime 对象、字符串、或 Excel 时间。"""
    if isinstance(s, dt.datetime):
        return s.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(s, dt.date):
        return dt.datetime.combine(s, dt.time()).strftime("%Y-%m-%d %H:%M:%S")
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return dt.datetime.strptime(s, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    raise ValueError(f"时间格式不识别: {s!r}")


def _validate_row(idx: int, row: dict) -> tuple[dict | None, str | None]:
    """校验单行。返回 (清洗后 fields, 错误); 二选一为 None。"""
    try:
        if not row.get("事项名称"):
            return None, "事项名称为空"
        if not row.get("提醒时间"):
            return None, "提醒时间为空"
        cleaned = {
            "事项名称": str(row["事项名称"]).strip(),
            "提醒时间": _parse_datetime(row["提醒时间"]),
            "状态":    str(row.get("状态") or "未提醒").strip(),
            "备注":    str(row.get("备注") or "").strip(),
            "分类":    str(row.get("分类") or "").strip() or None,
            "优先级":  str(row.get("优先级") or "").strip() or None,
            "重复规则": str(row.get("重复规则") or "一次性").strip(),
            "自定义RRULE": str(row.get("自定义RRULE") or "").strip(),
        }
        if cleaned["状态"] not in VALID_STATUS:
            return None, f"状态非法: {cleaned['状态']!r}"
        if cleaned["分类"] and cleaned["分类"] not in VALID_CATEGORY:
            return None, f"分类非法: {cleaned['分类']!r}"
        if cleaned["优先级"] and cleaned["优先级"] not in VALID_PRIORITY:
            return None, f"优先级非法: {cleaned['优先级']!r}"
        if cleaned["重复规则"] not in VALID_RECURRENCE:
            return None, f"重复规则非法: {cleaned['重复规则']!r}"
        # 清掉空字段(否则飞书会写 null 进 select 字段导致问题)
        cleaned = {k: v for k, v in cleaned.items() if v not in (None, "")}
        return cleaned, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "xlsx",
        nargs="?",
        type=Path,
        default=DEFAULT_XLSX,
        help=f"Excel 文件路径,默认 {DEFAULT_XLSX}",
    )
    ap.add_argument("--sheet", default=None, help="sheet 名,默认第一个")
    ap.add_argument("--dry-run", action="store_true", help="只校验不写入")
    args = ap.parse_args()

    if not args.xlsx.exists():
        print(f"[ERROR] 文件不存在: {args.xlsx}")
        return 1

    cfg = lark.load_config()
    print(f"[CFG] base={cfg['app_token']} table={cfg['table_id']}")

    wb = load_workbook(args.xlsx, data_only=True)
    ws = wb[args.sheet] if args.sheet else wb.worksheets[0]
    print(f"[XLSX] {args.xlsx} sheet={ws.title} rows={ws.max_row}")

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        print("[ERROR] 空表")
        return 1

    headers = [str(c).strip() if c else "" for c in rows[0]]
    missing = [c for c in EXPECTED_COLUMNS if c not in headers]
    if missing:
        print(f"[ERROR] 缺列: {missing}")
        print(f"        当前列: {headers}")
        return 1

    valid_records: list[dict] = []
    failures: list[tuple[int, str]] = []
    for i, row in enumerate(rows[1:], start=2):
        if all(c in (None, "") for c in row):
            continue  # 跳空行
        rec = dict(zip(headers, row))
        cleaned, err = _validate_row(i, rec)
        if cleaned:
            valid_records.append(cleaned)
        else:
            failures.append((i, err or ""))
            print(f"  [行 {i:3d}] ❌ {err}")

    print(f"\n[SUMMARY] 有效 {len(valid_records)} 行 / 失败 {len(failures)} 行")

    if failures:
        LOGS.mkdir(exist_ok=True)
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        fail_path = LOGS / f"import_failures_{ts}.csv"
        with open(fail_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["行号", "错误"])
            w.writerows(failures)
        print(f"[LOG] 失败明细: {fail_path}")

    if not valid_records:
        print("[NOP] 无有效行,退出")
        return 0

    if args.dry_run:
        print(f"[DRY-RUN] 不写入。示例 cleaned row:")
        import json
        print(json.dumps(valid_records[0], ensure_ascii=False, indent=2))
        return 0

    # batch-create:列存储格式 {fields: [...names...], rows: [[v1,v2,...], ...]}
    # 取所有 valid_records 出现过的列的并集
    all_fields = [k for k in EXPECTED_COLUMNS if any(k in r for r in valid_records)]
    excel_rows = [[r.get(k, None) for k in all_fields] for r in valid_records]
    result = lark.record_batch_create(
        cfg["app_token"], cfg["table_id"], all_fields, excel_rows
    )
    created_count = len(result.get("records") or result.get("record_id_list") or excel_rows)
    print(f"\n✅ 已导入 {created_count} 条到飞书 Bitable")
    print(f"   表格:  {cfg['base_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
