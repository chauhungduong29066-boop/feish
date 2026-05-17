# -*- coding: utf-8 -*-
"""飞书 docx 黄色高亮助手 — 基于 lark-cli v2 docs +update + XML 通道.

发现 (2026-05-17 探针验证):
- Lark docx v2 API 接受 `<span text-color="yellow" background-color="yellow">text</span>`
- 颜色名 (yellow/red/green/etc.) 自动转 RGB (例: yellow → rgb(255,233,40))
- 可嵌套 <b>/<em>/<code> 等 inline tag
- 不识别: ==text== / <mark> / style="background:..."

用法:
  # 在 markdown 里标 HL 占位:
  这段话有 <!--HL:yellow-->外脑</--> 这个关键概念。

  # 跑 transform_md_to_xml() 把 <!--HL:yellow-->word</--> 转 <span background-color="yellow">word</span>
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Literal

from lib.lark import LARK_CLI, LarkError  # type: ignore[import-not-found]

logger = logging.getLogger(__name__)

ColorMode = Literal["text", "background", "both"]

# 占位符正则: <!--HL:color-->word</-->
HL_RE = re.compile(r"<!--HL:(\w+)-->(.*?)</-->", re.DOTALL)


def transform_md_to_xml(md: str, *, default_mode: ColorMode = "background") -> str:
    """把 markdown 里的 <!--HL:color-->word</--> 标签转成 Lark XML span.

    Args:
        md: 含 HL 占位的 markdown
        default_mode: 默认上色方式 (background = 黄底, text = 黄字, both = 双重)

    Returns:
        Lark XML 兼容字符串 (内联 span 已替换)。其他 markdown 由 lark-cli 自己解析。
    """
    def _replace(m: re.Match[str]) -> str:
        color = m.group(1)
        text = m.group(2)
        if default_mode == "background":
            return f'<span background-color="{color}">{text}</span>'
        if default_mode == "text":
            return f'<span text-color="{color}">{text}</span>'
        return f'<span text-color="{color}" background-color="{color}">{text}</span>'

    return HL_RE.sub(_replace, md)


def append_highlighted_paragraph(
    doc_id: str,
    text_with_hl_tags: str,
    *,
    mode: ColorMode = "background",
    as_user: bool = True,
) -> dict:
    """在 docx 末尾追加一段含黄色高亮的段落.

    Args:
        doc_id: docx 的 document_id
        text_with_hl_tags: 含 `<!--HL:yellow-->word</-->` 占位的文本 (会自动转 XML)
        mode: 上色方式 (background=黄底 / text=黄字 / both)
        as_user: 用户身份调用 (默认 True)

    Returns:
        lark-cli 响应 dict (含 revision_id)

    Raises:
        LarkError: 调用失败
    """
    xml_inline = transform_md_to_xml(text_with_hl_tags, default_mode=mode)
    xml_block = f"<p>{xml_inline}</p>"

    args = [
        LARK_CLI,
        "docs", "+update",
        "--api-version", "v2",
        "--doc", doc_id,
        "--command", "append",
        "--doc-format", "xml",
        "--content", xml_block,
    ]
    if as_user:
        args += ["--as", "user"]

    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)  # 2026-05-17: 用户 env 漏指空路径会触发 lark-cli hermes 报错

    proc = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=60,
    )
    raw = (proc.stdout or "").strip()
    brace = raw.find("{")
    if brace == -1:
        raise LarkError(f"append_highlighted: 无 JSON 输出 (rc={proc.returncode}); stderr={(proc.stderr or '')[:300]}")
    data = json.loads(raw[brace:])
    if not data.get("ok"):
        msg = (data.get("error") or {}).get("message", "unknown")
        raise LarkError(f"append_highlighted 失败: {msg}")
    return data.get("data", {})


def push_markdown_with_highlights(
    doc_id: str,
    md_with_hl: str,
    *,
    mode: ColorMode = "background",
    as_user: bool = True,
) -> dict:
    """把整份 markdown (含 HL 占位) push 进 docx (append 模式).

    简化版: 整份 md 一次性 append, 让 lark-cli 自己解析 heading/list 结构,
    我们只负责把 <!--HL:--> 占位转成 <span> 标签。
    """
    xml = transform_md_to_xml(md_with_hl, default_mode=mode)
    # 整段 md+xml 直接送 lark-cli, 它会按 xml 解析 (v2)
    args = [
        LARK_CLI,
        "docs", "+update",
        "--api-version", "v2",
        "--doc", doc_id,
        "--command", "append",
        "--doc-format", "xml",
        "--content", xml,
    ]
    if as_user:
        args += ["--as", "user"]

    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)  # 2026-05-17: 用户 env 漏指空路径会触发 lark-cli hermes 报错

    proc = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )
    raw = (proc.stdout or "").strip()
    brace = raw.find("{")
    if brace == -1:
        raise LarkError(f"push: 无 JSON 输出 (rc={proc.returncode}); stderr={(proc.stderr or '')[:300]}")
    data = json.loads(raw[brace:])
    if not data.get("ok"):
        msg = (data.get("error") or {}).get("message", "unknown")
        raise LarkError(f"push 失败: {msg}")
    return data.get("data", {})


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.stdout.write("Usage: python highlight_docx.py <doc_id> [<md_file>]\n")
        sys.exit(1)
    doc_id = sys.argv[1]
    if len(sys.argv) >= 3:
        md_path = Path(sys.argv[2])
        md_text = md_path.read_text(encoding="utf-8")
    else:
        md_text = "测试段落, 含 <!--HL:yellow-->黄色高亮</--> 和普通文字。"
    res = push_markdown_with_highlights(doc_id, md_text)
    sys.stdout.write(f"[ok] revision={res.get('document', {}).get('revision_id')}\n")
