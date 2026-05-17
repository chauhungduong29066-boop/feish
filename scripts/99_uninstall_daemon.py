"""卸载 daemon:从启动文件夹移除 + kill 当前 daemon 进程。"""
from __future__ import annotations

import io
import os
import sys
import time
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PID_FILE = ROOT / "logs" / ".daemon.pid"
STARTUP_DIR = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
VBS_PATH = STARTUP_DIR / "FeishuReminderHub.vbs"


def main() -> int:
    # 1. 移除启动项
    if VBS_PATH.exists():
        VBS_PATH.unlink()
        print(f"[OK] 移除启动器: {VBS_PATH}")
    else:
        print(f"[SKIP] 启动器不存在: {VBS_PATH}")

    # 2. kill daemon 进程
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text().strip())
            try:
                os.kill(pid, 9)  # SIGTERM 在 Windows 下 = TerminateProcess
                time.sleep(0.5)
                print(f"[OK] kill daemon pid={pid}")
            except (OSError, ProcessLookupError):
                print(f"[SKIP] pid={pid} 已不存在")
            PID_FILE.unlink(missing_ok=True)
        except Exception as e:
            print(f"[WARN] kill 失败: {e}")
    else:
        print("[SKIP] PID 文件不存在,daemon 可能没在跑")

    print("\n✅ daemon 已卸载")
    return 0


if __name__ == "__main__":
    sys.exit(main())
