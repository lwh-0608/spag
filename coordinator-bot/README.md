# 协调机器人（coordinator-bot）

飞书里一个**管人、也管别的机器人**的机器人：群成员发一句话目标，它拆任务、
按各自技能和在手负载分配、@ 到具体的人或机器人；碰到对外、花钱、拍板这类事，
它先把授权卡片发给 Levi，批了才派下去。任务全程有编号、可回报、会自动催。

> 状态：**已在本机常驻运行**（launchd `com.levi.coordinator-bot`，长连接已建立），
> 86 项单测全绿；真实配置在 `config.yaml`、凭证在 `deploy/coordinator-bot.env`
> （两者都已 gitignore）。部署步骤见 `docs/SETUP.md`。

## 一轮完整的协调长什么样（持续跟进，不是一次性交付）

```
Levi：/计划 把青年英语角这周推进到报名上线
机器人：📥 收到：把青年英语角这周推进到报名上线
        已建 6 条任务：T-56 … T-61
        其中 4 条等你拍板（卡片在上），2 条已直接派下去。
        我会持续跟进：没动静催执行人，逾期才找你；做完我自动验收关闭。

       （机器人自己往下跑，不再打扰他）
       · 派给机器人后 15 分钟没 /ack → 自动重发，最多 2 次
       · 两次不接 → 任务转「阻塞」并升级：换人 / 自己做 / 砍掉
       · 8 小时没动静 → 催执行人；催两次仍没进展才升级
       · 逾期 → 先催执行人

执行人：/ack T-57 接单 → /done T-57（机器人自动验收关闭，不认可可 /reopen）
```

核心区别：**验收与审查由机器人收口**，Levi 只在「要不要做 / 选哪个方案 / 批不批预算」时被打扰。

想看实际输出（不连飞书、不发任何消息）：

```bash
python3 scripts/simulate.py
```

## 为什么它能「驱动其他机器人」

配置里的 `bots` 支持三种接法，按优先级取第一个可用的：

| 方式 | 适用 | 机器人怎么收到 |
|---|---|---|
| `open_id` | 自建应用机器人 | 群里 @ 它，正文带任务号与回报指令 |
| `dispatch_url` | 我们自己写的机器人 | POST 任务 JSON（可选 HMAC-SHA256 签名） |
| `webhook_url` | 群自定义机器人（webhook） | 以它自己的身份发一条文本消息 |

`dispatch_url` 的 payload：

```json
{
  "task_id": "T-1203-02", "title": "整理回访名单和报表",
  "detail": "...", "priority": "P1", "est_hours": 1.5,
  "due": "2026-12-04T02:00:00+00:00", "acceptance": "...",
  "approval_id": "AP-1203-01",
  "reply": {"ack": "/ack T-1203-02", "done": "/done T-1203-02"},
  "signature": "…64 位 hex（设了 COORDINATOR_DISPATCH_SECRET 才带）",
  "ts": 1796266899
}
```

## 岗位与接单方式（`role` / `ack_mode`）

名册是派发规则的唯一来源：每个 bot 写清 `role`（岗位）与 `ack_mode`（怎么确认接单）。

| ack_mode | 含义 | 巡检怎么做 |
|---|---|---|
| `ack` | 执行位，收到任务回 `/ack T-xxx` | 15 分钟没回执重发，两次不接转「阻塞」并升级 |
| `ticket` | 工单制机器人，回「已接单 <工单号>」 | 不做分钟级催办；8 小时没动静才跟进 |
| `manual` | 人工/系统转交位（没有 /ack 或工单回执协议） | 不自动派发，也不计「未接单」 |
| `channel` | 只发不收的发信/通知通道（webhook、告警推送） | 不接任务，不自动派发，也不计「未接单」 |

`manual` 的机器人照常出现在 `/岗位` 与名册里，但 planner 不会把任务自动派给它；
`/改派` 到它也只会提示「请人工 @ 或转发」。当前群的岗位表见 `docs/ROLES.md`。

## 目录

```
src/coordinator/
  config.py        配置加载与校验（secret 只从环境变量读）
  models.py        Task / Approval / PlanResult
  store.py         SQLite：任务、授权、事件幂等、周期
  policy.py        哪些任务必须等 Levi 授权（纯函数，好审计）
  planner.py       LLM planner + 规则 planner（LLM 输出逐项校验）
  dispatcher.py    消息/卡片渲染、@ 提及、机器人下发
  engine.py        计划 → 授权 → 派发 → 回报 → 巡检 的主闭环
  scheduler.py     每日播报 / 巡检 / 周报
  transport.py     Transport 协议 + DryRun（测试与演练用）
  transport_lark.py 唯一 import lark_oapi 的地方（长连接 + OpenAPI）
  bot.py           进程入口（含 --selfcheck / --demo）
  demo.py          离线演练剧本
docs/SETUP.md      开放平台建应用、权限、事件订阅、取 ID、部署、排障
deploy/            launchd plist 与 env 样板（只有占位值）
tests/             86 项单测（不联网、不写真实库、不需要 SDK）
```

## 本地验证

```bash
python3 -m unittest discover -s tests -t tests      # 86 项
python3 scripts/simulate.py                          # 演练：计划→授权→派发→回报→巡检
```

测试跑的是 `DryRunTransport` + 内存 SQLite：不发消息、不碰真实库。

## 上线三步

1. **建应用**：开放平台创建企业自建应用，开权限、订阅事件（长连接）。
   逐条步骤与权限名见 `docs/SETUP.md` 第一～五章。
2. **写配置**：`cp config.example.yaml config.yaml` 填群号、成员、机器人；
   Secret 只放环境变量（`deploy/coordinator-bot.env`，`chmod 600`）。
3. **启动**：`python -m coordinator.bot --selfcheck` 先验证凭证/权限，
   再 `python -m coordinator.bot` 常驻；launchd 模板见 `deploy/`。
   本机实际用的是 `scripts/run.sh`（source env 文件后 exec），由 launchd 拉起。

## 授权规则（`policy.py`）

命中任意一条就不自动派发，改发授权卡片给 `policy.owner_open_id`：

- 任务类型属于 `require_approval_kinds`（默认 `decision` 拍板类、`external` 对外类）；
- `P0` 优先级；
- 预估工时 > `max_auto_hours`（默认 4h）；
- 标题/详情/验收里出现 `risky_keywords`（对外、客户、报价、合同、付款、工资…）；
- 出现金额（`¥`、`元`、`预算`…）。

只有 Levi 本人点按钮才算数：其他人点会收到「未被采纳」，任务状态不变；
超时（默认 240 分钟）先提醒一次，两倍时间后转「过期」，不会偷偷派发。

## 群里的命令

| 命令 | 作用 |
|---|---|
| `@我 帮 <目标>` / `/计划 <目标>` | 转给总组长拆解与分工（值班秘书模式下不自己拆） |
| `/岗位` | 群岗位名册：谁拍板、谁执行、谁只记录，以及各自怎么接单 |
| `/状态` | 在手任务与各人负载 |
| `/改派 T-xxxx 岗位key` | 把没做完的任务改派给别的岗位（仅 CEO / 总组长） |
| `/今日计划` | 早上播报（只提醒，不重复造任务） |
| `/授权` | 待授权清单 |
| `/批准 T-xxxx` / `/驳回 T-xxxx 原因` | 处理决策（仅 owner） |
| `/ack` `/done` `/block T-xxxx 原因` | 任务回报（ack 即接单） |
| `/reopen T-xxxx` | 不认可自动验收，重开任务 |
| `/清空` | 把在手任务全部归档，重新开始 |
| `/暂停` `/恢复` | 停/开巡检与定时任务 |
| `/帮助` | 命令说明 |

## 设计取舍

- **LLM 不是必需品**：`llm.enabled: false` 时规则 planner 按技能命中 + 负载分配；
  开 LLM 后它的输出仍逐项校验（名册、枚举、时长、数量），全部不合规则回退规则 planner。
  最坏结果是「计划朴素」，不会是「乱派任务」。
- **事件幂等**：飞书会重投事件，`store.claim_event` 用主键去重，一条消息只规划一次。
- **先落库再派发**：任何一步失败，任务记录都在，不会凭空消失。
- **授权不可绕过**：`handle_card_action` 先校验操作人身份，再谈动作；
  非 owner 的操作只回 toast，不改任何状态。
- **不用轮询**：长连接（WebSocket）收事件，不需要公网回调地址。

## 还没做的

- 跨群同步：每个群独立计划，暂不做全局排期；
- 任务依赖图：现在是平铺任务 + 优先级，没有 DAG 排程；
- LLM 只用于「拆任务与分配」，不生成对外文案。
