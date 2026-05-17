# -*- coding: utf-8 -*-
"""Phase B v2: 用叁斤样式 XML 重建 wiki 知识库.

差异 vs build_wiki.py:
- 读 wiki_nodes_v2/*.xml 而不是 wiki_nodes/*.md
- 通过 docs +update --api-version v2 --doc-format xml --command append 推送 (保留颜色)
- 不再做 markdown 转 XML, XML 已含完整样式
- 用每节 frontmatter 注释提取 title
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
from lib.lark_docx_writer import add_image  # noqa: E402

XML_DIR = Path(r"D:\feishu\生财\wiki_nodes_v2_5")
IMG_DIR = Path(r"D:\feishu\生财\images")
TRANSCRIPT_TXT = Path(r"D:\feishu\生财\transcripts\高手领航二.txt")
TREE_OUT = Path(r"D:\feishu\生财\wiki_tree_v2.json")

SPACE_NAME = "高手领航二 · AI 知识库工坊"
SPACE_DESC = "生财有术 高手领航二 (主讲三金) 全部知识资产 · v2.5 叁斤+emoji+image-2"

TOP_LEVEL = [
    ("📘 课程导读与方法论", ["00", "01", "02", "03", "04"]),
    ("🧪 讲师演示与案例库", ["05", "06", "07", "08", "09"]),
    ("🛠 SOP 与工具栈", ["10"]),
]

# 节点 → 图片映射
NODE_TO_IMG = {
    "03_知识库三层结构": "flow_brain_architecture.png",
    "05_飞书知识问答演示": "flow_rag_pipeline.png",
    "04_需求判断与边界": "flow_knowledge_scope.png",
    "00_导读": "flow_sop_workflow.png",
    "10_工具栈-Codex-OB": "flow_tool_stack.png",
}


def run_lark(args: list[str], *, timeout: int = 90) -> dict[str, Any]:
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)
    proc = subprocess.run(
        [LARK_CLI, *args],
        capture_output=True, text=True,
        encoding="utf-8", errors="replace",
        env=env, timeout=timeout,
    )
    raw = (proc.stdout or "").strip()
    brace = raw.find("{")
    if brace == -1:
        raise LarkError(f"no JSON: rc={proc.returncode} stderr={(proc.stderr or '')[:300]}")
    return json.loads(raw[brace:])


def parse_frontmatter(xml_path: Path) -> tuple[str, str]:
    """从首行 `<!-- title: ... | source_chunk: ... | timestamp: ... -->` 抽 title + 纯 XML 正文."""
    raw = xml_path.read_text(encoding="utf-8")
    title = xml_path.stem
    m = re.match(r"<!--\s*title:\s*([^|]+?)\s*(\||$)", raw)
    if m:
        title = m.group(1).strip()
    # 剥掉 frontmatter 注释行
    lines = raw.splitlines()
    xml = "\n".join(line for line in lines if not line.startswith("<!-- ")).strip()
    return title, xml


def create_space(name: str, desc: str) -> str:
    data = json.dumps({"name": name, "description": desc}, ensure_ascii=False)
    res = run_lark(["wiki", "spaces", "create",
                    "--data", data, "--as", "user", "--yes", "--format", "json"])
    if res.get("code", -1) != 0:
        raise LarkError(f"create space failed: {res}")
    sid = res["data"]["space"]["space_id"]
    print(f"[space] created '{name}' → {sid}", flush=True)
    return sid


def create_node(space_id: str, title: str, *, parent_node_token: str = "", obj_type: str = "docx") -> dict[str, str]:
    body = {"space_id": space_id, "obj_type": obj_type, "node_type": "origin", "title": title}
    if parent_node_token:
        body["parent_node_token"] = parent_node_token
    res = run_lark([
        "wiki", "nodes", "create",
        "--data", json.dumps(body, ensure_ascii=False),
        "--params", json.dumps({"space_id": space_id}, ensure_ascii=False),
        "--as", "user", "--format", "json",
    ])
    if res.get("code", -1) != 0:
        raise LarkError(f"create node '{title}' failed: {res}")
    node = res["data"]["node"]
    print(f"  [node] '{title[:40]}' → docx {node['obj_token']}", flush=True)
    return {"node_token": node["node_token"], "obj_token": node["obj_token"]}


def push_xml_content(doc_id: str, xml: str) -> None:
    """通过 stdin 推 XML 内容, 绕开 Windows 命令行参数对长含中文/emoji 字符串的截断."""
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)
    proc = subprocess.run(
        [LARK_CLI, "docs", "+update", "--api-version", "v2",
         "--doc", doc_id, "--command", "append",
         "--doc-format", "xml", "--content", "-",
         "--as", "user"],
        input=xml,
        capture_output=True, text=True,
        encoding="utf-8", errors="replace",
        env=env, timeout=180,
    )
    raw = (proc.stdout or "").strip()
    brace = raw.find("{")
    if brace == -1:
        raise LarkError(f"push xml: no JSON (rc={proc.returncode}, stderr={(proc.stderr or '')[:200]})")
    res = json.loads(raw[brace:])
    if not res.get("ok"):
        raise LarkError(f"push xml failed: {res.get('error', {})}")


def push_image_for_node(doc_id: str, node_filename: str) -> None:
    img_name = NODE_TO_IMG.get(node_filename)
    if not img_name:
        return
    img_path = IMG_DIR / img_name
    if not img_path.exists():
        print(f"    [warn] img {img_name} not found", flush=True)
        return
    try:
        add_image(doc_id, str(img_path), caption=f"图: {img_name}")
        print(f"    [img] {img_name}", flush=True)
    except Exception as e:
        print(f"    [warn] img {img_name} fail: {str(e)[:120]}", flush=True)


def push_transcript_node(space_id: str, parent_token: str) -> dict[str, str]:
    info = create_node(space_id, "📜 转录原文 · 高手领航二", parent_node_token=parent_token)
    transcript = TRANSCRIPT_TXT.read_text(encoding="utf-8")
    truncated = transcript[:24000] + "\n\n(...完整见 D:\\feishu\\生财\\transcripts\\高手领航二.txt)"
    xml = f"<h1><b><span text-color=\"rgb(36,91,219)\">转录原文 (前 24K 字)</span></b></h1><p></p><p>{truncated}</p>"
    # 转 XML 安全
    safe_truncated = truncated.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    xml = f'<h1><b><span text-color="rgb(36,91,219)">转录原文</span></b></h1><p></p><p>{safe_truncated}</p>'
    push_xml_content(info["obj_token"], xml)
    return info


def main() -> int:
    print("=== Phase B v2: 搭建 wiki 知识库 (叁斤样式) ===", flush=True)
    xml_files = sorted(XML_DIR.glob("[0-9][0-9]_*.xml"))
    if len(xml_files) < 11:
        print(f"[error] 只找到 {len(xml_files)}/11 份 XML, 等 agent 写完再跑", flush=True)
        return 1

    tree: dict[str, Any] = {
        "space_name": SPACE_NAME,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "top_level": {},
        "nodes": {},
    }

    space_id = create_space(SPACE_NAME, SPACE_DESC)
    tree["space_id"] = space_id

    parents: dict[str, str] = {}
    for title, _ in TOP_LEVEL:
        info = create_node(space_id, title, parent_node_token="", obj_type="docx")
        parents[title] = info["node_token"]
        tree["top_level"][title] = info

    for xml_path in xml_files:
        stem = xml_path.stem
        prefix = stem.split("_")[0]
        parent_token = ""
        for top_title, prefixes in TOP_LEVEL:
            if prefix in prefixes:
                parent_token = parents[top_title]
                break
        title, xml_content = parse_frontmatter(xml_path)
        try:
            info = create_node(space_id, title, parent_node_token=parent_token, obj_type="docx")
        except Exception as e:
            print(f"  [fail] create '{stem}': {e}", flush=True)
            continue
        try:
            push_xml_content(info["obj_token"], xml_content)
            print(f"    [content] {len(xml_content)} chars pushed", flush=True)
        except Exception as e:
            print(f"    [warn] push content fail: {str(e)[:120]}", flush=True)
        push_image_for_node(info["obj_token"], stem)
        tree["nodes"][stem] = info
        time.sleep(1)

    # 转录原文挂在 SOP 板块下
    try:
        info = push_transcript_node(space_id, parents.get("🛠 SOP 与工具栈", ""))
        tree["nodes"]["transcript_full"] = info
    except Exception as e:
        print(f"[warn] transcript node fail: {str(e)[:120]}", flush=True)

    TREE_OUT.write_text(json.dumps(tree, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[done] tree → {TREE_OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
