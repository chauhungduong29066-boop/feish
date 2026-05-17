"""批量提取飞书 SOP 文档到 E:\\xianyu_bot\\skills\\sop-raw\\

每份原文档抓为 NN.md（NN = 01-15，匿名化去作者）。文件头加 frontmatter
（source_url / source_kind / extracted_at），正文是飞书 docx 纯文本。

Usage:
    python d:\\feishu\\scripts\\extract_sop_docs.py            # 实际抓取
    python d:\\feishu\\scripts\\extract_sop_docs.py --dry-run  # 只解析 URL 不抓
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# 让 sys.path 包含 d:\feishu\scripts，这样 from lib.lark import ... 能找到
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from lib.lark import LarkError, parse_feishu_url, url_to_text  # noqa: E402


# 15 个 SOP URL（按用户给的顺序，作者名只在源 markdown 备注里，不写进抓取结果）
URLS = [
    # 01-09 写作 / 客服 SOP
    "https://vcnmjze27y0b.feishu.cn/wiki/FRi2wDOWCiLG1nkI156cQ65Cndg",          # 01
    "https://hw45e19ygh3.feishu.cn/docx/F2mHdPnBkoKuxXxPuhacofZDn9g",             # 02
    "https://ncnml450m73j.feishu.cn/wiki/POqnwqQAriiiT7kmumNcZyc5nYf",            # 03
    "https://pcn2kob531dz.feishu.cn/docx/AVu5dOkcXoz3zDxcoFucPQUQnlb",            # 04
    "https://icnu68yjw2t0.feishu.cn/docx/U988dj60zoMlTexb64DcEWZKnyc",            # 05
    "https://f5iqmhf16h.feishu.cn/wiki/CJSMwhl75i87ZHkPYrZcWvbVnwh",              # 06
    "https://icn7nqtdg73y.feishu.cn/docx/AeFfdl425opDIvxAG6ccr7MTn1e",            # 07
    "https://nqw1cz1pj78.feishu.cn/docx/Wg7JdC460o3WELxQh1zc02Bfnye",             # 08
    "https://acnhxky4w6i0.feishu.cn/wiki/IFWdwAsoDiQecpkVQ3OcFaiynGH",            # 09
    # 10-14
    "https://qcnw36hgscol.feishu.cn/wiki/Iz1Iw8QITi6uNkkRwiBc1MMOnXb",            # 10
    "https://fvqcdpnam98.feishu.cn/wiki/E3bhwZtg6iceGdkpPmecbidwnIf",             # 11
    "https://ai.feishu.cn/docx/MlYidZ2XwowacFxtkYfcySFDnBh",                      # 12
    "https://gea3h5093m.feishu.cn/docx/U2v1dc7ttoXeIxxjABjckbLenzh",              # 13
    "https://kcne70anbr8i.feishu.cn/wiki/LehSwU9q5id3TBkExGvcGCJonrc",            # 14
    # 15 (用户额外的拍单 SOP)
    "https://acnhxky4w6i0.feishu.cn/wiki/FzVHw06NpiTpklkoE0ncYHzBnPg",            # 15
]

OUTPUT_DIR = Path(r"E:\xianyu_bot\skills\sop-raw")
RATE_LIMIT_SEC = 0.25
MAX_RETRY = 3


def main() -> int:
    ap = argparse.ArgumentParser(description="Batch extract Feishu SOP docs")
    ap.add_argument("--dry-run", action="store_true", help="Only parse URLs, do not fetch")
    args = ap.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output dir: {OUTPUT_DIR}")
    print(f"URLs: {len(URLS)}")
    print()

    ok_count = 0
    fail_count = 0
    failures: list[tuple[int, str, str]] = []  # (n, url, error)

    for i, url in enumerate(URLS, start=1):
        nn = f"{i:02d}"
        try:
            kind, token = parse_feishu_url(url)
        except LarkError as exc:
            print(f"[{nn}] PARSE FAIL: {exc}")
            failures.append((i, url, f"parse: {exc}"))
            fail_count += 1
            continue

        out_path = OUTPUT_DIR / f"{nn}.md"

        if args.dry_run:
            print(f"[{nn}] {kind:5s} token={token}  -> {out_path}")
            ok_count += 1
            continue

        # 实际抓取，带重试
        last_exc: Exception | None = None
        for attempt in range(1, MAX_RETRY + 1):
            try:
                content = url_to_text(url)
                # frontmatter（不含作者）
                frontmatter = (
                    f"---\n"
                    f"index: {nn}\n"
                    f"source_url: {url}\n"
                    f"source_kind: {kind}\n"
                    f"source_token: {token}\n"
                    f"extracted_at: {datetime.now(timezone.utc).isoformat()}\n"
                    f"---\n\n"
                )
                out_path.write_text(frontmatter + content, encoding="utf-8")
                size = out_path.stat().st_size
                print(f"[{nn}] OK   {kind:5s} {size:>7d} bytes -> {out_path.name}")
                ok_count += 1
                last_exc = None
                break
            except LarkError as exc:
                last_exc = exc
                if attempt < MAX_RETRY:
                    sleep_t = attempt * 2.0
                    print(f"[{nn}] retry {attempt}/{MAX_RETRY} after {sleep_t}s ({exc})")
                    time.sleep(sleep_t)
                    continue
            except Exception as exc:
                last_exc = exc
                break

        if last_exc is not None:
            print(f"[{nn}] FAIL {kind:5s} {last_exc}")
            failures.append((i, url, str(last_exc)))
            fail_count += 1

        time.sleep(RATE_LIMIT_SEC)

    print()
    print(f"=== Summary ===")
    print(f"OK:   {ok_count}/{len(URLS)}")
    print(f"FAIL: {fail_count}/{len(URLS)}")

    if failures:
        print()
        print("Failures (need user attention — likely permission or wiki node issues):")
        for n, url, err in failures:
            print(f"  [{n:02d}] {url}")
            print(f"        {err}")
        print()
        print("Hints:")
        print("  - 401/403: 用户没被加为文档协作者；找原作者把你加进去")
        print("  - missing scope: 跑 D:\\feishu\\scripts\\00_authorize.cmd \"docx:document:readonly wiki:wiki:readonly\"")
        print("  - 文档已删除/链接失效: 跳过该份，去原文档来源拿新链接")

    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
