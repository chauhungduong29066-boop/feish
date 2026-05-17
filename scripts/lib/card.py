"""提醒消息的渲染模板。

v1 只做 markdown 文本消息(飞书 +messages-send --markdown 会自动包成 post)。
v2 如果要加按钮回调,这里再实现 interactive 卡片 schema_v2.0。
"""
from __future__ import annotations

from typing import Any

PRIORITY_EMOJI = {
    "高": "🔴",
    "中": "🟡",
    "低": "⚪",
}

CATEGORY_EMOJI = {
    "学习": "📚",
    "工作": "💼",
    "生活": "🏠",
}


def render_text(record_fields: dict[str, Any]) -> str:
    """根据一条记录的 fields dict 渲染纯文本提醒消息。

    用 plain text 而非 markdown 是因为飞书 OpenAPI 的 markdown 路径会把多行内容
    塞进 post 标题,只显示第一行。纯文本保证完整可见。
    """
    from .lark import cell_first  # 避免循环导入

    name = cell_first(record_fields.get("事项名称"))
    when = cell_first(record_fields.get("提醒时间"))
    priority = cell_first(record_fields.get("优先级")) or "—"
    category = cell_first(record_fields.get("分类")) or "—"
    note = cell_first(record_fields.get("备注"))
    rule = cell_first(record_fields.get("重复规则")) or "一次性"

    pe = PRIORITY_EMOJI.get(priority, "⚪")
    ce = CATEGORY_EMOJI.get(category, "📌")

    lines = [
        f"⏰ 提醒事项",
        f"━━━━━━━━━━━━",
        f"{pe} {name}",
        f"",
        f"📅 时间:{when}",
        f"{ce} 分类:{category}",
        f"⚡ 优先级:{priority}",
    ]
    if note:
        lines.append(f"📝 备注:{note}")
    if rule and rule != "一次性":
        lines.append(f"🔁 重复:{rule}")
    return "\n".join(lines)


# 旧名字保留作 alias,避免引用方报错
def render_markdown(record_fields: dict[str, Any]) -> str:
    return render_text(record_fields)
