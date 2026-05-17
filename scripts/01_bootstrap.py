"""阶段 1 — 一键初始化飞书提醒中心。

流程:
1. 抓自己的 open_id
2. 创建 Bitable "提醒中心"
3. 在其中建表 "提醒事项",含 8 字段
4. 加视图 "今日待办"
5. 写 D:\\feishu\\config\\base.json

幂等:配置已存在则停下,加 --force 才重建(不会删旧 Bitable)。
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))
from lib import lark  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "base.json"
FIELDS_PATH = Path(__file__).parent / "fields_schema.json"


def main() -> int:
    ap = argparse.ArgumentParser(description="飞书提醒中心 bootstrap")
    ap.add_argument("--force", action="store_true", help="覆盖已有配置")
    ap.add_argument(
        "--use-base",
        metavar="TOKEN",
        help="复用已存在的 Bitable(传 base_token);不再创建新 base",
    )
    ap.add_argument(
        "--use-base-url",
        metavar="URL",
        help="若 --use-base 没给 URL 也可单独提供",
    )
    ap.add_argument(
        "--use-table",
        metavar="TBL_ID",
        help="复用已存在的表(传 table_id);跳过 +table-create,逐个 +field-create",
    )
    args = ap.parse_args()

    if CONFIG_PATH.exists() and not args.force:
        print(f"[SKIP] {CONFIG_PATH} 已存在;加 --force 才重建。")
        print(CONFIG_PATH.read_text(encoding="utf-8"))
        return 0

    # ---- 0. 抓 user ----
    print("[1/5] 抓 open_id ...", flush=True)
    user = lark.get_self_user()
    open_id = user["open_id"]
    name = user["name"]
    print(f"      open_id = {open_id}  ({name})")

    # ---- 1. 建 Bitable(或复用)----
    if args.use_base:
        app_token = args.use_base
        base_url = args.use_base_url or f"https://feishu.cn/base/{app_token}"
        print(f"[2/5] 复用现有 Bitable: {app_token}")
    else:
        print("[2/5] 建 Bitable '提醒中心' ...", flush=True)
        base_data = lark.base_create("提醒中心")
        # 飞书 v3 API: data.base.base_token (注意不是 app_token)
        app = base_data.get("base") or base_data.get("app") or base_data
        app_token = (
            app.get("base_token")
            or app.get("app_token")
            or base_data.get("base_token")
            or base_data.get("app_token")
        )
        base_url = app.get("url") or base_data.get("url")
        if not app_token:
            raise RuntimeError(
                f"未拿到 base_token: {json.dumps(base_data, ensure_ascii=False)}"
            )
        print(f"      base_token = {app_token}")
        print(f"      url        = {base_url}")

    # ---- 2. 建表 + 8 字段 ----
    fields = json.loads(FIELDS_PATH.read_text(encoding="utf-8"))
    if args.use_table:
        table_id = args.use_table
        print(f"[3/5] 复用已有表 {table_id} + 逐个补字段 ...", flush=True)
        # 先列出已有字段,只加缺的;主字段(name=事项名称)已经在了,跳过
        existing = {f["name"]: f for f in lark.field_list(app_token, table_id)}
        added, skipped, failed = 0, 0, 0
        for field in fields:
            fname = field["name"]
            if fname in existing:
                # 主字段已经是 text 类型,与我们 schema[0] 一致,跳过即可
                print(f"      [SKIP] 字段 '{fname}' 已存在")
                skipped += 1
                continue
            try:
                lark.field_create(app_token, table_id, field)
                print(f"      [OK]   字段 '{fname}' ({field['type']}) 已建")
                added += 1
            except lark.LarkError as e:
                print(f"      [FAIL] 字段 '{fname}': {e}")
                failed += 1
        print(f"      汇总: 新增 {added} / 跳过 {skipped} / 失败 {failed}")
        if failed:
            raise RuntimeError("部分字段创建失败,中止")
    else:
        print("[3/5] 建表 '提醒事项' + 8 字段 ...", flush=True)
        table_data = lark.table_create(app_token, "提醒事项", fields)
        table = table_data.get("table") or table_data
        table_id = table.get("table_id") or table_data.get("table_id")
        if not table_id:
            raise RuntimeError(
                f"未拿到 table_id: {json.dumps(table_data, ensure_ascii=False)}"
            )
        print(f"      table_id  = {table_id}")

    # ---- 3. 视图 ----
    print("[4/5] 建视图 '今日待办' ...", flush=True)
    view_id = None
    try:
        view_data = lark.view_create(app_token, table_id, {
            "name": "今日待办",
            "type": "grid",
        })
        # 飞书 v3: data.view.id;兼容多种命名
        view = view_data.get("view") or view_data
        view_id = (
            view.get("id")
            or view.get("view_id")
            or view_data.get("view_id")
        )
        print(f"      view_id   = {view_id}")
    except lark.LarkError as e:
        print(f"      [WARN] view 建失败,可手动加: {e}")

    # ---- 4. 写配置 ----
    print(f"[5/5] 写 {CONFIG_PATH} ...", flush=True)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    config = {
        "app_token": app_token,
        "table_id": table_id,
        "view_id": view_id,
        "my_open_id": open_id,
        "my_name": name,
        "base_url": base_url,
        "lark_cli": lark.LARK_CLI,
        "created_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print()
    print("=" * 50)
    print("  ✅ 提醒中心创建成功!")
    print("=" * 50)
    print(f"  Bitable:  {base_url}")
    print(f"  config:   {CONFIG_PATH}")
    print()
    print("  下一步:")
    print("    1. 在飞书 App 打开上面的 URL,确认表格")
    print("    2. 跑端到端测试: python scripts/test_e2e.py")
    print("    3. 注册 Windows 计划任务: scripts\\02_install_task.ps1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
