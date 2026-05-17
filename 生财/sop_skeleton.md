# 从零搭建 AI 知识库让 AI 替你工作 — SOP

> 基于"高手领航二"讲座 (1h50min) 转录, 系统化为可执行 SOP
> 阅读时长: 15 分钟 | 实操难度: ★★☆☆☆ | 适用人群: 非工程师 / 内容创作者 / 知识工作者

---

## 0. 速览 (TL;DR)

<TODO[转录头 5 分钟]: 一句话概括讲师核心观点 — "AI 知识库 = ___">

**核心收益** (老师在开场强调的 3 个):
- TODO[转录第 3-5 分钟: 收益 1]
- TODO[转录第 3-5 分钟: 收益 2]
- TODO[转录第 3-5 分钟: 收益 3]

**预计投入**:
- 首次搭建: TODO[转录: 老师说的初始投入小时数]
- 日常维护: TODO[转录: 每周/每天维护时间]
- 工具花费: TODO[转录: 老师推荐的付费组合月度成本]

**适合谁看这份 SOP**:
- 非工程师, 但已被 AI 提效场景打动, 想从"偶尔用"升级到"系统用"
- 已经在用 ChatGPT/Claude/NotebookLM, 但感觉"每次都要重新喂上下文, 累"
- 有 100+ 篇笔记/文章/收藏散落各处, 想统一调度

---

## 1. 为什么需要 AI 知识库

### 1.1 你不搭建会怎样 (痛点对照)

TODO[转录第 8-15 分钟: 老师列举的"无知识库"日常痛点, 至少 3 个反例]

行业共识: 高质量答案散落在 ChatGPT/Claude 历史对话里, 像"易碎的聊天记录", 一旦窗口关闭就找不回来。([NotebookLM 2026 Guide — Medium](https://medium.com/write-a-catalyst/notebooklm-2025-the-only-practical-guide-you-need-to-turn-chaos-into-clear-thinking-f4706008d08b))

### 1.2 搭建之后的杠杆效应

TODO[转录第 15-22 分钟: 老师的具体 ROI 案例 — 节省多少小时 / 多赚多少钱]

### 1.3 行业 best practice 引用

- **Curate-Learn-Act 框架**: NotebookLM 官方推荐的三段式 — 先聚合源, 再交互式学习, 最后产出可复用资产。来源: [Geeky Gadgets NotebookLM 2026 Guide](https://www.geeky-gadgets.com/notebooklm-complete-guide-2026/)
- **"Projects 是工作环境, Custom GPT 是工具"**: Claude Projects 适合深度单人知识工作 (200k-1M token 窗口跨文档推理), Custom GPT 适合分发、API、图像生成。来源: [Unmarkdown Blog — Projects vs Custom GPTs](https://unmarkdown.com/blog/claude-projects-vs-chatgpt-projects)
- **"Your data is yours"**: Obsidian 哲学 — 所有思考记录在本地 Markdown, 你掌控数据所有权。来源: [SegmentFault — Karpathy 式 AI 知识库](https://segmentfault.com/a/1190000047707371)

### 1.4 老师的认知钩子

TODO[转录第 22-28 分钟: 老师讲的"心智模型转变" — 从用 AI 到训 AI 的关键观念]

---

## 2. 知识库的核心组成

知识库不是"放文件的文件夹", 它有清晰的 5 层架构。下图是行业通用模型, 老师在视频中可能用了不同术语 (转录后核对替换):

```mermaid
flowchart LR
    A[语料源<br/>笔记/文章/对话/视频] --> B[处理层<br/>清洗/切分/标注]
    B --> C[索引层<br/>向量库/关键词/图谱]
    C --> D[检索层<br/>RAG/全文/混合]
    D --> E[生成层<br/>LLM 拼装答案]
    E --> F[沉淀层<br/>高质量答案回流]
    F --> A
```

### 2.1 语料层 (Sources)

TODO[转录: 老师推荐的语料来源清单 — 至少 5 类]

行业共识可参考的语料类型:
- 本地文件: PDF / Markdown / Word
- 网页与订阅: RSS / 收藏夹 / Newsletter 归档
- 多媒体: YouTube/B 站视频转录 / 播客 / 录音
- 对话沉淀: ChatGPT/Claude 高质量答案保存
- 团队产物: 飞书文档 / Notion / 企业 wiki

NotebookLM 当前支持单本 50 源 (免费) / 300 源 (付费), 可混合本地文件/URL/YouTube。([Geeky Gadgets](https://www.geeky-gadgets.com/notebooklm-complete-guide-2026/))

### 2.2 处理层 (Ingest & Chunking)

TODO[转录: 老师讲的"扔进去前要做什么处理" — 是否清洗 / 切分 / 加元数据]

### 2.3 索引层 (Index)

TODO[转录: 老师是否用 RAG / 是否直接长上下文 / 推荐的工具]

两种主流路线对比 (行业):
- **RAG 路线** (ChatGPT Projects): 先向量化, 检索 top-k chunk 喂给 LLM。规模上限高, 但跨文档推理弱。
- **长上下文路线** (Claude Projects, 1M token): 把所有文档塞进上下文, LLM 一次性看全部。跨文档推理强, 但首响应慢、token 成本高。
- 来源: [Unmarkdown Blog](https://unmarkdown.com/blog/claude-projects-vs-chatgpt-projects)

### 2.4 检索层 (Retrieval)

TODO[转录: 老师是否演示了 "如何让 AI 引用源" — 引用准确性的检验方法]

### 2.5 生成与沉淀层 (Output & Loop)

TODO[转录: 老师强调的"答案回流"机制 — 如何把好答案存回知识库]

行业 best practice: 把高质量答案保存为新源, 形成 "用越多越聪明" 的飞轮。([NotebookLM 2026 Guide](https://www.geeky-gadgets.com/notebooklm-research-notebooks/))

---

## 3. 工具选型与对比

### 3.1 主流方案横向对比

| 工具 | 适用场景 | 优势 | 劣势 | 价格 | 数据所有权 |
|------|---------|------|------|------|-----------|
| NotebookLM | 学习/研究/视频转知识 | 免费、多模态产出 (播客/思维导图/视频)、引用强 | 单库 50/300 源上限、不支持复杂 Agent | 免费 / Plus ~$20/月 | Google 云端 |
| Claude Projects | 长文档跨库推理、深度写作 | 1M token 跨文档推理、默认不训练 | 单 Project 总量受限、无原生 web 检索 | $20/月起 | Anthropic 云端, 默认不训练 |
| ChatGPT Custom GPT | 分发给他人使用、API 调用 | 可分享、支持 Actions、图像生成 | 跨文档推理弱、需手动 opt-out 训练 | $20/月起 | OpenAI 云端 |
| Obsidian + AI 插件 | 数据主权、长期沉淀 | 本地 Markdown、Smart Connections / Copilot 插件、双向链接 | 学习曲线陡、需自配 API key | 软件免费, API 约 $6-9/月 | 100% 本地 |
| 飞书知识问答 | 团队协作 + AI 问答 | 与飞书文档深度整合、可发布全网、中文优化 | 偏团队场景、个人付费收益不如前几个 | 飞书订阅内 | 飞书云端 |
| Notion AI | 已用 Notion 的人 | 无需切换工具、原生 AI 写作助手 | 检索不如专业 RAG、个人版能力受限 | $10/月起 | Notion 云端 |

来源汇总:
- [NotebookLM 2026 Guide — Geeky Gadgets](https://www.geeky-gadgets.com/notebooklm-complete-guide-2026/)
- [Claude Projects vs Custom GPTs — Unmarkdown](https://unmarkdown.com/blog/claude-projects-vs-chatgpt-projects)
- [Obsidian + AI 第二大脑 — AIEII](https://aieii.com/posts/2026-03-27-obsidian-ai/)
- [飞书 AI 知识库 — 飞书官网](https://www.feishu.cn/content/article/7594770730974252246)

### 3.2 老师重点推荐哪个

TODO[转录第 35-45 分钟: 老师明确说"我自己用的是 ___" + 推荐理由]

### 3.3 选型决策树

TODO[转录: 如果老师给了"什么人选什么"的决策建议, 整理成 if-else 列表]

如果老师没明确给, 用行业通用决策树占位:
- 目标是学习吸收 → NotebookLM
- 目标是深度写作/分析 → Claude Projects
- 目标是分发 SaaS 化 → ChatGPT Custom GPT
- 目标是数据主权 → Obsidian + Claude/Ollama
- 目标是团队协作 → 飞书知识问答

---

## 4. 实操步骤 (按场景拆分)

### 4.1 场景一: 学习场景 — 把一本书/一门课变成可对话的导师

TODO[转录第 45-55 分钟: 老师演示的学习场景具体步骤]

骨架步骤 (行业通用, 待替换):
1. 收集源 — TODO[老师演示用的什么书/课]
2. 上传到 NotebookLM/Claude Project
3. 生成总结/思维导图/播客版 — TODO[老师用的具体功能]
4. 提问环节 — TODO[老师演示的 3 个高质量提示词]
5. 答案保存回知识库 (沉淀)
6. 一周后回头复盘 — TODO[老师讲的复盘流程]

### 4.2 场景二: 写作场景 — 让 AI 用你的语料和语气写文章

TODO[转录第 55-65 分钟: 老师演示的写作场景]

骨架步骤:
1. 喂入你过去 10-20 篇代表作 (确立"你的声音")
2. 喂入新主题的素材 (本次要写的内容)
3. TODO[老师的写作提示词模板]
4. 多轮迭代 — TODO[老师讲的迭代次数和方向]
5. 人工最后润色

### 4.3 场景三: 工作场景 — 让 AI 成为你的项目助理

TODO[转录第 65-75 分钟: 老师演示的工作场景]

骨架步骤:
1. 项目语料聚合 — TODO[老师的归档习惯]
2. 周报/月报自动生成
3. 会议纪要 → 待办自动提取
4. 客户问题 → 历史方案匹配
5. TODO[老师独家技巧]

### 4.4 场景四: 创作变现 (生财场景特化)

TODO[转录: 老师作为生财讲师, 一定会讲怎么用知识库赚钱 — 至少 3 条具体路径]

---

## 5. 常见坑与解决方案

| 坑 | 表现 | 解决方案 |
|----|------|---------|
| 语料垃圾进垃圾出 | 答案泛泛、没洞察 | TODO[转录: 老师讲的"什么样的源该删掉"] |
| 跨文档关联不到 | 明明上传了, AI 说找不到 | 切到长上下文模型 (Claude 1M) 或重建索引 |
| 引用幻觉 | AI 编造出处 | NotebookLM 强制引用源, 或用 "请只回答源里有的内容" 锁约束 |
| 一次塞太多源 | 首响应极慢、成本飙 | 分库分主题, 单库聚焦一个领域 |
| 知识不更新 | 半年前的旧答案被反复引用 | TODO[转录: 老师讲的更新频率] |
| 隐私泄露 | 把客户数据/财务数据上传到云端 LLM | 敏感数据走本地 Obsidian + Ollama 方案 |
| TODO[转录: 老师额外提到的坑] | TODO | TODO |

---

## 6. 进阶玩法 (Agent / MCP / 自动化)

### 6.1 从知识库到 Agent

TODO[转录第 90-100 分钟: 老师讲的"知识库 + Agent" 演进路径]

行业方向 (供占位):
- **MCP (Model Context Protocol)**: 让 Claude/ChatGPT 直接连接本地工具与数据源, 无需手动复制粘贴
- **Claude Code + Obsidian**: 让 LLM 直接读写你的 Markdown 库, Karpathy 路线 — 40 万字规模验证有效。([SegmentFault](https://segmentfault.com/a/1190000047707371))
- **n8n / Zapier 自动化**: 把 RSS / 邮件 / 表单 自动入库

### 6.2 飞书智能伙伴 (本地化方案)

2026 年 3 月飞书发布企业级 Agent 平台 aily, 可基于知识库创建"通晓上下文的 Agent 伙伴", 与飞书文档/IM 深度整合。([量子位 — 飞书 Agent](https://www.qbitai.com/2026/03/389311.html))

TODO[转录: 老师是否提到飞书智能伙伴, 如有则替换为老师的演示]

### 6.3 团队级扩展

TODO[转录: 老师讲的"个人库 → 团队库" 演进 — 协作权限/版本管理]

---

## 7. 资源附录

### 7.1 工具清单 (老师推荐)

TODO[转录: 老师在视频里口播的所有工具网址 / 公众号 / GitHub repo, 整理成表]

### 7.2 提示词模板库

TODO[转录: 老师演示用过的所有提示词, 至少 5 条, 完整复制]

### 7.3 推荐阅读 (调研发现的权威资源)

1. [NotebookLM 2026 完整指南 — Geeky Gadgets](https://www.geeky-gadgets.com/notebooklm-complete-guide-2026/) — 第 1、2、3 章引用
2. [Claude Projects vs Custom GPTs — Unmarkdown Blog](https://unmarkdown.com/blog/claude-projects-vs-chatgpt-projects) — 第 3 章对比表来源
3. [Obsidian AI Second Brain Complete Guide 2026 — NxCode](https://www.nxcode.io/resources/news/obsidian-ai-second-brain-complete-guide-2026) — 第 6 章 Obsidian 路线
4. [Karpathy 式 AI 知识库 — SegmentFault](https://segmentfault.com/a/1190000047707371) — 第 2、6 章长上下文方法论
5. [飞书 AI 知识库官方介绍 — 飞书](https://www.feishu.cn/content/article/7594770730974252246) — 第 3、6 章飞书方案
6. [The NotebookLM Workflow That Changed How I Learn — Towards AI](https://pub.towardsai.net/the-notebooklm-workflow-that-changed-how-i-learn-any-technology-373f430a17e5) — 第 4.1 学习场景参考
7. [本地 Ollama + Qwen3 + Obsidian RAG — 知乎](https://zhuanlan.zhihu.com/p/1988979772777337330) — 第 5 章隐私方案

### 7.4 自检清单 (打印贴墙)

TODO[转录: 老师是否给过自检清单, 如无则自拟 10 条放这里]

---

## 附录 A: 关键时间戳索引

> 视频总长 1h50min ≈ 110 分钟。转录完成后, 用以下表格定位老师讲解每个章节的视频位置, 方便复习。

| 主题 | 视频时间 | SOP 对应章节 |
|------|---------|-------------|
| TODO[占位] | mm:ss | 0. 速览 |
| TODO[占位] | mm:ss | 1.1 痛点 |
| TODO[占位] | mm:ss | 1.2 ROI 案例 |
| TODO[占位] | mm:ss | 2. 知识库架构 |
| TODO[占位] | mm:ss | 3.2 工具推荐 |
| TODO[占位] | mm:ss | 4.1 学习场景 |
| TODO[占位] | mm:ss | 4.2 写作场景 |
| TODO[占位] | mm:ss | 4.3 工作场景 |
| TODO[占位] | mm:ss | 4.4 变现场景 |
| TODO[占位] | mm:ss | 5. 避坑 |
| TODO[占位] | mm:ss | 6. Agent 进阶 |
| TODO[占位] | mm:ss | 7. 资源/工具清单 |

---

## 附录 B: 转录填充优先级建议

转录完成后, 按以下顺序填充 (高 ROI 优先):

1. **最高优先级** — 第 3.2 (老师推荐工具)、第 4.x (实操步骤)、第 7.2 (提示词模板) → 这些是最具体可执行的金块
2. **次优先级** — 第 1.2 (ROI 案例)、第 4.4 (变现路径) → 决定读者愿不愿意继续看
3. **低优先级** — 第 1.4 (认知钩子)、第 2.x (架构层) → 行业通用占位已足够, 老师讲法可作为补强

---

## 附录 C: 飞书 docx 转换前检查清单

文档将被推送至飞书 docx, 转换前确认:

- [ ] 所有 `TODO[...]` 已替换为转录实质内容
- [ ] mermaid 图能否被飞书识别 (不行则替换为静态图片或表格)
- [ ] 表格列宽合理, 移动端可读
- [ ] 所有外链已加 `target="_blank"` 等效标记 (飞书自动处理)
- [ ] 配图: 第 2 章架构图、第 3 章工具对比图、第 4 章场景流程图 — 由 main agent 调用画图 skill 生成
- [ ] 关键金句加粗或引用块突出
