"""一次性脚本: 把 sop_filled.md 推送到飞书 docx, 返回新文档 URL。

设计取舍
========
1. sop_filled.md ~25KB / ~480 行, 一次性 append_markdown 走 stdin 应该够 — 但
   lark-cli 单次 `docs +update` 内部要把整段 markdown 解析成 N 个 block 再推,
   block 数过多 (200+) 容易超时。所以按 h2 (`## ...`) 切片, 每个 chunk 独立写入,
   失败可定位是哪一段挂的。
2. 创建 docx 时不带 initial_markdown — 走最小路径 (空换行) 拿到 doc_id, 再用
   append_markdown 串起整篇。这样和 lark_docx_writer._smoke_test 的写法一致,
   避免单次大 payload。
3. 标题用 SOP 命名规约: '从零搭建 AI 知识库让 AI 替你工作 — 高手领航二 SOP'
4. 仅创建一个最终 docx, 失败不重试 (按用户约束: 崩了别 retry 浪费 token)。

运行方式 (cwd 任意):
    python D:/feishu/scripts/push_sop.py
"""
from __future__ import annotations

import logging
import re
import sys
from pathlib import Path
from typing import Iterator

# 让 lib.* 可 import
sys.path.insert(0, str(Path(__file__).parent))

from lib.lark import LarkError  # noqa: E402
from lib.lark_docx_writer import append_markdown, create_docx  # noqa: E402

logger = logging.getLogger(__name__)

SOP_PATH = Path(r"D:\feishu\生财\sop_filled.md")
DOC_TITLE = "从零搭建 AI 知识库让 AI 替你工作 — 高手领航二 SOP"


def split_by_h2(markdown: str) -> Iterator[str]:
    """按 h2 (`## ...`) 分段产出 chunk。

    第一段 (h1 + 引言 + 0. 速览) 作为开头 chunk; 后续每个 `## n. xxx` 标题
    起一个新 chunk。这样 lark-cli 单次只处理一个章节, block 数控可控。

    Yields:
        每个 chunk 都是一个完整 markdown 片段 (含末尾换行)
    """
    # split 后第一段是 h1 之前/之后到第一个 h2 前的内容; 之后每段都以 `## ` 开头
    # 用 lookahead 保留分隔符
    parts = re.split(r"(?m)(?=^## )", markdown)
    for part in parts:
        chunk = part.strip("\n")
        if chunk:
            yield chunk + "\n"


def main() -> tuple[str, str]:
    """主流程: 读 md → 创建 docx → 分章节追加 → 返回 (doc_id, url)。"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if not SOP_PATH.exists():
        raise FileNotFoundError(f"SOP markdown 不存在: {SOP_PATH}")

    markdown = SOP_PATH.read_text(encoding="utf-8")
    logger.info("SOP 读取成功: %d 字符 / %d 行", len(markdown), markdown.count("\n") + 1)

    chunks = list(split_by_h2(markdown))
    logger.info("按 h2 切片: %d 段", len(chunks))

    doc_id, url = create_docx(DOC_TITLE)
    logger.info("docx 已创建: id=%s url=%s", doc_id, url)

    for i, chunk in enumerate(chunks, 1):
        head = chunk.split("\n", 1)[0][:50]
        logger.info("[%d/%d] 写入 chunk: %s ...", i, len(chunks), head)
        append_markdown(doc_id, chunk)

    return doc_id, url


if __name__ == "__main__":
    try:
        doc_id, url = main()
        # __main__ 出口允许 print, 方便 main agent 抓 URL
        print(f"\n=== SOP 推送完成 ===\nDOC_ID: {doc_id}\nURL:    {url}\n")
    except (LarkError, FileNotFoundError) as exc:
        print(f"\n=== SOP 推送失败 ===\n{exc}\n")
        sys.exit(1)
