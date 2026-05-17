# -*- coding: utf-8 -*-
"""推一份 v2 (叁斤样式) XML 到 [TEST] wiki 空间作为对比样品.

步骤:
  1. 在 [TEST] 空间下建新 wiki 节点 (obj_type=docx)
  2. 用 docs +update v2 --command append --doc-format xml 灌入 XML
  3. 用 lark_docx_writer.add_image 插对应流程图
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"D:\feishu\scripts")
from lib.lark import LARK_CLI, LarkError  # noqa: E402
from lib.lark_docx_writer import add_image  # noqa: E402

TEST_SPACE = "7640549167902756029"
XML_PATH = Path(r"D:\feishu\生财\wiki_nodes_v2\03_知识库三层结构.xml")
IMG_PATH = Path(r"D:\feishu\生财\images\flow_brain_architecture.png")
TITLE = "[v2 叁斤样式] 知识库的三层演进"


def run_lark(args: list[str], *, timeout: int = 60) -> dict:
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)  # see lib/lark.py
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


def main() -> int:
    # 读 XML, 剥掉 frontmatter 注释行
    raw = XML_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()
    xml = "\n".join(line for line in lines if not line.startswith("<!-- ")).strip()

    # 创建 wiki 节点
    body = {
        "space_id": TEST_SPACE,
        "obj_type": "docx",
        "node_type": "origin",
        "title": TITLE,
    }
    res = run_lark([
        "wiki", "nodes", "create",
        "--data", json.dumps(body, ensure_ascii=False),
        "--params", json.dumps({"space_id": TEST_SPACE}, ensure_ascii=False),
        "--as", "user",
        "--format", "json",
    ])
    if res.get("code", -1) != 0:
        raise LarkError(f"create node failed: {res}")
    node = res["data"]["node"]
    doc_id = node["obj_token"]
    node_token = node["node_token"]
    print(f"[node] created → {node_token}", flush=True)
    print(f"[doc]  obj_token → {doc_id}", flush=True)

    # 推 XML 内容 (stdin 通道, 避免 Windows 命令行参数对长含中文/emoji 字符串的截断)
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    env.pop("HERMES_HOME", None)
    proc2 = subprocess.run(
        [LARK_CLI, "docs", "+update", "--api-version", "v2",
         "--doc", doc_id, "--command", "append",
         "--doc-format", "xml", "--content", "-", "--as", "user"],
        input=xml, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
        env=env, timeout=180,
    )
    raw = (proc2.stdout or "").strip()
    brace = raw.find("{")
    res2 = json.loads(raw[brace:]) if brace >= 0 else {}
    if not res2.get("ok"):
        raise LarkError(f"append xml failed: {res2}")
    print(f"[content] appended ({len(xml)} chars via stdin)", flush=True)

    # 插图
    try:
        add_image(doc_id, str(IMG_PATH), caption="图: 第二大脑三层架构")
        print(f"[image] inserted: {IMG_PATH.name}", flush=True)
    except Exception as e:
        print(f"[warn] image failed: {e}", flush=True)

    url = f"https://www.feishu.cn/wiki/{node_token}"
    print(f"\n[done] open: {url}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
