# 视频 → 飞书 wiki 知识库 自动化流水线

> 这是 `D:\feishu\` 项目的第二个子系统。第一个是飞书提醒中心 (见 `README.md`)。两者共享 `scripts/lib/lark.py` 这个 lark-cli wrapper。

## 用途

把中文付费讲座视频 (mp4) 一键转化为完整的飞书 wiki 知识空间, 含:

- 11 个结构化节点 (按板块分一级/二级)
- 5 张 GPT-image-2 生成的统一风格 isometric 流程图
- 关键术语黄底红字高亮 (叁斤博主样式)
- 飞书知识问答 (RAG) 自动启用
- SOP docx 视觉强化

实测: 1h50min 中文讲座 (生财有术·高手领航二《从零搭建 AI 知识库》主讲三金) 全自动产出 ~5,000 字结构化知识库 + 5 张高清图 + 黄高亮重点。

## 视频流水线相关脚本

```
scripts/
├── lib/lark_docx_writer.py        飞书 docx 写入 helper (create/append/add_image)
├── build_wiki_v2.py               Phase B: 搭建 wiki 知识库 (含 stdin fix)
├── highlight_docx.py              黄高亮助手 (v2 XML span)
├── push_test_sample.py            Phase 0 样品推送
├── push_v2_sample.py              v2 样品推送
└── phase_c_visual_enrich.py       SOP docx 强化 (5 图 + 高亮)

生财/
├── wiki_nodes_v2_5/               11 份 XML (叁斤样式 + 适度 emoji)
├── images/                        5 张流程图 PNG
├── chunk_summaries.md             12 chunk 块摘要
├── sop_filled.md                  SOP 完整文本 (推到飞书前的源)
├── sop_skeleton.md                SOP 骨架
├── wiki_tree_v2.json              wiki 节点 token + URL 索引
└── generate_images_v2.py          GPT-image-2 出图脚本

plans/
└── prd-video-to-feishu-workspace.md   完整 PRD (9 用户故事 + 10 FR)
```

## 可复用 skill

`D:\AI_\video-to-feishu-workspace.skill\` 是本仓库精简版打包, 在 `~/.claude/skills/` 通过 junction 注册。触发词: "把视频上传到飞书" / "视频转飞书知识库" / "处理生财视频"。

## 关键技术点 (踩坑记录)

1. **Windows 命令行截断**: lark-cli `--content <长 XML>` 含中文/emoji 被截断, 必须走 stdin (`--content -` + `subprocess.run(input=xml)`)。
2. **HERMES_HOME 幽灵**: 用户 env 含坏路径会触发 lark-cli 报错, 所有 subprocess 调用前 `env.pop("HERMES_HOME", None)`。
3. **funASR > whisper (CPU 中文长音频)**: SenseVoiceSmall + FSMN-VAD RTF 0.97x (107 min 跑 1h50 audio), whisper-large CPU 要 7-12h 不实用。
4. **v2 XML 颜色规范**: `<span text-color="rgb(216,57,49)" background-color="rgba(255,246,122,0.8)">word</span>` 在新建 wiki 节点 docx 生效, 老 v1 docx 不支持 inline span。
5. **gpt-image-2 > image-1**: 质量高, 1024x1024 出图 ~15-65s/张 (3 worker 并行 5 张 ~2.8 min)。

## 已知限制

- 飞书个人号知识问答 1 天 3 次配额
- SOP docx (v1 创建) 不接受 inline span 颜色, 高亮只在 wiki 节点生效
- 转录原文超 25K 字一次推送会触发 stdin 限制, 需分段

## 输入

- mp4 — 从零起步, 跑全转录 (~107 min wall for 1h50 audio)
- .txt / .json — 跳过转录, 直接走 SOP 提炼 + 飞书推送

## 输出

- 飞书 wiki 空间 (3 一级 + 11 二级节点 + 1 转录原文节点)
- SOP docx (含 5 张图 + 重点术语索引段)
- 本地 `wiki_tree_v2.json` (token + URL 索引)
- 转录三件套 .txt/.srt/.json (已 gitignore, 本地保留)
