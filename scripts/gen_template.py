"""生成 Excel 模板 template/reminder_template.xlsx。

7 列对齐 Bitable schema(主字段 + 7 业务字段)。第二个 sheet 写说明。

跑一次就行;以后修改字段时再跑一次覆盖。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "template" / "reminder_template.xlsx"

HEADERS = [
    ("事项名称", 24),
    ("提醒时间", 18),
    ("状态", 10),
    ("备注", 28),
    ("分类", 10),
    ("优先级", 10),
    ("重复规则", 14),
    ("自定义RRULE", 26),
]

SAMPLE_ROWS = [
    ["每日喝水提醒",        "2026-05-13 09:00:00", "未提醒", "上午多喝水",       "生活", "中", "每日",       ""],
    ["周一晨会",            "2026-05-13 09:30:00", "未提醒", "腾讯会议室 A",     "工作", "高", "每周一",     ""],
    ["月初交月报",          "2026-06-01 18:00:00", "未提醒", "整月 KR 进度汇总", "工作", "高", "每月1号",    ""],
    ["周二周四英语自习",    "2026-05-12 20:00:00", "未提醒", "Anki + 听写",     "学习", "中", "自定义RRULE", "FREQ=WEEKLY;BYDAY=TU,TH"],
    ["体检 6 个月一次",     "2026-11-12 10:00:00", "未提醒", "去年 5 月体过",   "生活", "低", "自定义RRULE", "FREQ=MONTHLY;INTERVAL=6"],
]

INSTRUCTIONS = [
    ("字段", "类型", "可选值 / 说明"),
    ("事项名称",    "文本(必填)", "短描述,飞书表格主字段"),
    ("提醒时间",    "日期时间(必填)", "格式: YYYY-MM-DD HH:mm:ss,精度到分钟"),
    ("状态",        "单选",          "未提醒 / 已提醒 / 已完成 / 已忽略 — 默认填 未提醒"),
    ("备注",        "文本(可空)",    "任意补充说明"),
    ("分类",        "单选",          "学习 / 工作 / 生活"),
    ("优先级",      "单选",          "高 / 中 / 低"),
    ("重复规则",    "单选",          "一次性 / 每日 / 每周一 / 每月1号 / 自定义RRULE"),
    ("自定义RRULE", "文本(可空)",    "仅当重复规则=自定义RRULE 时填,见下方 RRULE 例"),
    ("",            "",              ""),
    ("RRULE 示例",  "",              ""),
    ("FREQ=DAILY",                  "", "每天"),
    ("FREQ=DAILY;INTERVAL=2",       "", "每两天"),
    ("FREQ=WEEKLY;BYDAY=MO",        "", "每周一(等同于 单选'每周一')"),
    ("FREQ=WEEKLY;BYDAY=TU,TH",     "", "每周二、周四"),
    ("FREQ=WEEKLY;BYDAY=MO,WE,FR",  "", "每周一三五"),
    ("FREQ=MONTHLY;BYMONTHDAY=1",   "", "每月 1 号(等同于 单选'每月1号')"),
    ("FREQ=MONTHLY;BYMONTHDAY=15",  "", "每月 15 号"),
    ("FREQ=MONTHLY;INTERVAL=3",     "", "每 3 个月"),
]


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    # ----- Sheet 1: 数据 -----
    ws = wb.active
    ws.title = "提醒事项"
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2E75B6")
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")

    for col_idx, (name, width) in enumerate(HEADERS, start=1):
        c = ws.cell(row=1, column=col_idx, value=name)
        c.font = header_font
        c.fill = header_fill
        c.alignment = align_center
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    for r_idx, row in enumerate(SAMPLE_ROWS, start=2):
        for c_idx, val in enumerate(row, start=1):
            c = ws.cell(row=r_idx, column=c_idx, value=val)
            c.alignment = align_left

    ws.freeze_panes = "A2"

    # ----- Sheet 2: 说明 -----
    ws2 = wb.create_sheet("字段说明")
    for r_idx, row in enumerate(INSTRUCTIONS, start=1):
        for c_idx, val in enumerate(row, start=1):
            c = ws2.cell(row=r_idx, column=c_idx, value=val)
            if r_idx == 1:
                c.font = header_font
                c.fill = header_fill
                c.alignment = align_center
            else:
                c.alignment = align_left
    ws2.column_dimensions["A"].width = 30
    ws2.column_dimensions["B"].width = 18
    ws2.column_dimensions["C"].width = 50

    wb.save(OUT)
    print(f"✅ 模板已生成: {OUT}")
    print(f"   sheet1 = 提醒事项(5 行示例)")
    print(f"   sheet2 = 字段说明 (RRULE 用法)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
