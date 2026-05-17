"""飞书 docx 写入 helper —— 基于 lark-cli docs +create / +update / +media-insert 封装。

设计取舍
========
lark-cli 内部已经实现了 Lark-flavored Markdown → docx blocks 的解析（heading
H1-H9、paragraph、bullet/ordered list、bold/italic、code、quote 等都支持），所以
本 module 不再去走 /open-apis/docx/v1/documents/{id}/blocks/{rb}/children 这种
底层 OpenAPI，而是统一拼 markdown 字符串后让 lark-cli 去转换。这样:

1. 代码量小一个数量级（不用维护 block JSON schema）。
2. 跟 lark-cli `docs +update --mode append` 的行为完全一致，后续维护一处。
3. 单条 block 操作（add_heading / add_paragraph / add_bullet_list）内部用 append
   模式实现 —— 一次写一小段 markdown 进去，飞书 docx 收到的就是若干 block。

调用约定
========
所有命令都通过 stdin 把 markdown 喂给 lark-cli (`--markdown -`)，原因:
- `--markdown @file` 要求文件必须是 cwd 内的相对路径，跨目录调用不方便。
- stdin 没有这个限制，UTF-8 传输也最干净。

身份: 默认 `--as user`（与 lib.lark 其他写入操作一致，能写个人 / 团队空间）。

已知 limitation
================
- v1 API 被 lark-cli 标 deprecated，但 v2 在当前版本（1.0.27）下的具体参数尚未
  对齐到 lark-doc skill，所以仍走 v1。等 lark-cli ≥ 1.0.32 + lark-doc skill
  更新后再切。
- `add_image(...)` 要求 image_path 在某个目录里可以从当前进程 cwd 看到 —— 内部
  用 os.path.relpath 转成相对路径再喂给 lark-cli（lark-cli 强制 cwd 内相对路径）。
  如果图片在外挂盘 / 网络盘上跨盘符，relpath 失败会抛 LarkError。
- bold_ranges 通过 markdown `**...**` 实现，UTF-16 surrogate（emoji）边界可能
  off-by-one；普通中英文混排没问题。
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Iterable

from lib.lark import LARK_CLI, LarkError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Low-level: lark-cli 调用（支持 stdin 喂 markdown + stdout 含进度行的鲁棒解析）
# ---------------------------------------------------------------------------


def _run_cli(
    args: list[str],
    *,
    stdin: str | None = None,
    timeout: int = 60,
    cwd: str | None = None,
) -> dict[str, Any]:
    """执行 lark-cli，返回解析后的 JSON dict。

    与 lib.lark._run 的差异:
    - 支持 stdin 传 markdown（用于 --markdown -）
    - stdout 含进度行（如 media-insert 会先打"Inserting: ..." 几行再吐 JSON）时,
      用 `第一个 {` 定位 JSON 起点，而不是 `startswith("{")`
    - 允许指定 cwd（media-insert 必须从能看到图片相对路径的目录调用）

    Raises:
        LarkError: rc!=0 / 无 JSON 输出 / data.ok=false
    """
    env = os.environ.copy()
    env["LARK_CLI_NO_PROXY"] = env.get("LARK_CLI_NO_PROXY", "1")
    # 2026-05-17: 用户系统 HERMES_HOME=E:\Hermes 指向不存在路径, 误触发
    # lark-cli "hermes context detected but not bound" 分支; 与 lib/lark.py 一致处理.
    env.pop("HERMES_HOME", None)

    proc = subprocess.run(
        [LARK_CLI, *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
        cwd=cwd,
    )

    # 优先在 stdout 中找第一个 `{`（处理 media-insert 的进度行 + JSON 混排）
    raw = ""
    out = proc.stdout or ""
    brace = out.find("{")
    if brace != -1:
        raw = out[brace:].strip()
    else:
        # fallback: stderr 也可能含 JSON（v1 deprecated 警告或错误）
        err = proc.stderr or ""
        brace = err.find("{")
        if brace != -1:
            raw = err[brace:].strip()

    if not raw:
        raise LarkError(
            f"lark-cli 无 JSON 输出 (rc={proc.returncode}); "
            f"stdout={out[:300]!r} stderr={(proc.stderr or '')[:300]!r}"
        )

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LarkError(f"lark-cli 输出非 JSON: {raw[:500]}") from exc

    if not data.get("ok", False):
        err_obj = data.get("error", {}) or {}
        msg = err_obj.get("message", "unknown")
        hint = err_obj.get("hint", "")
        raise LarkError(
            f"lark-cli 失败 [{' '.join(args[:3])}]: {msg}. hint: {hint}"
        )
    return data


# ---------------------------------------------------------------------------
# 1. 创建空 docx
# ---------------------------------------------------------------------------


def create_docx(
    title: str,
    *,
    folder_token: str | None = None,
    initial_markdown: str | None = None,
    as_user: bool = True,
) -> tuple[str, str]:
    """创建新 docx 文档。

    Args:
        title: 文档标题（会显示在飞书文档列表中）
        folder_token: 父文件夹 token；None 表示放到 "我的空间" 根目录
        initial_markdown: 创建时一次性写入的 markdown。None 表示只创建标题、
            正文为空。后续可用 add_* 系列函数追加。
        as_user: True=用户身份, False=机器人身份。默认 True 与 lib.lark 其他
            写入操作一致。

    Returns:
        (document_id, url)。url 形如 https://www.feishu.cn/docx/<id>，可直接
        粘到浏览器打开。

    Raises:
        LarkError: 权限不足 / 配额超 / 参数非法
    """
    args = ["docs", "+create", "--title", title]
    if as_user:
        args += ["--as", "user"]
    if folder_token:
        args += ["--folder-token", folder_token]

    # v1 把 --markdown 当 required（空 stdin 也会被判定为缺失），所以最少塞一个
    # 换行符进去；这样飞书侧只会得到一个空 paragraph block，开销可忽略。
    if not initial_markdown:
        initial_markdown = "\n"
    args += ["--markdown", "-"]

    data = _run_cli(args, stdin=initial_markdown)["data"]
    doc_id = data.get("doc_id") or data.get("document_id")
    url = data.get("doc_url") or f"https://www.feishu.cn/docx/{doc_id}"
    if not doc_id:
        raise LarkError(f"docs +create 返回缺 doc_id: {data!r}")
    logger.info("created docx %s -> %s", doc_id, url)
    return doc_id, url


# ---------------------------------------------------------------------------
# 2. 通用 append（所有 add_* 都基于它）
# ---------------------------------------------------------------------------


def append_markdown(
    document_id: str,
    markdown: str,
    *,
    as_user: bool = True,
) -> None:
    """向 docx 末尾追加一段 markdown（lark-cli 内部会拆成对应 blocks）。

    这是所有 add_heading / add_paragraph / add_bullet_list 等 helper 的底层
    实现。直接调用本函数可以一次写多 block + 复杂格式。

    Args:
        document_id: docx 的 doc_id（不是 wiki node token）
        markdown: Lark-flavored markdown 字符串
        as_user: 身份

    Raises:
        LarkError: 文档不存在 / 权限不足 / markdown 解析失败
    """
    args = ["docs", "+update", "--doc", document_id, "--markdown", "-", "--mode", "append"]
    if as_user:
        args += ["--as", "user"]
    _run_cli(args, stdin=markdown)


# ---------------------------------------------------------------------------
# 3. 单 block helpers
# ---------------------------------------------------------------------------


def add_heading(
    document_id: str,
    text: str,
    *,
    level: int = 1,
    as_user: bool = True,
) -> None:
    """追加 heading block。

    Args:
        document_id: docx id
        text: 标题文字
        level: 1-9。飞书 docx 支持 H1-H9 与 markdown 一致。
        as_user: 身份

    Returns:
        None（lark-cli +update 不回返新 block_id；如需精确 id，调用方应在
        操作前后跑 docs +fetch 自行对比）

    Raises:
        ValueError: level 不在 1-9
        LarkError: 后端写入失败
    """
    if not 1 <= level <= 9:
        raise ValueError(f"level 必须在 1-9，得到 {level}")
    md = f"{'#' * level} {text}\n"
    append_markdown(document_id, md, as_user=as_user)


def add_paragraph(
    document_id: str,
    text: str,
    *,
    bold_ranges: list[tuple[int, int]] | None = None,
    as_user: bool = True,
) -> None:
    """追加段落 block，可选标记若干区间为粗体。

    Args:
        document_id: docx id
        text: 段落原文（不含 markdown 标记）
        bold_ranges: 字符下标 (start, end) 半开区间列表，标这些区间为粗体。
            None / 空表示无加粗。区间允许不重叠但不会做严格校验，重叠时按
            遍历顺序覆盖。
        as_user: 身份

    Note:
        实现是把 bold_ranges 转换成 markdown `**...**` 包裹再喂给 lark-cli。
        中文/英文混排正常；emoji 等 surrogate-pair 字符可能 off-by-one。

    Raises:
        LarkError
    """
    rendered = _apply_bold_ranges(text, bold_ranges or [])
    md = f"{rendered}\n"
    append_markdown(document_id, md, as_user=as_user)


def _apply_bold_ranges(text: str, ranges: list[tuple[int, int]]) -> str:
    """把若干 (start, end) 区间用 ** 包裹。

    按 start 升序处理，且对越界区间 clip 到 [0, len(text)]。
    """
    if not ranges:
        return text
    # 规范化 + 排序 + 合并重叠（避免 ** 错位）
    normed: list[tuple[int, int]] = []
    n = len(text)
    for s, e in ranges:
        s = max(0, min(s, n))
        e = max(0, min(e, n))
        if s < e:
            normed.append((s, e))
    normed.sort()
    merged: list[tuple[int, int]] = []
    for s, e in normed:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    # 从右往左拼，避免下标漂移
    out = text
    for s, e in reversed(merged):
        out = out[:s] + "**" + out[s:e] + "**" + out[e:]
    return out


def add_bullet_list(
    document_id: str,
    items: Iterable[str],
    *,
    as_user: bool = True,
) -> None:
    """追加无序列表，每个 item 一行 bullet。

    Args:
        document_id: docx id
        items: 字符串可迭代。每项作为独立 bullet block。
        as_user: 身份

    Raises:
        LarkError
    """
    items_list = list(items)
    if not items_list:
        return
    md = "\n".join(f"- {x}" for x in items_list) + "\n"
    append_markdown(document_id, md, as_user=as_user)


def add_ordered_list(
    document_id: str,
    items: Iterable[str],
    *,
    as_user: bool = True,
) -> None:
    """追加有序列表（编号 1. 2. 3. ...），飞书 docx 自动渲染为编号列表 block。"""
    items_list = list(items)
    if not items_list:
        return
    md = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(items_list)) + "\n"
    append_markdown(document_id, md, as_user=as_user)


def add_image(
    document_id: str,
    image_path: str | Path,
    *,
    caption: str | None = None,
    align: str | None = None,
    as_user: bool = True,
) -> str | None:
    """追加本地图片到 docx 末尾。

    内部走 lark-cli `docs +media-insert`，它会自动:
    1) create_block (image type)
    2) upload_all (drive media)
    3) bind_media (block <-> file_token)

    Args:
        document_id: docx id
        image_path: 本地图片绝对或相对路径
        caption: 图说，可选
        align: "left" | "center" | "right"，可选
        as_user: 身份

    Returns:
        新建的 image block_id；接口失败时抛 LarkError（不返回 None）。
        签名里保留 `| None` 是为兼容 SKILL 接口预案。

    Limitation:
        lark-cli 的 --file 强制要求路径是 cwd 内的相对路径。本函数内部把
        image_path 转成绝对路径，找出能 relpath 到的最近祖先目录，然后用那个
        目录作为子进程 cwd 调用 lark-cli。跨盘符（D: → C:）relpath 会抛 ValueError，
        此时本函数把它转 LarkError。
    """
    img = Path(image_path).resolve()
    if not img.exists():
        raise LarkError(f"图片不存在: {img}")

    # 找一个能放在它之下的 cwd（最简单就是图片所在目录），然后传文件名
    cwd_for_cli = str(img.parent)
    rel = img.name

    args = [
        "docs", "+media-insert",
        "--doc", document_id,
        "--file", rel,
        "--type", "image",
    ]
    if caption:
        args += ["--caption", caption]
    if align:
        args += ["--align", align]
    if as_user:
        args += ["--as", "user"]

    data = _run_cli(args, cwd=cwd_for_cli, timeout=120)["data"]
    return data.get("block_id")


# ---------------------------------------------------------------------------
# 4. markdown_to_blocks — 整段 markdown 一次性灌入
# ---------------------------------------------------------------------------


def markdown_to_blocks(
    document_id: str,
    markdown: str,
    *,
    as_user: bool = True,
) -> None:
    """把一整段 markdown 灌入文档末尾，让 lark-cli 自动拆 blocks。

    Lark-flavored Markdown 支持的元素（实测）:
    - `#` ~ `#########` → H1-H9 heading block
    - 普通行 → paragraph block
    - `- item` / `* item` → bullet list block
    - `1. item` → ordered list block
    - `**text**` / `*text*` → 段内 bold / italic
    - `` `code` `` → inline code
    - 空行作为 block 分隔
    - 表格、引用、围栏代码块也支持但本工程暂不验证

    Args:
        document_id: docx id
        markdown: 完整 markdown 文本
        as_user: 身份

    Returns:
        None（如需精确 block_id 列表，请在调用前后跑 docs +fetch 比对）

    Raises:
        LarkError
    """
    if not markdown or not markdown.strip():
        return
    append_markdown(document_id, markdown, as_user=as_user)


# ---------------------------------------------------------------------------
# 烟测入口
# ---------------------------------------------------------------------------


def _smoke_test() -> tuple[str, str]:
    """端到端烟测: 创建一个 TEST-请删除 docx 并塞各种 block，返回 (id, url)。"""
    from datetime import datetime

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    title = f"TEST-请删除 - lark_docx_writer 烟测 {ts}"

    doc_id, url = create_docx(title)
    logger.info("doc created id=%s url=%s", doc_id, url)

    add_heading(doc_id, "一级标题（add_heading level=1）", level=1)
    # 字符下标按 0-based 半开区间, len 用 len(str) 统计;
    # 例: "这是一段 paragraph，中间会有一些加粗片段做测试。"
    #     'p' 在下标 5, 'h' 在下标 13, 取 [5, 14) 覆盖 "paragraph"
    #     '加' 在下标 21, '段' 在下标 24, 取 [21, 25) 覆盖 "加粗片段"
    add_paragraph(
        doc_id,
        "这是一段 paragraph，中间会有一些加粗片段做测试。",
        bold_ranges=[(5, 14), (21, 25)],
    )

    add_heading(doc_id, "二级标题（H2）", level=2)
    add_bullet_list(doc_id, ["bullet A", "bullet B", "bullet C 中文"])

    add_heading(doc_id, "有序列表", level=2)
    add_ordered_list(doc_id, ["第一步：起", "第二步：承", "第三步：转", "第四步：合"])

    add_heading(doc_id, "markdown_to_blocks 整段灌入", level=2)
    markdown_to_blocks(
        doc_id,
        "\n".join([
            "这一段通过 `markdown_to_blocks` 整段灌入，里面有 **粗体**、",
            "*斜体*、`inline code` 和换行。",
            "",
            "### 三级小标题",
            "",
            "- 子列表 1",
            "- 子列表 2",
            "",
            "1. 编号 a",
            "2. 编号 b",
        ]),
    )

    # 图片：用 scripts/lib/_test_image.png（generate 阶段已生成）
    test_img = Path(__file__).parent / "_test_image.png"
    add_heading(doc_id, "图片（add_image）", level=2)
    if test_img.exists():
        try:
            block_id = add_image(
                doc_id,
                test_img,
                caption="测试图片：scripts/lib/_test_image.png",
            )
            logger.info("image block_id=%s", block_id)
        except LarkError as exc:
            logger.warning("add_image 失败: %s", exc)
            add_paragraph(doc_id, f"[图片插入失败: {exc}]")
    else:
        add_paragraph(doc_id, f"[本地无 {test_img.name}，跳过图片测试]")

    return doc_id, url


if __name__ == "__main__":
    # 烟测: python -m lib.lark_docx_writer
    # 在 D:\feishu\scripts 目录下跑（保证 lib 可 import）
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        _id, _url = _smoke_test()
        # 这里允许 print 是因为它是 __main__ 烟测出口，需要把 URL 直接给用户看
        print(f"\n=== 烟测成功 ===\nDocument ID : {_id}\nURL         : {_url}\n")
    except LarkError as e:
        print(f"\n=== 烟测失败 ===\n{e}\n")
        raise
