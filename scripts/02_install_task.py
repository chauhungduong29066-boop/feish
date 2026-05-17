"""注册 Windows 计划任务 FeishuReminderHub。

每分钟唤起一次 reminder_tick.py,在后台静默运行(pythonw 不弹黑窗)。

幂等:任务已存在则覆盖(/F)。

卸载:python 99_uninstall_task.py 或 schtasks /Delete /TN FeishuReminderHub /F
"""
from __future__ import annotations

import io
import shutil
import subprocess
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TASK_NAME = "FeishuReminderHub"
ROOT = Path(__file__).resolve().parent.parent
TICK_PY = ROOT / "scripts" / "reminder_tick.py"

# 优先用 pythonw.exe 不弹黑窗;没有就退回 python.exe
PYTHONW = shutil.which("pythonw") or shutil.which("python")
if PYTHONW is None:
    print("[ERROR] 找不到 python / pythonw,请确认 Python 在 PATH 里")
    sys.exit(1)


def main() -> int:
    if not TICK_PY.exists():
        print(f"[ERROR] 找不到 {TICK_PY}")
        return 1

    # 用 PowerShell Register-ScheduledTask 创建 per-user 任务,避开 schtasks 需要 admin 的问题。
    # Trigger: 每 1 分钟重复(用 -RepetitionInterval 实现)
    # Settings: AllowStartIfOnBatteries + DontStopIfGoingOnBatteries 让笔记本拔电源时也跑
    ps_script = f"""
$action = New-ScheduledTaskAction -Execute '{PYTHONW}' -Argument '"{TICK_PY}"'
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
Register-ScheduledTask -TaskName '{TASK_NAME}' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
Write-Output "OK"
""".strip()

    print(f"[PS] Register-ScheduledTask {TASK_NAME}")
    rc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", ps_script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if rc.returncode != 0 or "OK" not in (rc.stdout or ""):
        print(f"[FAIL] PowerShell rc={rc.returncode}")
        print(f"  stdout: {rc.stdout}")
        print(f"  stderr: {rc.stderr}")
        return rc.returncode or 1

    print()
    print("=" * 50)
    print(f"  ✅ 计划任务 '{TASK_NAME}' 已注册")
    print("=" * 50)
    print(f"  频率: 每 1 分钟")
    print(f"  执行: {PYTHONW} {TICK_PY}")
    print()
    print("  查看状态:    schtasks /Query /TN FeishuReminderHub /V /FO LIST")
    print("  立刻测试:    schtasks /Run /TN FeishuReminderHub")
    print(f"  卸载:        python {Path(__file__).parent / '99_uninstall_task.py'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
