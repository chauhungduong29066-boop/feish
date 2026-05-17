#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate 5 isometric flow diagrams via nanshen.store gpt-image-2 (v2).

Overrides PNGs at D:\\feishu\\生财\\images\\
- flow_brain_architecture.png
- flow_rag_pipeline.png
- flow_knowledge_scope.png
- flow_sop_workflow.png
- flow_tool_stack.png

Parallel: 3 workers. Retry: 1 on failure.

Differences vs v1:
- MODEL = "gpt-image-2"
- New API key
- Refreshed five-section style prompt (shared by all 5)
"""
from __future__ import annotations

import base64
import http.client
import json
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# --- Config ---------------------------------------------------------------
def _load_api_key() -> str:
    """从环境变量 NANSHEN_API_KEY 或 openai-proxy-temp.skill/knowledge/.api-config.md 读取 key.

    Why: 不硬编码到源码 (code-reviewer CRITICAL), 避免 git 历史泄露.
    """
    if (k := os.environ.get("NANSHEN_API_KEY")):
        return k
    cfg = Path(r"D:\AI_\openai-proxy-temp.skill\knowledge\.api-config.md")
    if cfg.exists():
        import re
        m = re.search(r"nanshen:\s*\n\s*api_key:\s*(sk-\w+)", cfg.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    raise RuntimeError("API key 未找到: 设环境变量 NANSHEN_API_KEY 或写入 .api-config.md")


API_KEY = _load_api_key()
HOST = "nanshen.store"
ENDPOINT = "/v1/images/generations"
MODEL = "gpt-image-2"
SIZE = "1024x1024"
OUT_DIR = Path(r"D:\feishu\生财\images")
TIMEOUT_S = 180

# --- Style baseline (shared by all 5) — 5-section format ------------------
STYLE_SUFFIX = (
    "\n\n"
    "Style: flat isometric illustration with soft gradients, modern minimalist tech diagram style. "
    "Clean and professional.\n"
    "Color palette: Feishu blue (#3370FF) accent, Shengcai orange (#FFA500) accent, white background, "
    "generous whitespace >=30%.\n"
    "Composition: clean, centered, balanced visual weight. Arrows in blue. Boxes outlined in orange.\n"
    "Typography: Chinese labels in clean sans-serif, large enough to read at thumbnail size.\n"
    "Avoid: photorealistic, 3D rendering, gradient mesh, drop shadow, lens flare, neon, glassmorphism, watercolor.\n"
    "Output: 1024x1024 square PNG."
)

# --- Subjects -------------------------------------------------------------
SUBJECTS: list[tuple[str, str]] = [
    (
        "flow_brain_architecture.png",
        "An isometric tech diagram showing a 'Second Brain' three-layer architecture. "
        "On the LEFT: information input sources (documents, web links, voice notes, screenshots) "
        "flowing rightward with blue arrows. In the CENTER: a knowledge-base block split into "
        "three horizontal layers labeled in Chinese - top '语料层' (corpus layer), middle '索引层' (index layer), "
        "bottom '检索层' (retrieval layer). On the RIGHT: AI assistant icon receiving query results, "
        "labeled 'AI 调用' (AI invocation). Title at top in Chinese: '第二大脑三层架构'.",
    ),
    (
        "flow_rag_pipeline.png",
        "An isometric horizontal 4-step pipeline diagram for a RAG (Retrieval-Augmented Generation) flow. "
        "Step 1 LEFT: a user icon with speech bubble labeled '用户提问' (user question). "
        "Step 2: a vector database cylinder labeled '向量检索' (vector retrieval), connected by blue arrow. "
        "Step 3: a stack of document fragments labeled 'top-k 文档片段' (top-k document chunks). "
        "Step 4 RIGHT: a large language model brain icon assembling output, labeled 'LLM 拼装答案' (LLM assembles answer). "
        "Blue arrows connect each step left-to-right. Title at top: 'RAG 检索流程'.",
    ),
    (
        "flow_knowledge_scope.png",
        "An isometric Venn-style scope diagram. A LARGE circle on the left labeled '全部云文档' "
        "(all cloud documents) overlaps with a SMALLER circle on the right labeled '指定 wiki 空间' "
        "(designated wiki space). The overlapping intersection area is highlighted in orange and labeled "
        "'问答可调用部分' (Q&A-accessible portion). Above the diagram, title in Chinese: "
        "'飞书知识问答 - 知识范围作用域'. Clean, minimal, isometric perspective.",
    ),
    (
        "flow_sop_workflow.png",
        "An isometric circular flywheel diagram showing SOP (Standard Operating Procedure) accumulation loop. "
        "Four nodes arranged in a circle with blue curved arrows flowing clockwise: "
        "TOP node: '学习/工作' (learn/work) with a person and laptop icon. "
        "RIGHT node: '提炼 SOP' (extract SOP) with a document and lightbulb icon. "
        "BOTTOM node: '存入知识库' (save to knowledge base) with a database stack icon. "
        "LEFT node: 'AI 调用' (AI invocation) with a robot icon. "
        "Arrows form a closed loop indicating a flywheel. Title at top: 'SOP 沉淀闭环'.",
    ),
    (
        "flow_tool_stack.png",
        "An isometric flat illustration showing three tool icons arranged horizontally on a white background. "
        "LEFT: the Feishu (Lark) logo icon, labeled below in Chinese '飞书' with subtitle '协作' (collaboration). "
        "CENTER: an OpenAI Codex / terminal icon, labeled 'Codex' with subtitle '自动化' (automation). "
        "RIGHT: an Obsidian logo icon (purple gem shape), labeled 'Obsidian' with subtitle '本地主权' "
        "(local sovereignty). Each icon sits on a small orange-outlined platform. "
        "Title at top in Chinese: 'AI 知识库三件套'.",
    ),
]


# --- API caller -----------------------------------------------------------
def call_api(prompt: str) -> dict:
    """POST to nanshen.store, return parsed JSON."""
    ctx = ssl.create_default_context()
    conn = http.client.HTTPSConnection(HOST, timeout=TIMEOUT_S, context=ctx)
    body = json.dumps(
        {
            "model": MODEL,
            "prompt": prompt,
            "n": 1,
            "size": SIZE,
            "response_format": "b64_json",
        }
    )
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    conn.request("POST", ENDPOINT, body=body, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    status = resp.status
    conn.close()
    if status != 200:
        try:
            err = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            err = {"raw": raw[:500].decode("utf-8", errors="replace")}
        raise RuntimeError(f"HTTP {status}: {err}")
    data = json.loads(raw.decode("utf-8"))
    return data


def _extract_png_bytes(data: dict) -> bytes:
    """Some gateways return b64_json, others return url. Handle both."""
    item = data["data"][0]
    if item.get("b64_json"):
        return base64.b64decode(item["b64_json"])
    url = item.get("url")
    if not url:
        raise RuntimeError(f"no b64_json or url in response: keys={list(item)}")
    # Fallback: download via http.client
    from urllib.parse import urlparse

    parsed = urlparse(url)
    ctx = ssl.create_default_context()
    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(parsed.netloc, timeout=TIMEOUT_S, context=ctx)
    else:
        conn = http.client.HTTPConnection(parsed.netloc, timeout=TIMEOUT_S)
    path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    conn.request("GET", path)
    r = conn.getresponse()
    raw = r.read()
    status = r.status
    conn.close()
    if status != 200:
        raise RuntimeError(f"image download HTTP {status} from {parsed.netloc}")
    return raw


def generate_one(name: str, subject_desc: str) -> dict:
    """Generate one image, write PNG, return result dict."""
    out_path = OUT_DIR / name
    full_prompt = subject_desc + STYLE_SUFFIX
    last_err = None
    for attempt in (1, 2):
        t0 = time.time()
        try:
            data = call_api(full_prompt)
            png_bytes = _extract_png_bytes(data)
            out_path.write_bytes(png_bytes)
            elapsed = time.time() - t0
            kb = len(png_bytes) // 1024
            return {
                "name": name,
                "ok": True,
                "kb": kb,
                "elapsed": elapsed,
                "attempt": attempt,
                "path": str(out_path),
            }
        except Exception as e:  # noqa: BLE001
            last_err = e
            elapsed = time.time() - t0
            if attempt == 1:
                time.sleep(2.0)
                continue
            return {
                "name": name,
                "ok": False,
                "error": str(e)[:300],
                "elapsed": elapsed,
                "attempt": attempt,
            }
    return {"name": name, "ok": False, "error": str(last_err)[:300]}


# --- Main -----------------------------------------------------------------
def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sys.stdout.write(f"[info] out_dir = {OUT_DIR}\n")
    sys.stdout.write(f"[info] model   = {MODEL}\n")
    sys.stdout.write(f"[info] key     = {API_KEY[:12]}***\n")
    sys.stdout.write(f"[info] {len(SUBJECTS)} images, 3 workers parallel\n")
    sys.stdout.flush()

    overall_t0 = time.time()
    results: dict[str, dict] = {}

    with ThreadPoolExecutor(max_workers=3) as pool:
        future_to_name = {
            pool.submit(generate_one, name, subj): name for name, subj in SUBJECTS
        }
        for fut in as_completed(future_to_name):
            name = future_to_name[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {"name": name, "ok": False, "error": str(e)[:300]}
            results[name] = res
            if res.get("ok"):
                sys.stdout.write(
                    f"[ok] {name} ({res['kb']} KB, {res['elapsed']:.1f}s, attempt {res['attempt']})\n"
                )
            else:
                sys.stdout.write(
                    f"[FAIL] {name} ({res.get('elapsed', 0):.1f}s): {res.get('error')}\n"
                )
            sys.stdout.flush()

    overall_elapsed = time.time() - overall_t0

    sys.stdout.write("\n=== 5 zhang tu v2 (gpt-image-2) wancheng ===\n")
    for name, _subj in SUBJECTS:
        r = results.get(name, {})
        if r.get("ok"):
            sys.stdout.write(
                f"- {name:35s} {r['kb']:4d} KB  {r['elapsed']:.1f}s  OK\n"
            )
        else:
            sys.stdout.write(f"- {name:35s} FAIL: {r.get('error')}\n")
    sys.stdout.write(
        f"\nTotal elapsed (3 workers): {overall_elapsed/60:.2f} min ({overall_elapsed:.1f}s)\n"
    )
    sys.stdout.flush()

    ok_count = sum(1 for r in results.values() if r.get("ok"))
    return 0 if ok_count == len(SUBJECTS) else 1


if __name__ == "__main__":
    sys.exit(main())
