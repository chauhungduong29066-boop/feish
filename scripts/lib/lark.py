"""lark-cli 调用封装。

为什么单独抽出来:
- 隐藏 lark-cli.cmd 的绝对路径与代理告警
- 统一 JSON 解析、错误抛出、stderr 处理
- 给调度器和 bootstrap 共用,避免重复
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# Windows 控制台默认 GBK,中文 print 会乱码。统一切 UTF-8。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

LARK_CLI = r"C:\Users\Administrator\AppData\Roaming\npm\lark-cli.cmd"


class LarkError(RuntimeError):
    """lark-cli 调用失败。"""


def _run(args: list[str], *, timeout: int = 30) -> dict[str, Any]:
    """执行 lark-cli + 参数,返回解析后的 JSON dict。

    设计要点:
    - 用 list 形式传 argv,不走 shell,避免 Windows cmd 引号截断
    - encoding=utf-8,errors=replace 避免代理告警字节冲突
    - stderr 抓但不直接抛,因为 lark-cli 把 [WARN] 写到 stderr 但实际上 ok
    """
    env = os.environ.copy()
    # 关代理告警,让飞书 OpenAPI 直连;如果你的网络必须走代理,改回 1
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    # 2026-05-17: 用户系统的 HERMES_HOME=E:\Hermes 指向不存在路径, 误触发
    # lark-cli "hermes context detected but not bound" 分支. unset 让 lark-cli
    # 走非-hermes 通用模式.
    env.pop("HERMES_HOME", None)

    proc = subprocess.run(
        [LARK_CLI, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
    )
    # lark-cli 在失败时把 JSON 错误写到 stderr;成功时 stdout。同时 stderr 还可能
    # 含 [WARN] 行(代理告警)。先 stdout,再 fallback stderr 的最后一段 JSON。
    raw = (proc.stdout or "").strip()
    if not raw or not raw.startswith("{"):
        # 从 stderr 抽 JSON。stderr 格式:[WARN] 行(可能多行)\n\n{...JSON...}
        # 找第一个 '{' 即可,WARN 行不含大括号。
        err = (proc.stderr or "").strip()
        brace = err.find("{")
        if brace != -1:
            raw = err[brace:]
        else:
            raise LarkError(
                f"lark-cli 无 JSON 输出 (rc={proc.returncode}); stderr={err[:600]}"
            )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise LarkError(
            f"lark-cli 输出非 JSON: {raw[:500]}"
        ) from e

    if not data.get("ok", False):
        msg = data.get("error", {}).get("message", "unknown")
        hint = data.get("error", {}).get("hint", "")
        raise LarkError(
            f"lark-cli 调用失败 [{' '.join(args[:3])}]: {msg}. hint: {hint}"
        )
    return data


def get_self_user() -> dict[str, Any]:
    """拿当前登录用户信息。"""
    return _run(["contact", "+get-user"])["data"]["user"]


def base_create(name: str, *, time_zone: str = "Asia/Shanghai") -> dict[str, Any]:
    return _run(["base", "+base-create", "--name", name, "--time-zone", time_zone])["data"]


def table_create(
    base_token: str,
    table_name: str,
    fields: list[dict[str, Any]],
    *,
    view: dict[str, Any] | list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    args = [
        "base", "+table-create",
        "--base-token", base_token,
        "--name", table_name,
        "--fields", json.dumps(fields, ensure_ascii=False),
    ]
    if view is not None:
        args += ["--view", json.dumps(view, ensure_ascii=False)]
    return _run(args)["data"]


def field_create(
    base_token: str, table_id: str, field_obj: dict[str, Any]
) -> dict[str, Any]:
    """单字段创建。失败抛 LarkError(包括字段已存在)。"""
    return _run([
        "base", "+field-create",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(field_obj, ensure_ascii=False),
    ])["data"]


def field_list(base_token: str, table_id: str) -> list[dict[str, Any]]:
    """列出表内所有字段(单页 100 条够用)。"""
    res = _run([
        "base", "+field-list",
        "--base-token", base_token,
        "--table-id", table_id,
        "--limit", "100",
    ])
    d = res["data"]
    return d.get("items") or d.get("fields") or []


def view_create(
    base_token: str, table_id: str, view_obj: dict[str, Any]
) -> dict[str, Any]:
    return _run([
        "base", "+view-create",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(view_obj, ensure_ascii=False),
    ])["data"]


def record_list(
    base_token: str,
    table_id: str,
    *,
    view_id: str | None = None,
    limit: int = 200,
    fields: list[str] | None = None,
) -> list[dict[str, Any]]:
    """列出表内记录,返回行字典列表。

    每条形如:
        {"record_id": "rec...", "fields": {"事项名称": "...", "提醒时间": "...", ...}}

    飞书 +record-list --format json 返回列存储 ({data.data: [[...]], data.fields: [...],
    data.record_id_list: [...]}),这里转成更易用的行字典。
    """
    args = [
        "base", "+record-list",
        "--base-token", base_token,
        "--table-id", table_id,
        "--limit", str(limit),
        "--format", "json",
    ]
    if view_id:
        args += ["--view-id", view_id]
    if fields:
        for f in fields:
            args += ["--field-id", f]
    res = _run(args, timeout=60)
    d = res["data"]
    rows = d.get("data") or []
    field_names = d.get("fields") or []
    record_ids = d.get("record_id_list") or []
    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        rec_fields = {}
        for j, name in enumerate(field_names):
            if j < len(row):
                rec_fields[name] = row[j]
        out.append({
            "record_id": record_ids[i] if i < len(record_ids) else None,
            "fields": rec_fields,
        })
    return out


def cell_to_text(val: Any) -> str:
    """把单元格值规整成易读字符串(用于显示)。

    飞书 select 字段即使 multiple=false 也返回 ['option_name'] 数组,这里
    拆掉数组包装。null 返回空串。
    """
    if val is None:
        return ""
    if isinstance(val, list):
        if not val:
            return ""
        return ", ".join(str(v) for v in val)
    return str(val)


def cell_first(val: Any) -> str:
    """select 单选字段:取数组第一个值;其他类型直接 str。"""
    if val is None:
        return ""
    if isinstance(val, list):
        return str(val[0]) if val else ""
    return str(val)


def record_upsert(
    base_token: str,
    table_id: str,
    fields: dict[str, Any],
    *,
    record_id: str | None = None,
) -> dict[str, Any]:
    """单条 upsert。无 record_id = 新建,有 record_id = 改。"""
    args = [
        "base", "+record-upsert",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(fields, ensure_ascii=False),
    ]
    if record_id:
        args += ["--record-id", record_id]
    return _run(args)["data"]


def record_batch_create(
    base_token: str,
    table_id: str,
    field_names: list[str],
    rows: list[list[Any]],
) -> dict[str, Any]:
    """批量建。rows 是二维数组,列顺序对齐 field_names。"""
    payload = {"fields": field_names, "rows": rows}
    return _run([
        "base", "+record-batch-create",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(payload, ensure_ascii=False),
    ], timeout=60)["data"]


def record_delete(
    base_token: str,
    table_id: str,
    record_ids: list[str],
) -> dict[str, Any]:
    """物理删除记录(不可恢复)。"""
    return _run([
        "base", "+record-delete",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps({"record_id_list": record_ids}, ensure_ascii=False),
        "--yes",
    ])["data"]


def record_batch_update(
    base_token: str,
    table_id: str,
    record_ids: list[str],
    patch: dict[str, Any],
) -> dict[str, Any]:
    """批量改。同一份 patch 应用到所有 record_ids。"""
    payload = {"record_id_list": record_ids, "patch": patch}
    return _run([
        "base", "+record-batch-update",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(payload, ensure_ascii=False),
    ])["data"]


def im_send_text(open_id: str, text: str) -> dict[str, Any]:
    """给某个 open_id 发纯文本私聊。"""
    return _run([
        "im", "+messages-send",
        "--user-id", open_id,
        "--text", text,
    ])["data"]


def im_send_markdown(open_id: str, md: str) -> dict[str, Any]:
    """给某个 open_id 发 markdown 私聊(自动包成 post 格式)。"""
    return _run([
        "im", "+messages-send",
        "--user-id", open_id,
        "--markdown", md,
    ])["data"]


def im_send_card(open_id: str, card: dict[str, Any]) -> dict[str, Any]:
    """给某个 open_id 发飞书 interactive 卡片。"""
    return _run([
        "im", "+messages-send",
        "--user-id", open_id,
        "--msg-type", "interactive",
        "--content", json.dumps(card, ensure_ascii=False),
    ])["data"]


def load_config(config_path: str | Path = r"D:\feishu\config\base.json") -> dict[str, Any]:
    p = Path(config_path)
    if not p.exists():
        raise FileNotFoundError(f"配置不存在: {p}; 先跑 01_bootstrap.py")
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 文档抓取扩展（Phase 5 SOP 提取用）
# ---------------------------------------------------------------------------

import re as _re


def parse_feishu_url(url: str) -> tuple[str, str]:
    """解析飞书 URL，返回 (kind, token)。

    kind:
        "docx"  — 新版飞书文档（/docx/<token>）
        "wiki"  — 飞书 wiki 节点（/wiki/<token>）
        "doc"   — 旧版飞书文档（/docs/<token>）少见，按 docx 处理

    Examples:
        >>> parse_feishu_url("https://xxx.feishu.cn/docx/ABC123")
        ("docx", "ABC123")
        >>> parse_feishu_url("https://xxx.feishu.cn/wiki/XYZ456?from=copylink")
        ("wiki", "XYZ456")
        >>> parse_feishu_url("ABC123")    # raw token
        ("docx", "ABC123")
    """
    url = url.strip()
    # raw token 兜底（25 字符左右的 base62）
    if "/" not in url and "://" not in url:
        return ("docx", url)

    m = _re.search(r"feishu\.cn/(docx|wiki|docs)/([A-Za-z0-9_-]+)", url)
    if not m:
        raise LarkError(f"无法识别飞书 URL: {url}")
    kind, token = m.group(1), m.group(2)
    if kind == "docs":
        kind = "docx"
    return (kind, token)


def docx_raw_content(doc_token_or_url: str, *, as_user: bool = True) -> str:
    """拉取飞书 docx 纯文本内容。

    底层调 `lark-cli docs +fetch --doc <T> --format json`，从 JSON 提取
    `data.content` 并返回。

    Args:
        doc_token_or_url: docx 的 token 或完整 URL（lark-cli 都接受）
        as_user: True 用 user 身份（默认，能读私人/团队文档），False 用 bot

    Returns:
        纯文本内容（已是 string，飞书 docs raw_content API 返回的就是纯文本）

    Raises:
        LarkError: 调用失败 / 权限不足 / 文档不存在
    """
    args = ["docs", "+fetch", "--doc", doc_token_or_url, "--format", "json"]
    if as_user:
        args.extend(["--as", "user"])
    res = _run(args, timeout=60)
    data = res.get("data", {})
    # 飞书 docs +fetch (v1) 返回 data = {"doc_id", "length", "log_id", "markdown",
    # "message", "offset"}, 实际内容在 markdown 字段（已经是带 \n 的纯文本字符串）
    # 老的 raw_content API 返回 {"content": "..."}, 也兼容
    for key in ("markdown", "content"):
        v = data.get(key)
        if isinstance(v, str) and v:
            return v
    # fallback: 整个 data 转 string（调试用）
    return json.dumps(data, ensure_ascii=False, indent=2)


def wiki_node_info(wiki_token: str) -> dict[str, Any]:
    """根据 wiki node token 反查节点信息，拿到关联的 obj_token / obj_type。

    底层调 `lark-cli api GET /open-apis/wiki/v2/spaces/get_node`。

    Returns:
        节点 info dict，含 obj_token / obj_type / node_type / title / space_id 等
    """
    res = _run([
        "api", "GET", "/open-apis/wiki/v2/spaces/get_node",
        "--params", json.dumps({"token": wiki_token}, ensure_ascii=False),
        "--as", "user",
    ], timeout=30)
    return res.get("data", {}).get("node", {})


def wiki_to_text(wiki_url_or_token: str) -> str:
    """飞书 wiki URL -> 纯文本。

    实测发现 `lark-cli docs +fetch --doc <wiki_url>` 能直接处理 wiki URL（自动
    通过 wiki 节点信息转到 docx raw_content），所以这里直接转发给 docx_raw_content
    传完整 URL，而不是先 get_node 再 fetch（那个路径报 unknown error）。

    Args:
        wiki_url_or_token: wiki URL 或裸 token。优先传完整 URL，token 形式只在
            通过其他渠道拿到节点 token 时才用，但 lark-cli 需要完整 URL 才能
            自动识别 wiki 类型，所以裸 token 会被尝试当 docx 处理（可能失败）

    Returns:
        节点对应文档的纯文本内容

    Raises:
        LarkError: 节点不存在 / 类型不支持 / 权限不足
    """
    return docx_raw_content(wiki_url_or_token)


def url_to_text(url_or_token: str) -> str:
    """统一入口：任意飞书 URL（docx 或 wiki）-> 纯文本。

    直接转发到 `docs +fetch --doc <url>`，lark-cli 自动识别 wiki / docx /
    docs（旧版）三种 URL 类型。

    Args:
        url_or_token: 完整 URL（推荐）或 raw docx token

    Returns:
        文档纯文本

    Raises:
        LarkError
    """
    return docx_raw_content(url_or_token)


if __name__ == "__main__":
    # 烟囱测试: python -m lib.lark
    user = get_self_user()
    print(f"open_id = {user['open_id']}  name = {user['name']}")
