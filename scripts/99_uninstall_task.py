"""卸载 Windows 计划任务 FeishuReminderHub。"""
from __future__ import annotations

import io
import subprocess
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TASK_NAME = "FeishuReminderHub"


def main() -> int:
    rc = subprocess.run(
        ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]
    ).returncode
    if rc == 0:
        print(f"✅ 已卸载 '{TASK_NAME}'")
    else:
        print(f"[FAIL] schtasks 返回 {rc};任务可能本就不存在")
    return rc


if __name__ == "__main__":
    sys.exit(main())
