#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate 5 isometric flow diagrams via nanshen.store gpt-image-1.

Outputs to D:\\feishu\\生财\\images\\
- flow_brain_architecture.png  (priority - Phase 0)
- flow_rag_pipeline.png
- flow_knowledge_scope.png
- flow_sop_workflow.png
- flow_tool_stack.png

Parallel: 3 workers. Retry: 1 on failure.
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
API_KEY = "sk-8742b3fc2f1b6bda9eadd7829088f68e9d3ec27e4dbc052e8942416f9b966414"
HOST = "nanshen.store"
ENDPOINT = "/v1/images/generations"
MODEL = "gpt-image-1"
SIZE = "1024x1024"
OUT_DIR = Path(r"D:\feishu\生财\images")
TIMEOUT_S = 180

# --- Style baseline (shared by all 5) -------------------------------------
STYLE_SUFFIX = (
    "\n\nStyle: flat isometric illustration with soft gradients, modern minimalist tech diagram style. "
    "Color palette: Feishu blue (#3370FF), Shengcai orange (#FFA500), white background, generous whitespace (>=30%). "
    "Composition: clean and centered, balanced visual weight, arrows in blue, boxes outlined in orange. "
    "Typography: Chinese labels in clean sans-serif, large enough to read at thumbnail size. "
    "Avoid: photorealistic style, 3D rendering, gradient mesh, drop shadow, lens flare, neon, glassmorphism. "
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
        # Try to surface useful error without dumping b64
        try:
            err = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            err = {"raw": raw[:500].decode("utf-8", errors="replace")}
        raise RuntimeError(f"HTTP {status}: {err}")
    data = json.loads(raw.decode("utf-8"))
    return data


def generate_one(name: str, subject_desc: str) -> dict:
    """Generate one image, write PNG, return result dict."""
    out_path = OUT_DIR / name
    full_prompt = subject_desc + STYLE_SUFFIX
    last_err = None
    for attempt in (1, 2):
        t0 = time.time()
        try:
            data = call_api(full_prompt)
            b64 = data["data"][0]["b64_json"]
            png_bytes = base64.b64decode(b64)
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
        except Exception as e:  # noqa: BLE001 - want any failure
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
    print(f"[info] out_dir = {OUT_DIR}", flush=True)
    print(f"[info] key prefix = {API_KEY[:12]}***", flush=True)
    print(f"[info] generating {len(SUBJECTS)} images, 3 workers parallel", flush=True)

    overall_t0 = time.time()
    results: dict[str, dict] = {}

    # Submit priority first so it starts in the first wave of 3 workers
    ordered = SUBJECTS  # already starts with brain_architecture

    with ThreadPoolExecutor(max_workers=3) as pool:
        future_to_name = {
            pool.submit(generate_one, name, subj): name for name, subj in ordered
        }
        for fut in as_completed(future_to_name):
            name = future_to_name[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {"name": name, "ok": False, "error": str(e)[:300]}
            results[name] = res
            if res.get("ok"):
                print(
                    f"[ok] {name} written ({res['kb']} KB, {res['elapsed']:.1f} s, attempt {res['attempt']})",
                    flush=True,
                )
            else:
                print(
                    f"[FAIL] {name} ({res.get('elapsed', 0):.1f} s): {res.get('error')}",
                    flush=True,
                )

    overall_elapsed = time.time() - overall_t0

    # Final report (ordered as in SUBJECTS)
    print("\n=== 5 zhang liucheng tu shengcheng wancheng ===", flush=True)
    for i, (name, _subj) in enumerate(SUBJECTS):
        r = results.get(name, {})
        if r.get("ok"):
            tag = "  PRIORITY (Phase 0)" if i == 0 else ""
            print(f"- {name:35s} {r['kb']:4d} KB  {r['elapsed']:.1f} s{tag}", flush=True)
        else:
            print(f"- {name:35s} FAIL: {r.get('error')}", flush=True)
    print(
        f"\nTotal elapsed (parallel 3 workers): {overall_elapsed/60:.2f} min ({overall_elapsed:.1f} s)",
        flush=True,
    )

    ok_count = sum(1 for r in results.values() if r.get("ok"))
    return 0 if ok_count == len(SUBJECTS) else 1


if __name__ == "__main__":
    sys.exit(main())
