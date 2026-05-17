# -*- coding: utf-8 -*-
"""Phase C: SOP docx 视觉强化 — 插入流程图 + 关键术语高亮.

操作目标 docx: VedndkpBxoWsGzxdHgbcB6eDnth (已存在的 sop_filled docx)

Step 1: 5 张流程图 append 到 docx 末尾 (lark-cli +media-insert)
Step 2: 15 个关键术语逐个 str_replace 上"叁斤 4 色"黄底红字
Step 3: fetch 验证 + 写盘报告

约束:
- 每个术语只跑一次 str_replace (避免 span 嵌套)
- 未匹配 = warning, 不算错
- env 必须 pop HERMES_HOME (用户系统 HERMES_HOME 指向不存在路径)
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# 让 lib.* 可 import
sys.path.insert(0, str(Path(__file__).parent))

from lib.lark import LARK_CLI, LarkError  # noqa: E402
from lib.lark_docx_writer import add_image  # noqa: E402

logger = logging.getLogger(__name__)

DOC_ID = "VedndkpBxoWsGzxdHgbcB6eDnth"
DOC_URL = f"https://www.feishu.cn/docx/{DOC_ID}"

IMAGES: list[tuple[str, str]] = [
    (r"D:\feishu\生财\images\flow_brain_architecture.png", "图: 第二大脑三层架构"),
    (r"D:\feishu\生财\images\flow_rag_pipeline.png",       "图: RAG 检索流"),
    (r"D:\feishu\生财\images\flow_knowledge_scope.png",     "图: 知识范围作用域"),
    (r"D:\feishu\生财\images\flow_sop_workflow.png",        "图: SOP 沉淀闭环"),
    (r"D:\feishu\生财\images\flow_tool_stack.png",          "图: 三件套选型"),
]

# 关键术语清单 (15 个, 按用户优先级排序)
TERMS: list[str] = [
    "外脑",
    "第二大脑",
    "知识囤积",
    "积累能力",
    "五五开",
    "抓大放小",
    "听不懂就不听",
    "知识库是给 AI 看的, 不是给我看的",
    "预制菜",
    "Skill",
    "学霸笔记",
    "投入产出比",
    "知识不是收集而是调用",
    "信息不对等",
    "知识范围",
]

# 叁斤 4 色 (黄底红字)
HIGHLIGHT_TEMPLATE = (
    '<span text-color="rgb(216,57,49)" '
    'background-color="rgba(255,246,122,0.8)">{term}</span>'
)


def _build_env() -> dict[str, str]:
    """构造 lark-cli 调用环境: 禁代理, pop HERMES_HOME."""
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = "1"
    env.pop("HERMES_HOME", None)
    return env


def _parse_cli_json(proc: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """从 lark-cli 输出抽 JSON (stdout 优先, stderr fallback)."""
    out = proc.stdout or ""
    brace = out.find("{")
    if brace == -1:
        err = proc.stderr or ""
        brace = err.find("{")
        if brace == -1:
            raise LarkError(
                f"lark-cli 无 JSON 输出 (rc={proc.returncode}); "
                f"stdout={out[:300]!r} stderr={err[:300]!r}"
            )
        raw = err[brace:]
    else:
        raw = out[brace:]
    return json.loads(raw)


def fetch_doc_info(doc_id: str) -> dict[str, Any]:
    """fetch docx, 返回 {'title', 'markdown_length', 'total_length', 'revision_id'}."""
    proc = subprocess.run(
        [LARK_CLI, "docs", "+fetch", "--doc", doc_id, "--as", "user"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_build_env(),
        timeout=60,
    )
    data = _parse_cli_json(proc)
    if not data.get("ok"):
        raise LarkError(f"fetch 失败: {data.get('error', {}).get('message', 'unknown')}")
    d = data["data"]
    md = d.get("markdown") or ""
    return {
        "title": d.get("title", ""),
        "markdown_length": len(md),
        "total_length": d.get("total_length", 0),
        "markdown": md,
    }


def replace_term(
    doc_id: str, term: str, *, dry_run: bool = False
) -> tuple[bool, str]:
    """对单个术语执行 str_replace, 包裹黄底红字 span.

    Returns:
        (success, message). success=False 包含 "未匹配"/"失败"/"已染色" 三种.
    """
    content = HIGHLIGHT_TEMPLATE.format(term=term)
    if dry_run:
        return True, f"DRY: {term!r} → {content!r}"

    proc = subprocess.run(
        [
            LARK_CLI,
            "docs", "+update",
            "--api-version", "v2",
            "--doc", doc_id,
            "--command", "str_replace",
            "--pattern", term,
            "--content", content,
            "--doc-format", "xml",
            "--as", "user",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_build_env(),
        timeout=60,
    )
    try:
        data = _parse_cli_json(proc)
    except LarkError as exc:
        return False, f"JSON 解析失败: {exc}"

    if data.get("ok"):
        d = data.get("data", {})
        warnings = d.get("warnings", []) or []
        rev = d.get("document", {}).get("revision_id", "?")
        warn_text = " | ".join(str(w) for w in warnings)
        # 飞书业务码 1011 = "Instruction produced no document changes" → 术语在 docx 中不存在
        # 也兜底 not found / no match 等文案变体
        no_change = warnings and any(
            kw in warn_text.lower()
            for kw in (
                "degrade_code=1011",
                "no document changes",
                "not found",
                "no match",
                "not match",
                "未匹配",
            )
        )
        if no_change:
            return False, "未匹配 (docx 中无该术语)"
        return True, f"rev={rev} warnings={warn_text or 'none'}"

    err = data.get("error", {}) or {}
    msg = err.get("message", "unknown")
    # 区分"未匹配"业务错误 vs 真正失败
    if "not found" in msg.lower() or "no match" in msg.lower() or "未找到" in msg:
        return False, f"未匹配 ({msg})"
    return False, f"失败 ({msg})"


def insert_all_images(doc_id: str) -> list[tuple[str, str, str | None]]:
    """逐张插入图片. Returns: list of (path, caption, block_id_or_error)."""
    results: list[tuple[str, str, str | None]] = []
    for path, caption in IMAGES:
        name = path.rsplit(chr(92), 1)[-1]
        try:
            block_id = add_image(doc_id, path, caption=caption)
            logger.info("[img] %s → %s", name, block_id)
            results.append((path, caption, block_id))
        except LarkError as exc:
            logger.error("[img] %s 失败: %s", name, exc)
            results.append((path, caption, f"ERROR: {exc}"))
    return results


def highlight_all_terms(doc_id: str) -> list[tuple[str, bool, str]]:
    """逐个术语 str_replace. Returns: list of (term, success, message)."""
    results: list[tuple[str, bool, str]] = []
    for term in TERMS:
        ok, msg = replace_term(doc_id, term)
        status = "✅" if ok else "❌"
        logger.info("[hl] %s %s — %s", status, term, msg)
        results.append((term, ok, msg))
    return results


def write_report(
    img_results: list[tuple[str, str, str | None]],
    hl_results: list[tuple[str, bool, str]],
    final_info: dict[str, Any],
    initial_md_len: int,
    report_path: Path,
) -> None:
    """落盘 markdown 报告."""
    lines: list[str] = []
    lines.append("# Phase C: SOP docx 视觉强化报告")
    lines.append("")
    lines.append(f"- 目标 docx: `{DOC_ID}`")
    lines.append(f"- URL: {DOC_URL}")
    lines.append(f"- 标题: {final_info['title']}")
    lines.append("")
    lines.append("## 1. 流程图插入 (5 张)")
    lines.append("")
    lines.append("| 文件 | 说明 | block_id |")
    lines.append("|------|------|----------|")
    for path, caption, bid in img_results:
        name = Path(path).name
        status = bid if bid and not str(bid).startswith("ERROR") else f"❌ {bid}"
        lines.append(f"| {name} | {caption} | {status} |")
    lines.append("")
    img_ok = sum(1 for _, _, b in img_results if b and not str(b).startswith("ERROR"))
    lines.append(f"**图片成功**: {img_ok} / {len(img_results)}")
    lines.append("")
    lines.append("## 2. 关键术语高亮 (15 个)")
    lines.append("")
    lines.append("| 术语 | 结果 | 详情 |")
    lines.append("|------|------|------|")
    for term, ok, msg in hl_results:
        flag = "✅" if ok else "❌"
        lines.append(f"| {term} | {flag} | {msg} |")
    lines.append("")
    hl_ok = sum(1 for _, ok, _ in hl_results if ok)
    lines.append(f"**高亮成功**: {hl_ok} / {len(hl_results)}")
    lines.append("")
    lines.append("## 3. docx 状态")
    lines.append("")
    lines.append(f"- 初始 markdown 字符数: {initial_md_len}")
    lines.append(f"- 最终 markdown 字符数: {final_info['markdown_length']}")
    lines.append(f"- total_length (含格式): {final_info['total_length']}")
    diff = final_info["markdown_length"] - initial_md_len
    lines.append(f"- 增量: {diff:+d} 字符 (含 span 标签 + 图片占位)")
    lines.append("")
    lines.append("## 4. 备注")
    lines.append("")
    lines.append("- 图片走 lark-cli +media-insert append 到末尾, 无章节级精确定位 (已知限制).")
    lines.append("- 每个术语只跑一次 str_replace, 避免 span 嵌套.")
    lines.append("- 未匹配术语 = 该术语在文档中不存在, 不算错误.")
    lines.append(f"- 生成时间 (UTC 描述): 2026-05-17")
    lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("报告已落盘: %s", report_path)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    logger.info("=== Phase C 开始 ===")
    logger.info("目标 docx: %s", DOC_ID)

    # 0. 前置 fetch — 记录初始 markdown 字符数
    initial = fetch_doc_info(DOC_ID)
    logger.info(
        "初始 docx: title=%r, markdown_len=%d, total_len=%d",
        initial["title"], initial["markdown_length"], initial["total_length"]
    )
    initial_md_len = initial["markdown_length"]

    # 1. 插入 5 张图片
    logger.info("--- Step 1: 插入 5 张流程图 ---")
    img_results = insert_all_images(DOC_ID)

    # 2. 高亮 15 个术语
    logger.info("--- Step 2: 高亮 15 个关键术语 ---")
    hl_results = highlight_all_terms(DOC_ID)

    # 3. 末端 fetch + 落盘报告
    logger.info("--- Step 3: 后置 fetch + 落盘报告 ---")
    final = fetch_doc_info(DOC_ID)
    logger.info(
        "最终 docx: markdown_len=%d (diff=%+d)",
        final["markdown_length"], final["markdown_length"] - initial_md_len
    )

    report_path = Path(r"D:\feishu\生财\screenshots\phase_c_report.md")
    write_report(img_results, hl_results, final, initial_md_len, report_path)

    # 汇总打印 (给 main agent 抓)
    img_ok = sum(1 for _, _, b in img_results if b and not str(b).startswith("ERROR"))
    hl_ok = sum(1 for _, ok, _ in hl_results if ok)

    print()
    print("=== Phase C: SOP docx 视觉强化完成 ===")
    print()
    print("图片插入:")
    for path, _caption, bid in img_results:
        name = Path(path).name
        flag = "✅" if (bid and not str(bid).startswith("ERROR")) else "❌"
        print(f"- {name}  block_id={bid}  {flag}")
    print()
    print("高亮上色 (15 个术语):")
    for term, ok, msg in hl_results:
        flag = "✅" if ok else "❌"
        print(f"- {term}  {flag}  {msg}")
    print(f"- 总计成功: {hl_ok} / {len(hl_results)}")
    print()
    print(
        f"最终 docx markdown 字符数: {final['markdown_length']} "
        f"(vs 初始 {initial_md_len}, diff {final['markdown_length'] - initial_md_len:+d})"
    )
    print(f"URL: {DOC_URL}")
    print(f"报告: {report_path}")
    print(f"图片成功: {img_ok}/{len(img_results)} | 高亮成功: {hl_ok}/{len(hl_results)}")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LarkError as exc:
        logger.error("Phase C 致命错误: %s", exc)
        print(f"\n=== Phase C 失败 ===\n{exc}\n")
        sys.exit(1)
