# -*- coding: utf-8 -*-
"""Phase 0 sample push: 把 03_知识库三层结构.md 推到 [TEST] wiki 节点
+ 嵌入 flow_brain_architecture.png + 加 3 处黄色高亮.

步骤:
1. 读 markdown, strip HL 占位 (只留词, 不留 <!--HL:--> 标签)
2. 用 lark_docx_writer.append_markdown 推 markdown 到 docx YoP3dji46ontDzxhUvRcqxSYnbI
3. 用 lark_docx_writer.add_image 在 docx 末尾插入 flow_brain_architecture.png
4. 用 lark-cli docs +update v2 str_replace 把 3 个关键术语包成 <span> 高亮

Phase 0 验收: 用户能在 [TEST] wiki 空间看到这个节点, 内含正文+图片+黄色高亮.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"D:\feishu\scripts")
from lib.lark import LARK_CLI, LarkError  # noqa: E402
from lib.lark_docx_writer import append_markdown, add_image  # noqa: E402

DOC_ID = "YoP3dji46ontDzxhUvRcqxSYnbI"  # [TEST] 空间下的 docx
MD_PATH = Path(r"D:\feishu\生财\wiki_nodes\03_知识库三层结构.md")
IMG_PATH = Path(r"D:\feishu\生财\images\flow_brain_architecture.png")
WIKI_URL = "https://www.feishu.cn/wiki/QelvwqKXriudWtkaecxcOxdxn1d"

# Phase 0 选 3 个最有代表性的术语高亮
HIGHLIGHT_TERMS = ["外脑", "知识囤积", "知识库是给 AI 看的, 不是给我看的"]


def strip_hl_tags(md: str) -> str:
    """把 <!--HL:color-->word</--> 替换为 word (清除标签留下纯文字)."""
    return re.sub(r"<!--HL:\w+-->(.*?)</-->", r"\1", md, flags=re.DOTALL)


def strip_frontmatter(md: str) -> str:
    """去 YAML frontmatter (--- ... ---), 保留正文."""
    if md.startswith("---"):
        end = md.find("\n---", 3)
        if end > 0:
            return md[end + 4:].lstrip("\n")
    return md


def run_lark(args: list[str], *, timeout: int = 60) -> str:
    """跑 lark-cli, 返回 stdout (UTF-8)."""
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)  # 2026-05-17: 防 lark-cli hermes context 报错
    proc = subprocess.run(
        [LARK_CLI, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise LarkError(f"lark-cli failed [{args[0]} {args[1] if len(args) > 1 else ''}]: rc={proc.returncode}, stderr={proc.stderr[:300]}")
    return proc.stdout or ""


def highlight_term_in_docx(doc_id: str, term: str) -> None:
    """用 v2 str_replace 把 term 包成黄色高亮 span."""
    xml_replacement = f'<span text-color="yellow" background-color="yellow">{term}</span>'
    out = run_lark([
        "docs", "+update",
        "--api-version", "v2",
        "--doc", doc_id,
        "--command", "str_replace",
        "--pattern", term,
        "--content", xml_replacement,
        "--doc-format", "xml",
        "--as", "user",
    ])
    if '"ok": false' in out:
        # 容忍单个高亮失败 (例如 term 在文档里没出现), 不阻断整体
        sys.stdout.write(f"[warn] highlight '{term[:20]}...' failed (term may not match): {out[:300]}\n")
    else:
        sys.stdout.write(f"[ok] highlighted '{term[:30]}...'\n")


def main() -> int:
    sys.stdout.write(f"[start] doc_id={DOC_ID}\n")
    sys.stdout.write(f"  wiki URL: {WIKI_URL}\n")

    # 1. 读 markdown 并清洗
    raw = MD_PATH.read_text(encoding="utf-8")
    body = strip_frontmatter(raw)
    body = strip_hl_tags(body)
    sys.stdout.write(f"[step 1] markdown cleaned: {len(body)} chars\n")

    # 2. 推 markdown (走 lark_docx_writer.append_markdown, v1 markdown 通道)
    append_markdown(DOC_ID, body)
    sys.stdout.write("[step 2] markdown appended ✅\n")

    # 3. 插入图片 (走 add_image, 内部 +media-insert)
    add_image(DOC_ID, str(IMG_PATH), caption="图 1: 第二大脑三层架构 (信息输入 → 知识库 → AI 调用)")
    sys.stdout.write("[step 3] image inserted ✅\n")

    # 4. 高亮 3 个关键术语
    for term in HIGHLIGHT_TERMS:
        highlight_term_in_docx(DOC_ID, term)
    sys.stdout.write("[step 4] highlights applied ✅\n")

    sys.stdout.write(f"\n[done] Phase 0 sample pushed.\n")
    sys.stdout.write(f"open: {WIKI_URL}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
