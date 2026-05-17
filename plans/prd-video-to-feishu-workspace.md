# PRD: video-to-feishu-workspace

> 由 prd skill 生成. 原计划保存到 `tasks/prd-video-to-feishu-workspace.md`, 因当前在 plan 模式只能写到 plan 文件, 故落到此处。后续 ExitPlanMode 后可移动到正式 tasks/ 目录。

---

## 1. Introduction / Overview

把生财有术"高手领航二: 从零搭建 AI 知识库" (1h50min 视频) 的全部内容, 按讲师本人演示的"AI 知识库 + 知识问答"模式, 实际搭建到用户的飞书账号里。当前已经有一份 SOP docx (https://www.feishu.cn/docx/VedndkpBxoWsGzxdHgbcB6eDnth) 但单文档信息密度太低、视觉无重点、没有 RAG 入口——这个功能要把它扩成一个完整的飞书工作区: 多节点 wiki 知识库 + 视觉强化的核心 docx + 启用的飞书知识问答 + 5 张统一风格流程图。最终把整条流水线打包成可复用 skill `video-to-feishu-workspace`, 未来塞同系列视频 (例如未处理的"高手领航三") 即可一键产出对应工作区。

## 2. Goals

- 把视频 12 个 10 分钟 chunk 的内容拆成 11 个独立 wiki 节点 + 1 个转录原文节点 + 1 个时间戳索引节点, 每节点 ≥ 600 字 frontmatter 完整
- 给现有 SOP docx 加上 5 张 GPT-image-2 生成的统一风格流程图 + 关键术语黄色高亮 (走飞书 OpenAPI block API `text_element_style.background_color=3`)
- 在 SOP docx 和 wiki 空间根节点上启用飞书知识问答, 知识范围绑定到该 wiki 空间, 配置后跑 3 条 smoke test 验证召回
- 打包成 skill `video-to-feishu-workspace`, 接受 mp4 或现成 .txt/.json 输入, 供用户自己未来快速处理同系列视频
- Phase 0 必先出极简测试样品 (1 节点 + 1 图 + 3 高亮) 给用户拍板风格, 再展开全量

## 3. User Stories

### US-001: 探针验证三条关键技术路径
**Description:** As 用户, 我要在投入大块时间前知道 GPT-image-2 是否真能出图、飞书 OpenAPI 是否真能上黄色、wiki 创建权限是否够, 避免做到一半发现走不通。

**Acceptance Criteria:**
- [ ] 探针 1: curl tokenclub `/v1/images/generations` 出一张 256x256 PNG, status 200 + 文件 ≥ 5KB. **失败立即 pause 问用户**.
- [ ] 探针 2: `lark-cli api POST /open-apis/docx/v1/documents/<test_doc_id>/blocks/<block_id>/children` payload 带 `text_element_style.background_color=3`, 飞书 App 实际显示黄色背景. **失败立即 pause 问用户**.
- [ ] 探针 3: `lark-cli wiki spaces create --name "[PROBE-DELETE-ME]"` 返回 space_id 不为空, 创建后立即删. **失败立即 pause 问用户**.
- [ ] 三个探针耗时合计 ≤ 5 分钟.

### US-002: Phase 0 极简测试样品
**Description:** As 用户, 我想在花大块时间生成全部内容前, 先看一份"1 节点 + 1 图 + 3 处高亮" 的最小样品, 决定风格是否要调。

**Acceptance Criteria:**
- [ ] 选 Chunk 2 "知识库 = 外脑" 这一节, 产出 `D:\feishu\生财\test_sample\01_test_node.md` (~800 字, frontmatter 含 source_chunk=2)
- [ ] GPT-image-2 出 `flow_brain_architecture.png` (第二大脑三层架构, 飞书蓝+生财橙 isometric 风格)
- [ ] 飞书建临时 wiki 空间 `[TEST] 高手领航二样品` + 1 个二级节点, 挂上面 docx
- [ ] docx 内 3 处文字 (例如"外脑"、"第二大脑"、"AI 调用") 上黄色高亮
- [ ] 完成后 pause + 把 wiki URL 发给用户检查, 等待反馈才继续

### US-003: 全量内容物料生产
**Description:** As 用户, 我要 11 份 wiki 节点 markdown + 5 张统一风格流程图齐活, 作为后续 wiki 知识库的物料库。

**Acceptance Criteria:**
- [ ] `D:\feishu\生财\wiki_nodes\` 下 11 份 .md, 命名: `00_导读 / 01_为什么搭知识库 / 02_大模型vs Agent / 03_知识库三层结构 / 04_需求判断与边界 / 05_飞书知识问答演示 / 06_案例-生财 / 07_案例-思维模型 / 08_案例-AI / 09_案例-读书 / 10_工具栈-Codex-OB`
- [ ] 每份 ≥ 600 字, frontmatter 必含 `source_chunk`, `timestamp`, `title`
- [ ] `D:\feishu\生财\images\` 下 5 张 PNG, 每张 ≥ 100KB ≤ 1MB, 共享六段式风格基线 prompt
- [ ] 抽样 3 份 .md, 内容真在讲师转录里找得到对应 (random sample check)

### US-004: 飞书 wiki 知识库搭建
**Description:** As 用户, 我想看到一个完整的飞书 wiki 空间, 结构清晰, 13 个节点都挂好。

**Acceptance Criteria:**
- [ ] 创建 wiki 空间 `高手领航二 · AI 知识库工坊`, space_id 落盘到 `D:\feishu\生财\wiki_tree.json`
- [ ] 创建 3 个一级节点 (`📘 课程导读与方法论` / `🧪 讲师演示与案例库` / `🛠 SOP 与工具栈`)
- [ ] 创建 11+2 个二级节点 (US-003 的 11 份 + `📜 转录原文` + `🕒 Chunk 时间戳索引`)
- [ ] 每节点 obj_type=docx, 内容含 heading/paragraph/图片/列表 渲染正常
- [ ] `wiki_tree.json` 13 行记录, 每行 `{title, node_token, obj_token, url}` 齐全

### US-005: SOP docx 视觉强化
**Description:** As 用户, 我希望现有 SOP docx 重点突出, 看起来不像"AI 写的 markdown", 有黄色高亮 + 流程图嵌入。

**Acceptance Criteria:**
- [ ] sop_filled docx 原地改造 (不重新创建), 5 张流程图按章节插入, 每张配 1 行图注 (标题级 3)
- [ ] 每章至少 1 处黄色文字高亮 (`text_color`) + 1 处黄色段落色块 (`background_color`)
- [ ] 高亮密度 ≤ 5 处/页, 不过载
- [ ] 走飞书 OpenAPI block API (`lark-cli api POST ...`), 失败的高亮记 `hl_failed.json` 人工兜底
- [ ] 留 before/after 截图存档 `D:\feishu\生财\screenshots\`

### US-006: 飞书知识问答配置 + smoke test
**Description:** As 用户, 我希望打开 SOP docx 或 wiki 空间能看到知识问答面板, 问 3 条问题确认 RAG 召回工作。

**Acceptance Criteria:**
- [ ] **必须 Playwright headed + 用户扫码** (飞书知识问答无 OpenAPI)
- [ ] 扫码前明确提示用户, 不静默启动浏览器
- [ ] sop_filled docx 和 wiki 空间根节点均开启知识问答开关
- [ ] 知识范围绑定到 `高手领航二 · AI 知识库工坊` 空间
- [ ] 跑 3 条 smoke test (Q1 命中 Chunk 1 大模型/Agent 区分, Q2 命中 SOP 流程, Q3 命中 Chunk 0/11 工具栈), 每条记录截图到 `qa_smoke_test.md`
- [ ] 触发 429 (个人号 1 天 3 次配额耗尽) 时记录但不重试, 写明"次日重试"

### US-007: 打包成 skill `video-to-feishu-workspace`
**Description:** As 用户, 我想把整条流水线打包成可复用 skill, 未来塞同系列视频 (例如高手领航三) 能一键复用。

**Acceptance Criteria:**
- [ ] skill 目录 `D:\AI_\video-to-feishu-workspace.skill\` + 在 `~/.claude/skills/` 建 junction (按 openai-proxy-temp.skill 模式)
- [ ] SKILL.md 含触发词: "把视频上传到飞书" / "视频转飞书知识库" / "处理生财视频" / "feishu video pipeline"
- [ ] `scripts/` 子目录含: `transcribe_chunked.py`, `build_wiki.py`, `generate_images.py`, `highlight_docx.py`, `qa_smoke_test.py`
- [ ] `knowledge/` 三件套 (`user-corrections.md`, `edge-cases.md`, `lessons-learned.md`), 把本次踩坑 (tokenclub 余额 / SenseVoice 切片 / OpenAPI 颜色字段 / 知识问答配额) 全固化
- [ ] CLI 入口接受 `--video <mp4>` 或 `--transcript <.txt|.json>` (可跳过转录)
- [ ] 跑 `python -m video_to_feishu_workspace --transcript "D:\feishu\生财\transcripts\高手领航三.txt" --target-space "高手领航三 · AI 内容表达"` 能复跑全流程 (但本 PRD 不要求实际跑高手领航三, 只要求脚本能起步)
- [ ] **不**为他人使用做大量 setup 文档 — 默认走当前用户配置 (config/base.json, openai-proxy-temp.skill, lark-cli 路径)

## 4. Functional Requirements

- **FR-1**: 系统必须先跑 3 个探针 (tokenclub image / docx OpenAPI 颜色 / wiki create), 任何 1 个失败立即 pause 通知用户, **不自动走兜底**.
- **FR-2**: 系统必须按 Phase 0 → A → B → C → D → E 顺序执行, Phase 0 完成后强制 pause 等用户反馈.
- **FR-3**: 系统必须使用 GPT-image-2 经 tokenclub `/v1/images/generations` 端点生成 5 张流程图, 用六段式 prompt (Subject / Purpose / Style / Composition / Color / Avoid) 锁风格.
- **FR-4**: 系统必须优先走飞书 OpenAPI `text_element_style.background_color` / `text_color` 实现黄色高亮, OpenAPI 失败时通知用户, 由用户决定是否启动 Playwright 扫码兜底.
- **FR-5**: 系统必须用 `lark-cli wiki spaces/nodes/+move` 创建 wiki 空间和节点, 复用 `D:\feishu\scripts\lib\lark_docx_writer.py` 写入内容.
- **FR-6**: 系统必须在 Playwright 扫码前明确通知用户 (`⏸ 请用飞书 App 扫码`), 不静默启动浏览器.
- **FR-7**: 系统必须把所有节点 token / docx URL / 图片 token 落盘到 `wiki_tree.json` 防断点重做.
- **FR-8**: 最终 skill 必须支持 `--video` 或 `--transcript` 两种输入, 现成转录可跳过 1.5h 转录步骤.
- **FR-9**: skill 必须默认走当前用户配置 (config/base.json + openai-proxy-temp.skill), 不强制其他用户配置 setup.
- **FR-10**: 所有产物 (md/png/json) 必须用 UTF-8 编码, 中文路径用双引号包裹 (Windows GBK 安全).

## 5. Non-Goals (Out of Scope)

- **不**重新转录已有视频 (高手领航二.txt 已存在, 直接用)
- **不**生成飞书企业版才有的"细粒度作用域"问答配置 (个人号不支持)
- **不**做完整的 setup 文档让其他人也能用 skill — 用户明确选了"只为我自己用"
- **不**用 Playwright 处理 docx 高亮 (除非 OpenAPI 探针失败)
- **不**自动跑高手领航三 — skill 起步即可, 实际触发由用户决定
- **不**生成视频字幕文件 (srt 已有, 用户不要求其他格式)
- **不**做表情符号 / 图标库 / 自定义字体 (超出"图文并茂"基本要求)
- **不**集成第三方知识库 (Obsidian / Notion / Anytype) — 用户讲座里提了, 但本 PRD 只覆盖飞书

## 6. Design Considerations

- **风格基线**: 飞书蓝 (#3370FF) + 生财橙 (#FFA500), isometric flat 风格, 中文标签, 留白 ≥ 30%, 避免 photorealistic / 3D / drop shadow
- **wiki 结构**: 3 一级板块 (导读 / 案例 / SOP) 让用户日常找东西路径短, 不超过 2 层深度
- **高亮密度**: 每页 ≤ 5 处, 重点术语 (老师反复强调的"外脑"、"积累能力"、"知识囤积"、"五五开"等) 优先
- **复用现有组件**:
  - `D:\feishu\scripts\lib\lark.py` — `_run()`, `LarkError`, `parse_feishu_url()`, `wiki_node_info()`
  - `D:\feishu\scripts\lib\lark_docx_writer.py` — `create_docx`, `append_markdown`, `add_image`, `add_heading`
  - `D:\AI_\openai-proxy-temp.skill\scripts\stream_client.py` — `call_stream()` 模式 (适配 image 端点)
  - `D:\feishu\生财\transcripts\transcribe_chunked.py` — 切片+增量写入 SenseVoice 转录 (skill 复用)

## 7. Technical Considerations

- **飞书 OpenAPI 颜色枚举**: `text_element_style.text_color` 和 `background_color` 接 1-7 枚举 (1=红 / 2=橙 / 3=黄 / 4=绿 / 5=蓝 / 6=紫 / 7=灰), Phase 0 探针验证
- **GPT-image-2 端点**: 只有 tokenclub 配了 `/v1/images/generations`, subgo/codex_local 没有; tokenclub 2026-05-07 曾 522 但有恢复; 探针验证当下状态
- **Playwright cookie 持久化**: 走 `D:\A-ycjg\playwright-data` profile (Phase C 兜底 + Phase D 必用), 扫一次后续复用
- **个人号知识问答 1 天 3 次配额**: smoke test 一次打满, Phase D 跑完不要再让用户试用当天
- **wiki 节点 obj_type=docx**: 新版 docx, 知识问答兼容性最好
- **断点续传**: build_wiki.py / highlight_docx.py 都要写 sentinel 文件防中断重做

## 8. Success Metrics

- Phase 0 用户拍板时间 ≤ 5 分钟 (样品质量够清晰)
- 全量交付 (Phase A-D) 实际耗时 ≤ 8 小时 (估算 7h + 1h 缓冲)
- 飞书 wiki 知识问答 smoke test 3/3 命中 (或 ≤ 1 条 429 配额耗尽但其他正常)
- skill 打包后, 在新 session 输入触发词能被 Skill 工具识别 (Skill list 内显示)
- 用 `--transcript "D:\feishu\生财\transcripts\高手领航三.txt"` 跑 skill, 至少能走到 Phase A (生成物料) 不报错 (即便后面 phase 失败也算 skill 起步成功)

## 9. Open Questions

1. **GPT-image-2 出图质量**: 测试图是否需要多轮迭代 prompt 才能达到"统一风格"? Phase 0 出 1 张就能定调, 还是需要 3 张比对?
2. **OpenAPI 颜色具体字段**: 探针前不确定字段名是 `background_color` 还是 `back_color` 还是要包在 `text_element_style` 里 — 探针验证.
3. **wiki 节点删除策略**: 探针创建的 `[PROBE-DELETE-ME]` 空间和 Phase 0 的 `[TEST]` 空间, 是 Phase 0 结束就删, 还是用户验收后再删?
4. **高手领航三的处理**: 用户明确说"先做二", 但 skill 打包后是顺手处理一遍三验证 skill 可复用, 还是只做 dry-run?
5. **知识库板块结构定制**: 当前用 "课程导读 / 讲师演示 / SOP 工具栈" 3 大板块, 但讲师自己的库是 "生财 / 思维模型 / AI / 读书 / 运营" 5+ 板块 — 是否要切换到讲师风格?

---

## 实现方案 (Phase 划分, 详细技术设计)

### Phase 0 — 测试样品 ⭐ 必经

**产物**:
- `D:\feishu\生财\test_sample\01_test_node.md` (~800 字, Chunk 2 内容)
- `D:\feishu\生财\test_sample\flow_brain_architecture.png`
- 飞书 `[TEST] 高手领航二样品` wiki 空间 + 1 个 docx 节点 (含 3 处黄色高亮)

**关键探针 (FR-1)**:
1. tokenclub `/v1/images/generations` 出 1 张 256x256 测试图
2. `lark-cli api POST .../blocks/.../children` 带 `text_element_style.background_color=3`
3. `lark-cli wiki spaces create --name "[PROBE-DELETE-ME]"` (创建后立即删)

**耗时**: ~1-2h (含探针 5 min + 样品生成 + 上传)

**用户反馈窗口**: 强制 pause, 等用户拍板风格.

### Phase A — 内容物料生产

**产物**:
- `D:\feishu\生财\wiki_nodes\*.md` × 11
- `D:\feishu\生财\images\*.png` × 5

**工具**: Read transcripts/.json + chunk_summaries.md → 手工写; GPT-image-2 六段式 prompt

**耗时**: ~2h (md 撰写 90 min + 出图 15 min + 缓冲)

### Phase B — 飞书 wiki 知识库搭建

**产物**: 1 空间 + 3 一级 + 13 二级节点 + `wiki_tree.json`

**工具**: `lark-cli wiki spaces/nodes/+move` + `lark_docx_writer.py`

**耗时**: ~1.5h (脚本 60 min + 执行 10 min + 缓冲)

### Phase C — docx 视觉强化

**产物**: sop_filled docx 原地改造, 5 张图嵌入 + 黄色高亮密度合理

**工具**: 首选飞书 OpenAPI block API (`lark-cli api POST`), Playwright 兜底

**耗时**: OpenAPI 路径 ~1.5h / Playwright 路径 ~2h

### Phase D — 知识问答配置

**产物**: docx 和 wiki 空间根节点启用知识问答, `qa_smoke_test.md` 3 Q/A + 截图

**工具**: Playwright headed + 用户扫码 (必须)

**耗时**: ~1.5h (脚本 60 min + 扫码+执行 30 min)

### Phase E — 打包 skill

**产物**: `D:\AI_\video-to-feishu-workspace.skill\` 全套 (含 SKILL.md / scripts / knowledge / templates) + `~/.claude/skills/` 下 junction

**工具**: cp + refactor + 写 SKILL.md (触发词 + 工作流)

**耗时**: ~1.5h

---

## 全局风险

1. **tokenclub 余额** (Phase 0 探针即验) → 失败时不自动退 Mermaid, 询问用户充值 vs 切方案
2. **OpenAPI 颜色字段** (Phase 0 探针即验) → 失败时不自动退 Playwright, 询问用户扫码意愿
3. **飞书前端改版** (影响 Phase D 知识问答) → Playwright 选择器优先 aria-label/data-testid, 留手动 SOP 截图兜底

## 执行顺序与并行

- **必须串行**: 0 → A → B → C → D → E
- **可并行**:
  - Phase A 内部: md 撰写 + 图生成 (节省 20 min)
  - Phase B 与 C 的脚本编写阶段 (但执行必须 B 先)

## 关键文件 (复用 / 新建)

**复用**:
- `D:\feishu\scripts\lib\lark.py`
- `D:\feishu\scripts\lib\lark_docx_writer.py`
- `D:\feishu\生财\chunk_summaries.md`
- `D:\feishu\生财\transcripts\高手领航二.{txt,json}`
- `D:\AI_\openai-proxy-temp.skill\scripts\stream_client.py`

**新建**:
- `D:\feishu\scripts\build_wiki.py`
- `D:\feishu\scripts\highlight_docx.py`
- `D:\feishu\scripts\generate_images.py`
- `D:\feishu\scripts\qa_smoke_test.py`
- `D:\feishu\生财\wiki_nodes\*.md` × 11
- `D:\feishu\生财\images\*.png` × 5
- `D:\feishu\生财\wiki_tree.json`
- `D:\AI_\video-to-feishu-workspace.skill\` 整个 skill

## Verification (端到端测试)

1. **Phase 0 验收**: 用户能在飞书 App 看到 `[TEST]` wiki 节点 + 黄色高亮 docx + 流程图; 三个探针报告全 ✅
2. **Phase A-D 全量验收**: 13 个 wiki 节点齐全 + sop_filled docx 视觉强化 + 知识问答 3 条 smoke test 通过 (或 ≤ 1 条 429)
3. **Phase E skill 验收**: 在新 session 输入"处理生财视频"触发, skill 起步; 用 `--transcript 高手领航三.txt` 跑能到 Phase A 不报错

---

## Checklist (PRD skill 自检)

- [x] 已问 4 个选项式澄清题, 用户全部回答
- [x] 把用户答案 (极简样品 / 只我自己用 / 接受 .txt 跳过转录 / 失败立即停下) 融入到 FR/Non-Goals/Stories
- [x] User stories 颗粒清晰 (US-001 ~ US-007), 每个独立可交付
- [x] FR 编号清晰且 unambiguous
- [x] Non-Goals 明确定边界
- [x] **本应** 保存到 `tasks/prd-video-to-feishu-workspace.md`, 但 plan 模式下落到 plan 文件; 后续 ExitPlanMode 后可移动
