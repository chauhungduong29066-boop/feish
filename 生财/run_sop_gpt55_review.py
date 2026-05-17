# -*- coding: utf-8 -*-
"""一次性脚本: 调 GPT-5.5 (xhigh) 审查 sop_filled.md 的内容质量.

直接用 stream_client.call_stream, 不走 review_academic 模板
(那个是给统计报告打分用的, 不适合 SOP 内容审查).
"""
from __future__ import annotations

import sys
from pathlib import Path

# 把 skill scripts 加进 path
SKILL = Path(r"D:/AI_/openai-proxy-temp.skill")
sys.path.insert(0, str(SKILL / "scripts"))

from stream_client import call_stream, load_api_config  # noqa: E402

SOP = Path(r"D:/feishu/生财/sop_filled.md")
OUT = Path(r"D:/feishu/生财/sop_filled.gpt55_review.md")

sop_text = SOP.read_text(encoding="utf-8")

SYSTEM = (
    "你是一位严格的中文内容审查员, 专长 SOP / 教程文档质量审核。"
    "用中文输出。不放水, 找到问题就直说。"
    "评分 + 分类建议 (CRITICAL / HIGH / MEDIUM / LOW)。"
)

USER = f"""下面是一份从中文讲座 (生财有术"高手领航二"主讲三金, 主题: 从零搭建 AI 知识库) 提炼的 SOP 草稿, 共 1h50min 讲座素材。

请你回答 4 个独立问题, 每个问题给出明确判断 + 具体证据 (引文/章节号/原文片段)。

问题 1: 第 3 章"工具选型与对比"的横评表有没有事实性错误? 例如 NotebookLM 源数上限、Claude Projects 上下文窗口、ChatGPT Custom GPT 训练 opt-out、Obsidian 数据所有权这些点。

问题 2: 文档区分"讲师原话"和"行业 best practice 补充"两类内容。这种混用的边界是否清楚? 有没有把行业内容伪装成讲师观点 (即讲师其实没说过却被写成讲师立场)?

问题 3: 章节之间论点是否前后一致? 例如第 1 章定位 vs 第 4 章实操 vs 第 6 章进阶, 有没有自相矛盾或断点?

问题 4: 一位非工程师读者按这份 SOP 照做, 哪 1-2 个步骤最容易卡壳?

最后: 给整份 SOP 一个 1-10 综合评分 + 建议 (CRITICAL/HIGH/MEDIUM/LOW 分类)。

---

SOP 全文:

{sop_text}
"""

cfg = load_api_config()
payload = {
    "model": cfg["model"],
    "stream": True,
    "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": USER},
    ],
}
if cfg.get("reasoning_effort"):
    payload["reasoning_effort"] = cfg["reasoning_effort"]

result = call_stream(
    payload,
    cfg["api_key"],
    OUT,
    base_url=cfg["base_url"],
    timeout_sec=900,
    verbose=True,
)

sys.stdout.write(
    f"[ok] endpoint={cfg['name']} chars={result['chars']} "
    f"duration={result['duration']:.1f}s out={result['out_path']}\n"
)
