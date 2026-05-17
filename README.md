# 飞书提醒中心 — Feishu Reminder Hub

> Windows 上的个人提醒系统:飞书多维表格作为数据源,本地后台每分钟扫描,
> 到点的事项由飞书机器人私聊推送给你。支持一次性 + 周期性重复规则。

## 目录结构

```
D:\feishu\
├── README.md                    本文件
├── config\
│   └── base.json                Bitable 标识 + 你的 open_id(脚本自动写)
├── scripts\
│   ├── 00_authorize.cmd         授权助手(token 过期或要新 scope 时跑)
│   ├── 01_bootstrap.py          初始化:建 Bitable + 字段 + 视图
│   ├── 02_install_daemon.py     【推荐】无需管理员,装常驻 daemon + 开机自启
│   ├── 99_uninstall_daemon.py   卸载 daemon
│   ├── 02_install_task.py       【需要管理员】注册 Windows 计划任务(每分钟)
│   ├── 99_uninstall_task.py     卸载计划任务
│   ├── reminder_daemon.py       常驻进程,每分钟唤起一次 reminder_tick
│   ├── reminder_tick.py         单次调度逻辑(daemon 内部循环或计划任务调用)
│   ├── gen_template.py          生成 Excel 模板
│   ├── import_excel.py          Excel → Bitable 批量导入
│   ├── smoke_test.py            端到端烟测
│   ├── test_recurrence.py       重复规则推进验证
│   ├── probe_format.py          调试用:看一条记录的真实字段格式
│   ├── fields_schema.json       8 字段 schema 定义
│   └── lib\
│       ├── lark.py              lark-cli 调用封装
│       ├── recurrence.py        重复规则 → 下次提醒时间
│       └── card.py              飞书文本消息渲染
├── template\
│   └── reminder_template.xlsx   导入模板(5 行示例 + 字段说明)
└── logs\
    └── YYYY-MM-DD.log           调度器每日日志
```

## 快速开始

### 1. 首次安装

```cmd
REM A. 补授权(只有第一次,或要加新 scope 时)
D:\feishu\scripts\00_authorize.cmd

REM B. 创建 Bitable + 字段 + 视图
python D:\feishu\scripts\01_bootstrap.py

REM C. 端到端烟测(插一条 30 秒前到期的记录,看消息能否发出 + 状态翻转)
python D:\feishu\scripts\smoke_test.py

REM D. 启动调度器(选 D1 或 D2)
REM   D1. daemon 模式(推荐,无需管理员)
python D:\feishu\scripts\02_install_daemon.py

REM   D2. 计划任务模式(更稳但需要管理员 cmd)
python D:\feishu\scripts\02_install_task.py
```

> **daemon vs 计划任务怎么选?** daemon 是一个 pythonw 后台进程,
> 装在 Windows 启动文件夹,登录时自动起,每分钟跑一次 tick。占内存 ~15MB,
> 不需要 admin。计划任务是 Windows 原生调度,更"系统级",但 Win11 默认
> 需要管理员才能创建——你得在 elevated cmd 里跑安装脚本。两者功能等价,
> daemon 对个人用户更轻便,**推荐**。

### 2. 日常使用

**直接在飞书 App 操作多维表格**(推荐):

打开 `config\base.json` 里的 `base_url`,在飞书 App 里新增/修改记录即可。
分钟级到点后,机器人会私聊你。

**或者用 Excel 批量导入**:

```cmd
REM 把你的数据填到 template\reminder_template.xlsx 后:
python D:\feishu\scripts\import_excel.py

REM 或导入自定义路径:
python D:\feishu\scripts\import_excel.py D:\my_reminders.xlsx --dry-run
python D:\feishu\scripts\import_excel.py D:\my_reminders.xlsx
```

## 8 个字段

| 字段 | 类型 | 说明 |
|------|------|------|
| 事项名称 | 文本(主字段) | 必填 |
| 提醒时间 | 日期时间 | 必填,格式 `YYYY-MM-DD HH:mm:ss` |
| 状态 | 单选 | 未提醒 / 已提醒 / 已完成 / 已忽略 |
| 备注 | 多行文本 | 可空 |
| 分类 | 单选 | 学习 / 工作 / 生活 |
| 优先级 | 单选 | 高 / 中 / 低 |
| 重复规则 | 单选 | 一次性 / 每日 / 每周一 / 每月1号 / 自定义RRULE |
| 自定义RRULE | 文本 | 仅当"重复规则=自定义RRULE"时填 |

## RRULE 例子

| 写法 | 含义 |
|------|------|
| `FREQ=DAILY` | 每天 |
| `FREQ=DAILY;INTERVAL=2` | 每两天 |
| `FREQ=WEEKLY;BYDAY=TU,TH` | 每周二、周四 |
| `FREQ=WEEKLY;BYDAY=MO,WE,FR` | 每周一三五 |
| `FREQ=MONTHLY;BYMONTHDAY=15` | 每月 15 号 |
| `FREQ=MONTHLY;INTERVAL=3` | 每 3 个月 |

支持的 `BYDAY` 值:`MO TU WE TH FR SA SU`。

## 维护

### 看调度器最近在干嘛

```cmd
type D:\feishu\logs\daemon.log       REM daemon 启停日志
type D:\feishu\logs\2026-05-12.log   REM 每分钟 tick 详情
```

### 立刻触发一次(不等下一分钟)

```cmd
python D:\feishu\scripts\reminder_tick.py
```

### 看 daemon 还在不在

```cmd
type D:\feishu\logs\.daemon.pid       REM PID
tasklist /FI "PID eq 上面的数字"
```

### 卸载

```cmd
REM daemon 模式:
python D:\feishu\scripts\99_uninstall_daemon.py

REM 计划任务模式:
python D:\feishu\scripts\99_uninstall_task.py
```

### token 过期或要加 scope

```cmd
D:\feishu\scripts\00_authorize.cmd
REM 或自定义 scope:
D:\feishu\scripts\00_authorize.cmd "calendar:calendar.event:create task:task:write"
```

## 故障排查

| 症状 | 排查 |
|------|------|
| 没收到飞书消息 | 1) 看 `logs\<日期>.log` 是否有 [FAIL] 行;2) `lark-cli auth status` 看 token 是否过期 |
| `missing required scope` | 跑 `00_authorize.cmd` 增量授权 |
| 状态翻成"已提醒"但没收到消息 | 检查飞书 App 的免打扰 / 通知设置 |
| 计划任务一直不跑 | `schtasks /Query /TN FeishuReminderHub /V /FO LIST` 看 Last Result,0 = ok |
| 时间不到却收到 | 检查 PC 时钟和飞书时钟是否一致 |
| Excel 导入失败 | 跑 `import_excel.py --dry-run` 看校验错误;失败明细在 `logs\import_failures_*.csv` |

## 不在 v1 范围(后续可扩展)

- **卡片按钮回调**:点"完成"自动写回状态。需要本地 webhook + 内网穿透
- **同步到飞书日历**:每条 Bitable 记录同步建一个日历事件
- **每日早 8 点汇总卡片**:一次性发当日所有任务
- **多人提醒**:按记录的"负责人"字段动态分发
- **发到微信**:需要 WxPusher 或 Server酱 中转
