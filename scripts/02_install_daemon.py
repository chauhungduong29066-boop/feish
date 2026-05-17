"""安装方式 B(无需管理员): 把 daemon 注册到 Windows 启动文件夹。

在 shell:startup 放一个 .vbs 启动器,登录时静默拉起 pythonw 跑 reminder_daemon.py。
启动后 daemon 进程常驻,每分钟 tick 一次。

立刻启动一次(不等下次登录),让你现在就能用。
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DAEMON_PY = ROOT / "scripts" / "reminder_daemon.py"
PYTHONW = shutil.which("pythonw") or shutil.which("python")

# Windows 启动文件夹(per-user,不需要 admin)
STARTUP_DIR = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
VBS_PATH = STARTUP_DIR / "FeishuReminderHub.vbs"


def main() -> int:
    if PYTHONW is None:
        print("[ERROR] 找不到 python / pythonw")
        return 1
    if not DAEMON_PY.exists():
        print(f"[ERROR] 找不到 {DAEMON_PY}")
        return 1
    if not STARTUP_DIR.exists():
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)

    # vbs 静默启动 pythonw,不弹任何窗口
    vbs = (
        'Set WshShell = CreateObject("WScript.Shell")\r\n'
        f'WshShell.Run """{PYTHONW}"" ""{DAEMON_PY}""", 0, False\r\n'
    )
    VBS_PATH.write_text(vbs, encoding="utf-8")
    print(f"[OK] 启动器已安装: {VBS_PATH}")

    # 立刻启动一次(不等下次登录)
    print("[STARTING] 立刻启动 daemon ...")
    subprocess.Popen(
        [str(PYTHONW), str(DAEMON_PY)],
        cwd=str(ROOT),
        creationflags=0x00000008,  # DETACHED_PROCESS
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print()
    print("=" * 50)
    print("  ✅ daemon 已安装")
    print("=" * 50)
    print(f"  启动器: {VBS_PATH}")
    print(f"  Daemon: {DAEMON_PY}")
    print(f"  日志:   {ROOT / 'logs' / 'daemon.log'}")
    print()
    print("  操作:")
    print(f"    停止:    python {ROOT / 'scripts' / '99_uninstall_daemon.py'}")
    print(f"    看日志:  type {ROOT / 'logs' / 'daemon.log'}")
    print(f"    手动 tick: python {ROOT / 'scripts' / 'reminder_tick.py'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
