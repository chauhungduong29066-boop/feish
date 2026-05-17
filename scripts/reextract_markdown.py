"""把 sop-raw\\*.md 里的 JSON wrapper 解开，取出 markdown 字段重写文件。

之前 docx_raw_content 没解析 JSON，13 份 md 文件每个都是
`---frontmatter---\\n{"doc_id":..., "markdown": "实际内容"}` 这种格式。
本脚本就地修改：保留 frontmatter，把 JSON 替换成 markdown 字段的真实内容。

Idempotent: 已经是纯 markdown 的文件（不再以 { 开头）跳过。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SOP_DIR = Path(r"E:\xianyu_bot\skills\sop-raw")


def extract_markdown_from_json(body: str) -> str | None:
    """如果 body 是飞书 docs API JSON wrapper，返回 markdown 字段，否则 None。"""
    body = body.lstrip()
    if not body.startswith("{"):
        return None
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return None
    md = data.get("markdown") or data.get("content")
    if isinstance(md, str) and md.strip():
        return md
    return None


def main() -> int:
    if not SOP_DIR.exists():
        print(f"目录不存在: {SOP_DIR}")
        return 1

    files = sorted(SOP_DIR.glob("*.md"))
    print(f"扫描 {len(files)} 个文件")

    converted = 0
    skipped = 0
    failed = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        # 拆 frontmatter
        m = re.match(r"^(---\n.*?\n---\n+)(.*)$", text, re.DOTALL)
        if m:
            fm, body = m.group(1), m.group(2)
        else:
            fm, body = "", text

        md = extract_markdown_from_json(body)
        if md is None:
            print(f"  SKIP  {f.name} (已是纯 markdown 或解析失败)")
            skipped += 1
            continue

        new_content = fm + md
        f.write_text(new_content, encoding="utf-8")
        old_size = len(text)
        new_size = len(new_content)
        print(f"  OK    {f.name}  {old_size:>6} -> {new_size:>6} bytes")
        converted += 1

    print()
    print(f"转换 {converted} 个，跳过 {skipped} 个，失败 {failed} 个")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
