"""调度器主体 — 每分钟由 Windows 计划任务唤起一次。

流程:
1. 加锁(单实例)
2. 加载配置
3. 拉所有记录,过滤出"状态=未提醒 AND 提醒时间 ≤ now"
4. 对每条:
   - 发飞书私聊 markdown
   - 一次性:状态翻成"已提醒"
   - 重复  :提醒时间 → 下次时间,状态保持"未提醒"
5. 写日志,释放锁

幂等保证:状态字段是单选,翻成"已提醒"后下分钟 tick 就跳过;重复记录
推到下次时间后,下分钟时间不到也跳过。即使脚本被杀也无副作用。

容错:
- 单条记录失败不影响其他记录(每条独立 try-except)
- 任何顶层异常都写日志,不向上抛(否则 Windows 计划任务历史里会一堆红)
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import traceback
from pathlib import Path

# 统一 stdout 编码,Windows 计划任务捕获 stdout 时也能正确写中文日志
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark, recurrence, card  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = ROOT / "logs"
LOCK_FILE = LOGS_DIR / ".tick.lock"
LOCK_MAX_AGE_SEC = 300  # 锁文件 5 分钟自动失效,防止脚本崩溃后死锁

STATUS_PENDING = "未提醒"
STATUS_DONE = "已提醒"


def _log(msg: str) -> None:
    """同时输出到 stdout 和 logs/YYYY-MM-DD.log。"""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGS_DIR / (dt.date.today().isoformat() + ".log")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _acquire_lock() -> bool:
    """文件锁。返回 True 表示拿到,False 表示已有同名进程在跑。"""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.exists():
        age = dt.datetime.now().timestamp() - LOCK_FILE.stat().st_mtime
        if age < LOCK_MAX_AGE_SEC:
            return False
        # 过期锁,清掉重夺
        _log(f"清除过期锁 (age={age:.0f}s)")
    LOCK_FILE.write_text(str(os.getpid()))
    return True


def _release_lock() -> None:
    try:
        LOCK_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def _parse_when(s: str) -> dt.datetime | None:
    """飞书 datetime 字段读出来的字符串,标准格式 'YYYY-MM-DD HH:mm:ss'。"""
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            return dt.datetime.strptime(s, "%Y-%m-%d %H:%M")
        except ValueError:
            return None


def main() -> int:
    if not _acquire_lock():
        _log("[SKIP] 锁被占用,另一个 tick 还在跑")
        return 0
    try:
        cfg = lark.load_config()
        tok = cfg["app_token"]
        tbl = cfg["table_id"]
        open_id = cfg["my_open_id"]
        # now 不截秒:计划任务每分钟跑一次,now 实际是 HH:MM:01~05 之间,
        # 这样 when=HH:MM:00 ~ HH:MM:59 都能匹配上(避免错过分钟内任意秒)。
        now = dt.datetime.now()

        # 拉所有未提醒记录(<=200,个人级足够)
        recs = lark.record_list(tok, tbl, limit=200)
        due = []
        for r in recs:
            f = r["fields"]
            status = lark.cell_first(f.get("状态"))
            if status != STATUS_PENDING:
                continue
            when = _parse_when(lark.cell_first(f.get("提醒时间")))
            if when is None:
                continue
            if when <= now:
                due.append((r, when))

        _log(f"tick now={now.strftime('%H:%M')} 总记录={len(recs)} 待发={len(due)}")

        for rec, when in due:
            rid = rec["record_id"]
            f = rec["fields"]
            name = lark.cell_first(f.get("事项名称"))
            rule = lark.cell_first(f.get("重复规则")) or "一次性"
            custom = lark.cell_first(f.get("自定义RRULE")) or ""

            try:
                # 1. 发消息(纯文本,飞书 markdown 路径会截断长内容)
                text = card.render_text(f)
                lark.im_send_text(open_id, text)
                _log(f"  [SENT] '{name}' (rid={rid})")

                # 2. 状态/时间推进
                if rule in ("", "一次性"):
                    lark.record_upsert(tok, tbl, {"状态": STATUS_DONE}, record_id=rid)
                    _log(f"         → 状态 → 已提醒")
                else:
                    nxt = recurrence.advance_until_future(rule, when, custom, now=now)
                    if nxt is None:
                        lark.record_upsert(tok, tbl, {"状态": STATUS_DONE}, record_id=rid)
                        _log(f"         → 重复无下次,状态 → 已提醒")
                    else:
                        nxt_str = nxt.strftime("%Y-%m-%d %H:%M:%S")
                        lark.record_upsert(tok, tbl, {"提醒时间": nxt_str}, record_id=rid)
                        _log(f"         → 下次提醒 {nxt_str}")
            except Exception as e:
                _log(f"  [FAIL] '{name}' (rid={rid}): {e}")
                # 不 raise,继续处理其他记录

        return 0
    except Exception:
        _log("[FATAL] " + traceback.format_exc())
        return 1
    finally:
        _release_lock()


if __name__ == "__main__":
    sys.exit(main())
