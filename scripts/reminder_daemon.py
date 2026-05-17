"""常驻调度守护进程 — 不需要管理员权限的替代方案。

每 60 秒对齐到分钟边界跑一次 reminder_tick.main(),写 PID 到 logs/.daemon.pid
方便 99_uninstall_daemon.py kill。

用 pythonw 启动后台无窗口运行。Ctrl-C 或 SIGTERM 退出。
"""
from __future__ import annotations

import datetime as dt
import io
import os
import sys
import time
import traceback
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))
import reminder_tick  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
PID_FILE = LOGS / ".daemon.pid"
DAEMON_LOG = LOGS / "daemon.log"


def _log(msg: str) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    line = f"[{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n"
    with open(DAEMON_LOG, "a", encoding="utf-8") as f:
        f.write(line)


def _is_alive(pid: int) -> bool:
    """Windows 下检查进程存活的便捷方法。"""
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def _check_existing_daemon() -> bool:
    """如果已有 daemon 在跑,返回 True。"""
    if not PID_FILE.exists():
        return False
    try:
        old_pid = int(PID_FILE.read_text().strip())
        if _is_alive(old_pid):
            _log(f"[STARTUP] 检测到已有 daemon pid={old_pid},新实例退出")
            return True
        else:
            _log(f"[STARTUP] PID 文件指向死进程 {old_pid},清掉重夺")
            PID_FILE.unlink(missing_ok=True)
    except Exception as e:
        _log(f"[STARTUP] PID 文件解析失败: {e},强制覆盖")
        PID_FILE.unlink(missing_ok=True)
    return False


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)

    if _check_existing_daemon():
        return 0

    PID_FILE.write_text(str(os.getpid()))
    _log(f"[STARTUP] daemon 启动 pid={os.getpid()} python={sys.executable}")

    try:
        while True:
            # 对齐到下一个分钟边界(秒数 = 0~5),避免提醒时间整分钟时漏掉
            now = dt.datetime.now()
            next_min = (now + dt.timedelta(minutes=1)).replace(
                second=2, microsecond=0
            )
            sleep_sec = max(1, (next_min - now).total_seconds())
            time.sleep(sleep_sec)

            try:
                reminder_tick.main()
            except Exception:
                _log("[TICK_ERR] " + traceback.format_exc())
                # 不退出循环,继续等下次

    except KeyboardInterrupt:
        _log("[SHUTDOWN] KeyboardInterrupt")
    except Exception:
        _log("[FATAL] " + traceback.format_exc())
    finally:
        try:
            PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
