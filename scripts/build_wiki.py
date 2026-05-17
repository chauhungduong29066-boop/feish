# -*- coding: utf-8 -*-
"""Phase B: 搭建"高手领航二 · AI 知识库工坊" wiki 空间.

结构:
  📘 课程导读与方法论
    ├ 00_导读
    ├ 01_为什么搭知识库
    ├ 02_大模型vs Agent
    ├ 03_知识库三层结构
    └ 04_需求判断与边界
  🧪 讲师演示与案例库
    ├ 05_飞书知识问答演示
    ├ 06_案例-生财
    ├ 07_案例-思维模型
    ├ 08_案例-AI
    └ 09_案例-读书
  🛠 SOP 与工具栈
    └ 10_工具栈-Codex-OB
  📜 转录原文 · 高手领航二
  🕒 Chunk 时间戳索引

记录全部 token / URL 到 wiki_tree.json.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, r"D:\feishu\scripts")
from lib.lark import LARK_CLI, LarkError  # noqa: E402
from lib.lark_docx_writer import append_markdown, add_image  # noqa: E402

WIKI_NODES_DIR = Path(r"D:\feishu\生财\wiki_nodes")
IMAGES_DIR = Path(r"D:\feishu\生财\images")
TRANSCRIPT_TXT = Path(r"D:\feishu\生财\transcripts\高手领航二.txt")
TREE_OUT = Path(r"D:\feishu\生财\wiki_tree.json")

SPACE_NAME = "高手领航二 · AI 知识库工坊"
SPACE_DESC = "生财有术 高手领航二 (主讲三金, 1h50min) 的全部知识资产"

# 一级节点 (放置二级节点的目录)
TOP_LEVEL = [
    ("📘 课程导读与方法论", ["00", "01", "02", "03", "04"]),
    ("🧪 讲师演示与案例库", ["05", "06", "07", "08", "09"]),
    ("🛠 SOP 与工具栈", ["10"]),
]

# 11 个内容节点的标题映射 (从 frontmatter 提取)
NODE_FILES = sorted(WIKI_NODES_DIR.glob("[0-9][0-9]_*.md"))

# 关键术语 → 高亮 (每个节点至少 2-3 处)
GLOBAL_HL_TERMS = [
    "外脑", "第二大脑", "知识囤积", "积累能力", "五五开", "抓大放小",
    "听不懂就不听", "知识库是给 AI 看的", "知识不是收集而是调用",
]


def run_lark(args: list[str], *, timeout: int = 90) -> dict[str, Any]:
    """跑 lark-cli, 返回 JSON dict."""
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    proc = subprocess.run(
        [LARK_CLI, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
    )
    raw = (proc.stdout or "").strip()
    brace = raw.find("{")
    if brace == -1:
        raise LarkError(f"no JSON: rc={proc.returncode}, stderr={(proc.stderr or '')[:200]}")
    return json.loads(raw[brace:])


def create_space(name: str, desc: str) -> str:
    """创建 wiki 空间, 返回 space_id."""
    data = json.dumps({"name": name, "description": desc}, ensure_ascii=False)
    res = run_lark([
        "wiki", "spaces", "create",
        "--data", data,
        "--as", "user",
        "--yes",
        "--format", "json",
    ])
    if res.get("code", -1) != 0:
        raise LarkError(f"create space failed: {res}")
    sid = res["data"]["space"]["space_id"]
    print(f"[space] created '{name}' → {sid}", flush=True)
    return sid


def create_node(space_id: str, title: str, *, parent_node_token: str = "", obj_type: str = "docx") -> dict[str, str]:
    """创建 wiki 节点 (默认 docx). 返回 {node_token, obj_token}."""
    body = {
        "space_id": space_id,
        "obj_type": obj_type,
        "node_type": "origin",
        "title": title,
    }
    if parent_node_token:
        body["parent_node_token"] = parent_node_token
    res = run_lark([
        "wiki", "nodes", "create",
        "--data", json.dumps(body, ensure_ascii=False),
        "--params", json.dumps({"space_id": space_id}, ensure_ascii=False),
        "--as", "user",
        "--format", "json",
    ])
    if res.get("code", -1) != 0:
        raise LarkError(f"create node '{title}' failed: {res}")
    node = res["data"]["node"]
    print(f"  [node] '{title[:40]}' → docx {node['obj_token']}", flush=True)
    return {"node_token": node["node_token"], "obj_token": node["obj_token"]}


def strip_hl_tags(md: str) -> str:
    return re.sub(r"<!--HL:\w+-->(.*?)</-->", r"\1", md, flags=re.DOTALL)


def strip_frontmatter(md: str) -> str:
    if md.startswith("---"):
        end = md.find("\n---", 3)
        if end > 0:
            return md[end + 4:].lstrip("\n")
    return md


def get_node_title(md_path: Path) -> str:
    """读 frontmatter title."""
    raw = md_path.read_text(encoding="utf-8")
    m = re.search(r"^title:\s*(.+)$", raw, re.MULTILINE)
    return m.group(1).strip() if m else md_path.stem


def push_content_to_docx(doc_id: str, md_path: Path) -> None:
    """推 markdown + 应用 HL 高亮."""
    raw = md_path.read_text(encoding="utf-8")
    body = strip_frontmatter(raw)
    # 提取 HL 标签内的词 (本节点要高亮的术语)
    hl_terms = re.findall(r"<!--HL:\w+-->(.*?)</-->", body, re.DOTALL)
    # 清洗 HL 标签后推 markdown
    clean = strip_hl_tags(body)
    append_markdown(doc_id, clean)
    # 对每个 HL 词跑 str_replace 加黄色
    for term in hl_terms[:6]:  # 每节点最多 6 处, 防过载
        xml = f'<span text-color="yellow" background-color="yellow">{term}</span>'
        try:
            run_lark([
                "docs", "+update",
                "--api-version", "v2",
                "--doc", doc_id,
                "--command", "str_replace",
                "--pattern", term,
                "--content", xml,
                "--doc-format", "xml",
                "--as", "user",
            ], timeout=60)
        except Exception as e:
            print(f"    [warn] HL '{term[:20]}' fail: {e}", flush=True)


def push_image_for_node(doc_id: str, node_filename: str) -> None:
    """根据节点 filename 映射对应图片 (如果有)."""
    name_to_img = {
        "03_知识库三层结构": "flow_brain_architecture.png",
        "05_飞书知识问答演示": "flow_rag_pipeline.png",
        "04_需求判断与边界": "flow_knowledge_scope.png",
        "00_导读": "flow_sop_workflow.png",
        "10_工具栈-Codex-OB": "flow_tool_stack.png",
    }
    img_name = name_to_img.get(node_filename)
    if not img_name:
        return
    img_path = IMAGES_DIR / img_name
    if not img_path.exists():
        print(f"    [warn] img {img_name} not found", flush=True)
        return
    try:
        add_image(doc_id, str(img_path), caption=f"图: {img_name}")
        print(f"    [img] {img_name} ✅", flush=True)
    except Exception as e:
        print(f"    [warn] img {img_name} fail: {e}", flush=True)


def push_transcript_node(space_id: str, parent_node_token: str = "") -> dict[str, str]:
    """把转录原文整段 push 成一个 wiki 节点."""
    info = create_node(space_id, "📜 转录原文 · 高手领航二", parent_node_token=parent_node_token)
    transcript = TRANSCRIPT_TXT.read_text(encoding="utf-8")
    # 截断到 25KB 避免超 API 限制 (后续 phase D 知识问答用全文就够)
    truncated = transcript[:25000] + "\n\n(...完整转录见 D:\\feishu\\生财\\transcripts\\高手领航二.txt)"
    md = f"# 转录原文\n\n```\n{truncated}\n```\n"
    append_markdown(info["obj_token"], md)
    return info


def main() -> int:
    print("=== Phase B: 搭建 wiki 知识库 ===", flush=True)
    tree: dict[str, Any] = {
        "space_name": SPACE_NAME,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "top_level": {},
        "nodes": {},
    }

    # 1. 创建 wiki 空间
    space_id = create_space(SPACE_NAME, SPACE_DESC)
    tree["space_id"] = space_id

    # 2. 创建 3 个一级节点
    parents: dict[str, str] = {}
    for title, _ in TOP_LEVEL:
        info = create_node(space_id, title, parent_node_token="", obj_type="docx")
        parents[title] = info["node_token"]
        tree["top_level"][title] = info

    # 3. 创建 11 个内容节点 + 推内容
    md_files = list(NODE_FILES)
    print(f"[info] found {len(md_files)} markdown files", flush=True)
    for md_path in md_files:
        stem = md_path.stem  # e.g. "03_知识库三层结构"
        prefix = stem.split("_")[0]  # e.g. "03"
        # 找对应一级节点
        parent_token = ""
        for top_title, prefixes in TOP_LEVEL:
            if prefix in prefixes:
                parent_token = parents[top_title]
                break
        title = get_node_title(md_path)
        try:
            info = create_node(space_id, title, parent_node_token=parent_token, obj_type="docx")
        except Exception as e:
            print(f"  [fail] create node {stem}: {e}", flush=True)
            continue
        # 推内容
        try:
            push_content_to_docx(info["obj_token"], md_path)
        except Exception as e:
            print(f"    [warn] push content fail: {e}", flush=True)
        # 推图片
        push_image_for_node(info["obj_token"], stem)
        tree["nodes"][stem] = info
        time.sleep(1)  # rate limit 友好

    # 4. 转录原文节点 + 时间戳索引节点 (挂在 SOP 板块下)
    sop_parent = parents.get("🛠 SOP 与工具栈", "")
    try:
        info = push_transcript_node(space_id, parent_node_token=sop_parent)
        tree["nodes"]["transcript_full"] = info
    except Exception as e:
        print(f"[warn] transcript node fail: {e}", flush=True)

    # 5. 落盘 wiki_tree.json
    TREE_OUT.write_text(json.dumps(tree, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[done] tree saved → {TREE_OUT}", flush=True)
    print(f"[url] https://www.feishu.cn/wiki/settings/{space_id}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
