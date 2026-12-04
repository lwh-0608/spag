# 发布物料回传：线程绑定 + 当天补发 + 发布回执

> 2026-12-04 · 来源需求（Feishu 话题线程 `omt_1877c34105cfdb98`）：
> 「今天的发布物料没有传回本线程，我需要这个功能解决掉，然后传到本线程。」
> 线上落点：`~/.dsh/state/superagent/xhs-automation/`（不是 git 仓库，源码改动归档在
> 本目录 `files/`）。

## 现象与根因

| 现象 | 证据 | 根因 |
|---|---|---|
| 新线程里要物料，线程里什么都没有 | 13:11 线程只有需求 + 两条接单，物料没出现 | `notify.thread_message_id` 写死为 `om_x100b7e2175aa7d34c1c05571b003265`（12-03 19:34 的另一条线程根消息），所有 `reply_in_thread` 回传都进旧线程 |
| 今天 09:30 该有的物料没有生成 | `content/daily/2026-12-04/` 不存在，`data/content.out` 停在 12-03 18:24 | 每日物料 daemon（`daily_content.py --watch`）没有守护，进程死了就没人跑 |
| 回传失败没人知道 | `Notifier.send_thread` 只 `print` 一句，不落日志、不回落 | 线程回送没有重试 / 兜底 / 审计 |
| 发布回执不落盘 | `data/publish_receipts.jsonl` 不存在 | `produce.py --publish` 只发主群通知，失败/链接没记录，补发时无凭据 |

## 修了什么

1. **线程目标解析** `xhs/thread_target.py`
   顺序：`--thread` 显式 > `XHS_THREAD_MESSAGE_ID` > `data/thread_target.json`
   （用户在线程里说话时写入）> `config.yaml` 兜底。状态 24h 过期回落，
   不会永远往一条已经结束的线程里发；`omt_` 线程 id 不会被误当回复目标。
2. **线程回送** `xhs/notify.py`
   `send_thread(text, thread_id, image, idempotency_key)`：支持动态目标、图片、
   重试一次、失败落日志并回落主群（消息不静默丢）；新增 `echo_event()` 统一
   「平台 / 标题 / 状态 / 链接」结构化回执。
3. **物料回传 + 回执** `xhs/publish_echo.py`、`scripts/echo_publish.py`
   按天回传：开篇（日期/条数/平台/状态）→ 每条（标题+正文+配图+平台+回执）
   → 收尾。已回传条目写 `content/daily/<date>/echo-state-*.json` 幂等跳过；
   `--thread` 绑定目标、`--force` 重发、`--dry-run` 预览、缺物料自动补生成。
   发布回执落 `data/publish_receipts.jsonl`（成功记链接，失败记原因）。
4. **发布即回执** `scripts/produce.py`
   每篇发布后写回执，并把同一条回执回到当前线程；失败也报原因。
5. **任务通道线程化** `scripts/feishu_taskd.py` + `xhs/feishu_bot.py`
   线程里派下来的任务/消息，受理回执与最终结果都回到原线程，并顺手把该线程
   记为后续回传目标——这样「下次在新线程里要物料」不需要人工改 config。
6. **每日物料守护** `deploy/com.jfc.xhs-daily-content.plist`
   每天 09:30 由 launchd 跑 `daily_content.py --count 1`，不再依赖手起的
   `--watch` 常驻进程。

## 追加一轮：旧物料 → 重做新物料（同日 13:19）

13:14 回传的物料被指出是「旧物料」：`daily_content` 按日期序号轮换角度，12-04
选中的角度与 12-03 已发过的完全相同（海报字节都一样），本质是缓存复用。

修法：

- `recent_used(days=7)`：生成前扫 `content/daily/*/manifest.json`，最近用过的
  title/hook 不再选；本次输出目录排除在外（重做时不会把自己上一版当「用过」）。
- 角度不够时 `variant_of()` 换说法（新 hook/新开场/新标题），仍不够才允许重复。
- 新增角度「第一次来 / FIRST TIME?」（社恐友好），并给成人场标 `audience: adult`，
  青年场物料优先，不把成人场混进 18-22 招募。
- `daily_content --out-dir/--no-push`：可把重做物料写到独立目录、只生成不回传，
  再由 `echo_publish --manifest/--label` 控制回传文案（避免同一份发两遍）。
- 修 `send_thread`：文字 + 图片一条消息只能带一种，之前图片会把文字吞掉；
  现在分两条发。

重做物料（2 条，13:20 已回本线程）：

| 序号 | 标题 | 海报 | 文案要点 |
|---|---|---|---|
| 1 | 南沙英语讨论角｜18-22岁 免费 | `content/daily/2026-12-04-fresh/poster-1.png` | 不教语法；每周一场 90 分钟；限 15 人；完全免费 |
| 2 | 第一次来英语角，紧张很正常 | `content/daily/2026-12-04-fresh/poster-2.png` | 先听也行；卡住说中文；15 人没人被落下；不用准备 |

回传消息 id：开篇 `om_x100b7e1094e3dca0b0ff3f8a6ff58b3`、条目 1 文案
`om_x100b7e1094f2c0a8cf9a23a6af65231` + 图 `om_x100b7e1094ac08b0cffa60dbb3bdbed`、
条目 2 文案 `om_x100b7e1094bcfca4cd0d13b42951a1c` + 图
`om_x100b7e10945c58a0b0b873ada5f9322`、收尾 `om_x100b7e10946c7ca4b3469cd697a4389`。

## 本线程的补发证据

线程 `omt_1877c34105cfdb98`（根消息 `om_x100b7e10f64fb0acc348779aec29aef`）：

| 时间 | 内容 | 消息 id |
|---|---|---|
| 13:11 | 需求（修复前，线程内无物料） | `om_x100b7e10f64fb0acc348779aec29aef` |
| 13:14 | 今日物料：海报 | `om_x100b7e108f3a98b4b3c276372644a0b` |
| 13:14 | 今日物料：文案（大学生和刚毕业的，这场适合你） | `om_x100b7e108ccf3ca8b3427977e611899` |
| 13:14 | 物料收尾（「复制文案 + 保存图片，手动发布」） | `om_x100b7e108d74c4acb0e17eefbcdfdb7` |
| 13:16 | 修复说明 + 今日物料状态/回执规则 | `om_x100b7e1084e060a0b082ff9b6c6d949` |

- 13:14 的两份重复来自两次手动触发（13:13、13:14 各跑一次 `daily_content --count 1`）；
  幂等状态文件已让后续补发不会重复，同一物料不会刷第三遍。
- `data/thread_target.json` 已绑定本线程，之后 `produce.py` 的发布回执默认回这里。
- 今日物料 1 条，发布状态「待发布」：排期 20:30 小红书主帖；发布后回执自动回线程。

## 测试

```
# 新增：24 项（线程解析优先级 / TTL / 线程回送命令 / 文图分条 / 失败回落 / 物料包 / 幂等 / dry-run）
python3 tests/test_publish_echo.py

# 回归（线上项目目录执行）
python3 tests/test_offline.py        # 59 通过
python3 tests/test_cs.py             # 全绿（含「平台回复回送飞书线程」）
python3 tests/test_quality_gates.py  # 27 通过
python3 tests/test_facts.py          # 43 通过
python3 tests/test_repeat.py         # 22 通过
python3 tests/test_comment_loop.py   # 11 通过
```

回归现状：`tests/test_platforms.py` 101/101（并行改动同步了 douyin 的 verified 断言）。

## 并行后续（2026-12-04 16:09）

同一时段另一条工作线把物料生产升级成了 `scripts/pipeline.py`（design 配色/版式 +
第三视角审批），并新增 `com.jfc.xhs.pipeline`（每天 10:00）、`com.jfc.xhs.daily-report`
（21:00 日报）。本目录 `files/scripts/daily_content.py` 已同步到 16:09 线上版，
其中包含对本文档最初变体文案的两处修正：

- 「再聊一次」变体写了「上次没聊完的话题 / 换一批人接着聊」，但青年场是首期还没开过，
  属于编造——已删除该变体。
- `pick_angles` 改为按 `audience` 过滤（此前排序在池子空时仍会选到成人场），
  并让 `build_body` 只输出硬信息（18-22 岁｜限 15 人｜免费｜每周一场 + 地址 + CTA）。

`pipeline.py` 复用本改动的 `thread_target.resolve` / `Notifier` / 物料包结构，
16:09 的真实回传已落在本线程（消息 `om_x100b7e131a958d0cb31e3423f3598c8` 等）。

## 部署与回滚

- **不要同时加载两个每日物料任务**：线上已由 `com.jfc.xhs.pipeline`（10:00）承接；
  本目录的 `com.jfc.xhs-daily-content.plist`（09:30）只在没有 pipeline 时作兜底，
  二者同时启用会一天生成两套物料。
- 本目录 `files/` 是源码归档；部署时只覆盖对应文件，不要整目录覆盖线上更新版本。
- 回滚：`launchctl unload ~/Library/LaunchAgents/com.jfc.xhs.pipeline.plist`（如启用）；
  删除 `data/thread_target.json` 即回落到 `config.yaml` 的线程目标；
  `data/publish_receipts.jsonl`、`content/daily/<date>/echo-state-*.json` 为新增
  记录文件，删掉不影响发布。
- 回滚：`launchctl unload ~/Library/LaunchAgents/com.jfc.xhs-daily-content.plist`；
  删除 `data/thread_target.json` 即回落到 `config.yaml` 的线程目标；
  `data/publish_receipts.jsonl`、`content/daily/<date>/echo-state-*.json` 为新增
  记录文件，删掉不影响发布。
- `config.yaml` 的 `thread_message_id` 由并行修复改成今天这条线程；本改动把它降级
  为「兜底」，主路径是状态文件/显式参数。
