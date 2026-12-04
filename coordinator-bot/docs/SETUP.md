# 协调机器人 开通与部署手册

本文覆盖从零到「本机常驻跑起来」的完整步骤：开放平台建应用 → 开权限 → 长连接订阅事件 →
发布上线 → 群里加机器人 → 取三个 ID → 写配置 → 接 LLM → launchd 常驻 → 排错。

**这是独立的企业自建应用**，不是现有的 `cli_xxxxxxxxxxxxxxxx`（那是本机 lark-cli 现在绑定的应用）。
两个应用凭证不通用、权限不共享、`open_id` 空间也不共享——见第五章的红框。

术语与占位符统一如下，全文只用这几个：

| 占位符 | 含义 | 长什么样 |
|---|---|---|
| `APP_ID` | 协调机器人应用的 App ID | `cli_xxxxxxxxxxxxxxxx` |
| `APP_SECRET` | 同上应用的 App Secret | 只进环境变量，绝不进 git |
| `CHAT_ID` | 常驻目标群 `chat_id` | `oc_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| `OWNER_OPEN_ID` | Levi 在**本应用**下的 `open_id` | `ou_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| `LLM_BASE_URL` | OpenAI 兼容接口 base_url | `https://api.example.com/v1` |
| `LLM_MODEL` | 模型名 | `[MODEL_NAME]` |
| `LLM_API_KEY` | 模型 key | 只进环境变量 |
| `[REPO]` | 仓库根目录绝对路径 | `/Users/<you>/src/spag` |
| `[HOME]` | 本机用户主目录绝对路径 | `/Users/<you>` |

---

## 一、在开放平台创建应用

1. 打开 <https://open.feishu.cn/app>（用管理员或开发者账号登录同一个租户）。
2. **创建企业自建应用** → 名称填「协调机器人」，描述写「群内协调：LLM 做计划、@ 人分派任务、重要决策等群主批准」。
   图标随便选一个，创建后可在「凭证与基础信息」里改。
3. 进入应用 → **凭证与基础信息**，抄下两样东西：
   - **App ID** → 记为 `APP_ID`
   - **App Secret** → 记为 `APP_SECRET`（点「重置」可以换一个新的）

   > `APP_SECRET` 只放本机环境变量 / `deploy/coordinator-bot.env`（`chmod 600`），
   > 不写进 `config.yaml`、不写进 plist、不提交 git。代码侧 `config.py` 就是这么设计的：
   > `config.yaml` 里只有 `app_secret_env`（指向环境变量名），secret 本身只从 `os.environ` 读。

4. 顺手在 **应用功能 → 机器人** 里确认「机器人」能力已启用（新建应用默认需要手动开启这一项，
   否则后面群里加不了机器人）。

---

## 二、开通权限（scope）

位置：应用 → **权限管理** → 搜索 scope 名 → 勾选 → 「批量开通」。

下面每一条都对着官方文档核实过（依据见文末「核实来源」）。**scope 字符串大小写、冒号、点号必须一字不差。**

### 必开（缺一个就跑不起来）

| Scope | 用途 | 依据 |
|---|---|---|
| `im:message:send_as_bot` | 以应用身份发消息。机器人发计划、发审批卡片、@ 人都靠它 | 发送消息接口允许 `im:message` / `im:message:send_as_bot` / `im:message:send` 三选一，这里取最小的那一个 |
| `im:message.group_at_msg:readonly` | 接收群内用户 @ 机器人的消息 | `im.message.receive_v1` 事件的订阅权限之一 |
| `im:chat:read` | 读群信息，`im chats get` 校验 `CHAT_ID`、拿群名 | `im.v1.chats.get` |
| `im:chat.members:read` | 读群成员，用来把「Levi」「@某机器人」解析成 `open_id` | `im.v1.chat.members.get` |
| `im:message:readonly` | 卡片回调 `card.action.trigger` 声明要求；也是自动回捞卡片原文（`card_content`）用的 | `card.action.trigger` 事件声明的 scopes |

### 可选（按需要开）

| Scope | 用途 | 什么时候需要 |
|---|---|---|
| `im:message.group_at_msg.include_bot:readonly` | 接收**群内其他机器人** @ 协调机器人的消息 | 希望「别的机器人回话 @ 协调机器人」也能触发协调流程时 |
| `im:message.group_msg` | 群内**所有**消息（敏感权限，需管理员额外审批） | 希望机器人不靠 @ 也能读全群上下文时。默认**不开**，开了日志量和隐私面都变大 |
| `im:message.group_msg.include_bot:read` | 群内用户 + 其他机器人的所有消息 | 同上，且要含机器人消息 |
| `im:message.group_bot_msg:readonly` | 其他机器人在群里发的消息 | 需要监听别的机器人播报时 |
| `im:message.p2p_msg:readonly` | 用户发给机器人的单聊消息 | 想支持「私聊协调机器人下指令」时 |
| `im:chat:readonly`（或 `im:chat`） | 列出机器人所在的群 | 用 `im +chat-list` 反查 `CHAT_ID` 时 |
| `contact:contact.base:readonly` | 读通讯录基本信息（把 `open_id` 反查成人名） | 想让日志/卡片里显示人名而不只是 `ou_...` 时 |
| `contact:user.base:readonly` | 字段级：返回用户姓名等基础字段 | 同上（字段级权限，和上一条配合） |

> 权限改完必须**重新发版**才生效，见第四章。

---

## 三、事件订阅（长连接 WebSocket）

长连接的好处：本机跑，不暴露公网、不要内网穿透、不用配回调 URL。**订阅方式必须选长连接，不能选「将事件发送至开发者服务器」。**

### 3.1 打开长连接

1. 应用 → **事件与回调** → **事件配置**。
2. 订阅方式选 **「使用长连接接收事件」**（保存即可，不需要填地址）。
3. 在同一页「添加事件」，搜索并添加：

| 事件 | 用途 | 核实结果 |
|---|---|---|
| `im.message.receive_v1` | 收群里 @ 机器人的消息，作为协调触发点 | ✅ 存在于事件目录（`lark-cli event list --domain im`），`subscription_type=event`，`auth_types=[bot]` |

> 注意：`lark-cli event schema im.message.receive_v1` 打印的 `Required Scopes: im:message.p2p_msg:readonly`
> 只是「任意满足其一即可」里列在最前的那一条，**不是唯一解**。官方文档明确：群内 @ 消息走
> `im:message.group_at_msg:readonly`。只开 p2p 那一条，群里 @ 它是收不到的。

### 3.2 卡片回传交互（群主点「批准」）

- **事件 key 核实结果：`card.action.trigger` 确实存在。**
  `lark-cli event list --domain card` 输出：`key=card.action.trigger`、`subscription_type=callback`、
  `scopes=["im:message:readonly"]`、`auth_types=["bot"]`、`required_console_events=["card.action.trigger"]`。
- **控制台位置：应用 → 事件与回调 → 回调配置**（不是「事件配置」页）。开启后卡片交互走的是**同一条长连接**，
  不需要另配 URL。
- 坑（官方明确写的）：**回调配置不开，长连接照样能连上、不报错，但一条卡片事件也收不到**，且没有预检。
  排错时先回来看这一项。

### 3.3 代码侧怎么接（给 Lead 对照用，本文不实现）

`lark-oapi` 1.9.0 的形态（对着 wheel 核过）：

```python
from lark_oapi.ws import Client as WSClient
from lark_oapi.event.dispatcher_handler import EventDispatcherHandler

handler = (EventDispatcherHandler.builder("", "")
           .register_p2_im_message_receive_v1(on_message)     # im.message.receive_v1
           .register_p2_card_action_trigger(on_card_action)   # card.action.trigger
           .build())

WSClient(APP_ID, APP_SECRET, event_handler=handler, log_level=LogLevel.INFO).start()
```

`lark_oapi.ws.Client.__init__(app_id, app_secret, log_level=..., event_handler=..., domain=..., auto_reconnect=True, ...)`，
`auto_reconnect` 默认已是 `True`；plist 的 `KeepAlive` 是进程级兜底，两层都在。

---

## 四、发布版本 → 管理员审核 → 群里加机器人

1. 应用 → **版本管理与发布** → **创建版本**：
   - 版本号 `1.0.0`，更新说明「首个版本：群内协调 + 审批卡片」；
   - **可用范围**：至少包含 Levi 和群内其他要参与的人（可用范围不覆盖的人，机器人给他发消息会报 `230013`）；
   - 保存 → **申请发布**。
2. 管理员在**管理后台**（<https://feishu.cn/admin>）→ 工作台 → 应用管理 → 审核通过。
   权限里如果有 `im:message.group_msg` 这类敏感权限，会多一道审批。
3. 回到群里加机器人（二选一）：
   - 群右上角 **⋯ → 设置 → 群机器人 → 添加机器人** → 搜「协调机器人」 → 添加；
   - 或 **⋯ → 群成员 → 添加成员** → 搜应用名。
4. 加完后群里 @ 它一次，发个「ping」。日志有事件、群里有回复，说明权限+事件+发消息三件事都通了。

> 顺序不能反：**机器人不在群里，`im +chat-list` 也列不到这个群，第五章取 `CHAT_ID` 会取不到。**
> 先加群，再取 ID。

---

## 五、取得三个必要 ID

### 5.0 先解决一个前置：`open_id` 是按应用隔离的

飞书官方对 `open_id` 的定义：**「标识一个用户在某个应用中的身份。同一个用户在不同应用中的 Open ID 不同。」**

所以 `OWNER_OPEN_ID` 必须用**协调机器人自己的 `APP_ID` / `APP_SECRET`** 去取。
拿现有 `cli_xxxxxxxxxxxxxxxx` 的身份查出来的 `ou_...` 填进去，机器人在群里 @ 不到人，
而且不报错——这是最难查的一种失败。

给 lark-cli 加一个独立 profile（不动现有 profile）：

```bash
lark-cli profile add --name coordinator-bot --app-id APP_ID --app-secret-stdin --use
# 回车后粘贴 APP_SECRET，然后 Ctrl-D
# 之后所有命令都会用这个 profile；切回来：lark-cli profile use -
```

> 不想切 profile 也可以：`lark-cli … --as bot` 时用哪个应用取 token 由 profile 决定，
> 所以取 ID 阶段**必须**切到 `coordinator-bot` 这个 profile，取完再 `lark-cli profile use -` 切回去。

### 5.1 群 `chat_id` → `CHAT_ID`

```bash
# 机器人所在的群（机器人必须先被加进群）
lark-cli im +chat-list --as bot --page-all --format table

# 或者按群名搜（更好用）
lark-cli im +chat-search --query "群名关键字" --as bot --format json --jq '.items[] | {chat_id,name}'
```

拿到后**校验一次**（顺便确认机器人真在群里）：

```bash
lark-cli im chats get --chat-id CHAT_ID --as bot --format json \
  | jq '{chat_id:.data.chat_id, name:.data.name, user_count:.data.user_count}'
```

- 需要权限：`im:chat:read`
- 错误 `Bot/User can NOT be out of the chat` → 机器人没进群。

### 5.2 Levi 的 `open_id` → `OWNER_OPEN_ID`

```bash
# 从群成员里挑（最稳，一次拿到全员和机器人）
lark-cli im +chat-members-list --chat-id CHAT_ID --as bot \
  --member-types user --member-id-type open_id --page-all --format json \
  | jq '.users[] | {member_id, name}'
```

找不到同名条目时用通讯录兜底（需要 `contact:contact.base:readonly`）：

```bash
lark-cli contact +get-user --user-id OWNER_OPEN_ID --user-id-type open_id --as bot
```

再兜底一次：让 Levi 在群里 @ 机器人说一句话，然后看收到的事件里的 `sender_id`：

```bash
lark-cli event consume im.message.receive_v1 --as bot --max-events 1 --timeout 2m
# 输出里的 sender_id 就是 ou_...（同样只在本应用 profile 下有效）
```

### 5.3 其他被驱动机器人

```bash
lark-cli im +chat-members-list --chat-id CHAT_ID --as bot \
  --member-types bot --member-id-type open_id --page-all --format json \
  | jq '.bots[] | {member_id, name}'
```

按类型分别填进 `config.yaml` 的 `bots[]`（代码里 `Bot` 有三种传输方式，按优先级取第一个可用的）：

| 对方是什么机器人 | 填哪个字段 | 说明 |
|---|---|---|
| 企业自建应用机器人 | `open_id: ou_...` | 协调机器人用 @ 提及它下发任务（`transport_kind = mention`） |
| 我们自己的机器人（有 HTTP 接口） | `dispatch_url: https://...` | POST 任务 JSON（HMAC 签名），`transport_kind = dispatch_url` |
| 群**自定义**机器人（webhook） | `webhook_url: https://open.feishu.cn/open-apis/bot/v2/hook/...` | 只能以它自己的身份发消息，不能「让它干活」，一般用于播报，`transport_kind = webhook` |

> 群自定义机器人不是应用，**没有 `open_id`**，别去 `+chat-members-list` 里找它，它根本不在成员列表里。
> 它的 webhook URL 在群设置 → 群机器人 → 该机器人 → 复制 webhook 地址。

---

> 图省事：`python3 scripts/roster.py --chat CHAT_ID` 会按**本应用**命名空间列出群里的
> 机器人与成员，并打印可直接粘进 `config.yaml` 的片段。open_id 按应用隔离，
> 抄别的应用（或别的 bot）查到的 `ou_` 一定会 @ 错人。

## 六、写配置：环境变量 ↔ `config.yaml`

配置两层，**环境变量覆盖 `config.yaml`**（`config.py:load_config`）。Secret 只走环境变量。

### 6.1 环境变量清单

与 `deploy/coordinator-bot.env.example` 完全一致：

| 环境变量 | 对应占位符 | 必填 | 被谁读 |
|---|---|---|---|
| `COORDINATOR_APP_ID` | `APP_ID` | 是 | `app_id`（`config.yaml` 里的同名键也会被 env 覆盖） |
| `COORDINATOR_APP_SECRET` | `APP_SECRET` | 是 | 只从 env 读；`config.yaml` 只记变量名（`app_secret_env`，默认就是这个变量） |
| `COORDINATOR_OWNER_OPEN_ID` | `OWNER_OPEN_ID` | 是 | `policy.owner_open_id`（`config.yaml` 里没写时用 env） |
| `COORDINATOR_CONFIG` | — | 否 | 配置文件路径，默认 `config.yaml`（工作目录相对） |
| `COORDINATOR_DRY_RUN` | — | 否 | `dry_run`：演练模式，不真发消息。留空/`0` = 关闭，`1`/`true`/`yes` = 开启 |
| `COORDINATOR_ALLOW_MISSING_CONFIG` | — | 否 | 置 `1` 时允许 `COORDINATOR_CONFIG` 指向的文件不存在（纯 env 启动） |
| `COORDINATOR_CHAT_ID` / `CHAT_ID` | `CHAT_ID` | 是（或写进 yaml） | `chats`：`config.yaml` 没写 `chats:` 时才用，多个用逗号分隔 |
| `COORDINATOR_DB` | — | 否 | `database`，默认 `coordinator.sqlite3` |
| `LLM_API_KEY` | `LLM_API_KEY` | 接 LLM 时必填 | `llm.api_key_env` 默认指向它 |
| `LLM_BASE_URL` | `LLM_BASE_URL` | 接 LLM 时必填 | 见 6.3 的注意事项 |
| `LLM_MODEL` | `LLM_MODEL` | 接 LLM 时必填 | 见 6.3 的注意事项 |

> `dry_run` 用显式解析（`config.py:_as_bool`）：只有 `1/true/yes/on` 算开启，
> `0`/`false`/留空都算关闭。这个开关是「安全方向」的：yaml 或 env **任一**为真就开，
> env 关不掉 yaml 的真值。演练模式下只走计划与授权流程，不向任何群或机器人发消息。

### 6.2 `config.yaml` 对应关系

`config.yaml` 放在 `[REPO]/coordinator-bot/config.yaml`（与 `WorkingDirectory` 同级），可以提交，里面不放 secret。

```yaml
app_id: APP_ID                 # ← COORDINATOR_APP_ID
app_secret_env: COORDINATOR_APP_SECRET   # 只写变量名，不写值
owner_name: Levi

chats:                         # ← CHAT_ID（可多个群）
  - CHAT_ID

database: coordinator.sqlite3  # 相对 WorkingDirectory
history_limit: 40

members:                       # 谁能被派活：assignee 必须能在这里解析，否则派发阶段直接拒绝
  - key: levi
    name: Levi
    open_id: OWNER_OPEN_ID
    roles: [owner]
    skills: [决策, 商务, 客户]
    capacity_hours: 6

bots:                          # 被驱动的其他机器人
  - key: [BOT_KEY]
    name: [BOT_NAME]
    open_id: ou_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx   # 或
    # dispatch_url: https://[HOST]/dispatch
    # webhook_url: https://open.feishu.cn/open-apis/bot/v2/hook/[TOKEN]
    capabilities: [表单, 抓取]

policy:
  owner_open_id: OWNER_OPEN_ID # ← COORDINATOR_OWNER_OPEN_ID
  require_approval_kinds: [decision, external]
  max_auto_hours: 4
  risky_keywords: [对外, 客户, 报价, 合同, 付款, 工资, 权限, 上线, 发布, 删除, 法务, 解约]
  approval_timeout_minutes: 240
  max_tasks_per_cycle: 6

llm:
  enabled: true
  base_url: LLM_BASE_URL        # ← LLM_BASE_URL
  model: LLM_MODEL              # ← LLM_MODEL
  api_key_env: LLM_API_KEY      # 只写变量名
  temperature: 0.2
  timeout_seconds: 60

schedule:
  daily_plan_at: "09:30"
  sweep_minutes: 30
  weekly_summary_at: "fri 18:00"
  workdays: [1, 2, 3, 4, 5]

dry_run: false
```

校验清单（`load_config().validate()` 会逐条检查，缺就直接启动失败，不带病运行）：

- `app_id`、`app_secret`（env）非空；
- `policy.owner_open_id` 非空；
- `members` 与 `bots` 至少一个非空，且两边 `key` 不重复；
- 每个 `member` 必须有 `open_id`（否则 @ 不到）；
- 每个 `bot` 必须有 `open_id` / `dispatch_url` / `webhook_url` 之一。

### 6.3 LLM 系环境变量的优先级

- `llm.enabled`：`config.yaml` 优先，其次 `COORDINATOR_LLM_ENABLED`；
- `llm.base_url` / `llm.model`：`config.yaml` 优先，没写时回落到 `LLM_BASE_URL` / `LLM_MODEL`；
- key 永远只从环境变量读（`llm.api_key_env`，默认 `LLM_API_KEY`；若只设了 `OPENAI_API_KEY` 则自动用它）。

即：yaml 里写死就以 yaml 为准，留空则跟随 env —— 换模型时改 env 就够了。

---

## 七、接入 LLM（OpenAI 兼容接口）

1. `config.yaml` 里 `llm.enabled: true`，填 `base_url`（`LLM_BASE_URL`）和 `model`（`LLM_MODEL`）。
   - OpenAI：`https://api.openai.com/v1`
   - DeepSeek：`https://api.deepseek.com/v1`
   - 自建 / 中转：`LLM_BASE_URL` 留你自己的，一般要到 `/v1`
2. key 只进环境变量：`LLM_API_KEY`（文件 `deploy/coordinator-bot.env`，`chmod 600`，已在 `.gitignore` 里）。
3. 连通性自测（不碰飞书，只验 OpenAI 兼容性）：

```bash
set -a; . [REPO]/coordinator-bot/deploy/coordinator-bot.env; set +a
curl -sS "$LLM_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $LLM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"'"$LLM_MODEL"'","messages":[{"role":"user","content":"只回复 ok"}],"max_tokens":8}' \
  | jq -r '.choices[0].message.content'
```

打印 `ok` 就通了。常见失败：401（key 错）、404（`base_url` 少了或多了 `/v1`）、
`model not found`（`LLM_MODEL` 拼错或该账号没开这个模型）。

4. LLM 不可用时的降级：`llm.enabled: false` 走规则 planner（`PlanDraft.planner = "rule"`），
   机器人仍能做基础派发，只是不会「自己想办法」。

---

## 八、本机常驻运行（launchd）

### 8.1 一次性准备

```bash
cd [REPO]/coordinator-bot

# 1) venv（framework Python 3.13）
/usr/local/bin/python3.13 -m venv .venv      # 或 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install -r requirements.txt   # 至少要 lark-oapi、pyyaml、requests

# 2) 配置与密钥
cp deploy/coordinator-bot.env.example deploy/coordinator-bot.env
$EDITOR deploy/coordinator-bot.env          # 填 APP_ID / APP_SECRET / OWNER_OPEN_ID / LLM_*
chmod 600 deploy/coordinator-bot.env

# 3) 先前台跑通，再交给 launchd（重要）
set -a; . deploy/coordinator-bot.env; set +a
.venv/bin/python -m coordinator.bot
# 看到长连接建立、群里 @ 它有反应，Ctrl-C 退出
```

### 8.2 装 plist

模板在 `deploy/com.levi.coordinator-bot.plist`，里面三处占位要替换成绝对路径：
`[REPO]`、`[HOME]`（launchd 不展开 `~`，必须写死 `/Users/<you>`）。

```bash
# 当前目录是 [REPO]/coordinator-bot，先算出仓库根目录的绝对路径
REPO=$(cd .. && pwd)

mkdir -p ~/Library/LaunchAgents ~/Library/Logs
sed -e "s#\[REPO\]#$REPO#g" -e "s#\[HOME\]#$HOME#g" \
  deploy/com.levi.coordinator-bot.plist > ~/Library/LaunchAgents/com.levi.coordinator-bot.plist

plutil -lint ~/Library/LaunchAgents/com.levi.coordinator-bot.plist   # 必须 OK
plutil -p    ~/Library/LaunchAgents/com.levi.coordinator-bot.plist | grep -E 'ProgramArguments|run.sh|WorkingDirectory' -A2
# plist 跑的是 scripts/run.sh，它负责 source deploy/coordinator-bot.env 并 exec .venv 里的解释器
ls -l "$REPO/coordinator-bot/scripts/run.sh" "$REPO/coordinator-bot/.venv/bin/python"
```

> Secret 不进 plist：`ProgramArguments` 调 `scripts/run.sh`，由它 source
> `deploy/coordinator-bot.env`（chmod 600、已 gitignore）再 exec 解释器。
> 如果坚持不用 run.sh，也可以：
> **(a)** 在 plist 的 `EnvironmentVariables` 里补 `COORDINATOR_APP_SECRET` 等（plist 记得 `chmod 600`，别提交）；
> **(b)** 自己写一层 shell 包住：
>
> ```xml
> <key>ProgramArguments</key>
> <array>
>   <string>/bin/bash</string>
>   <string>-lc</string>
>   <string>set -a; . "[REPO]/coordinator-bot/deploy/coordinator-bot.env"; exec "[REPO]/coordinator-bot/.venv/bin/python" -m coordinator.bot</string>
> </array>
> ```

### 8.3 安装 / 卸载 / 查看

```bash
UID_=$(id -u)

# 安装（先卸载旧的，幂等）
launchctl bootout    gui/$UID_/com.levi.coordinator-bot 2>/dev/null
launchctl bootstrap  gui/$UID_ ~/Library/LaunchAgents/com.levi.coordinator-bot.plist

# 状态
launchctl print gui/$UID_/com.levi.coordinator-bot | head -30   # 看 state = running / last exit code
launchctl list | grep coordinator-bot                            # 第一列是 PID，-1 表示没在跑

# 重启 / 停止 / 卸载
launchctl kickstart -k gui/$UID_/com.levi.coordinator-bot
launchctl kill TERM  gui/$UID_/com.levi.coordinator-bot
launchctl bootout    gui/$UID_/com.levi.coordinator-bot

# 日志（plist 里 stdout / stderr 都写这一个文件）
tail -f ~/Library/Logs/coordinator-bot.log
```

`KeepAlive: true` = 进程死了 launchd 自动拉起；`RunAtLoad: true` = 登录即启动。
排查启动失败时，`stdout`/`stderr` 到同一个文件容易混，临时把 `StandardErrorPath` 换成
`coordinator-bot.err.log` 更好看。

---

## 九、故障排查

| 现象 | 最可能的原因 | 怎么确认 | 怎么修 |
|---|---|---|---|
| 长连接没建立（日志停在启动，或反复重连） | 1) `APP_ID`/`APP_SECRET` 错或已重置；2) 网络出不了外网/代理拦了 wss；3) 订阅方式选成了「发送至开发者服务器」 | 日志里有 `1000040343`/`app_id or app_secret invalid` 之类；`lark-cli auth scopes` 能查到应用信息说明凭证对 | 重置 Secret 后同步 env 文件；确认「事件配置」选的是长连接；`launchctl kickstart -k` 重启 |
| 报 `99991672`（`Access denied. One of the following scopes is required`） | 缺对应 scope，或**开了权限但没重新发版** | 错误信息里会列出它要的 scope 名；对照第二章 | 补 scope → 创建新版本 → 管理员审核 → 再试。权限不是即时生效的 |
| 机器人不在群 / `Bot/User can NOT be out of the chat` | 没加群，或加的是错的群 | `lark-cli im +chat-list --as bot` 里有没有这个群 | 群设置 → 群机器人 → 添加机器人（第四章）。另外确认应用「可用范围」包含群里的人（否则报 `230013`） |
| 卡片回调没响应（点「批准」没反应，卡住不动） | 1) **回调配置没开**（事件配置开了不算）；2) 回调开在旧版本上，没发版；3) 卡片是别的应用发的 | 看日志有没有 `card.action.trigger` 进来的事件：一条都没有 → 98% 是回调配置没开；有事件但没处理 → 是代码分支问题 | 「事件与回调 → **回调配置**」确认已开启并重新发版。官方说明：不开回调配置时长连接**照样能连上且不报错**，只是收不到 |
| @ 不生效（消息发出去了，但没真 @ 到人/没触发对方） | 1) `open_id` 是**另一个应用**下取的（跨应用 `open_id` 不通用）；2) 用了 `user_id`/`union_id` 混用；3) 被 @ 的是群自定义机器人（它没有 `open_id`） | 用本应用 profile 重取 `+chat-members-list`，比对 `ou_` 是否一致；群里看消息里名字是不是高亮的蓝色 | 换成 `own api` 下取到的 `open_id`；`member_id_type` 统一 `open_id`；群自定义机器人改走 `webhook_url` |
| 群里 @ 了机器人但毫无反应（长连接正常） | 只开了 `im:message.p2p_msg:readonly`，群消息权限没开 | `lark-cli event consume im.message.receive_v1 --as bot --max-events 1` 在群里 @ 它，收不到事件 | 加 `im:message.group_at_msg:readonly` 并重新发版 |
| 进程起来又秒退（`KeepAlive` 里疯狂重启） | 配置校验失败（`ConfigError`），launchd 只看到退出码 | `tail -50 ~/Library/Logs/coordinator-bot.log`，会打印「配置校验失败：- …」逐条原因 | 按第六章校验清单补齐；临时 `COORDINATOR_DRY_RUN=1` 可以先跳过 app 凭证校验（但仍要求 `owner_open_id` / 名册） |
| 日志里空转但什么都不发 | 打开了演练模式（`COORDINATOR_DRY_RUN=1` 或 yaml `dry_run: true`） | 启动日志与消息里带 dry-run 标记 | 改成 `0` 或删掉该行 |
| `SSL: CERTIFICATE_VERIFY_FAILED ... self-signed certificate in chain` | framework Python 自带的 CA 包缺根证书（企业代理/自签根），而 `curl` 正常 | 换 `curl` 能通、换 Python 不能通 | `scripts/run.sh` 已默认 `SSL_CERT_FILE=/etc/ssl/cert.pem`；手工跑时自己导出这个变量 |
| 每次都发两遍消息 | 进程被起了两份（launchd + 手工前台各一份） | `ps aux \| grep coordinator.bot` | `launchctl bootout` 掉 plist 那份，或关掉手工那份 |

---

## 核实来源

本文的 scope 与事件 key 不是凭记忆写的，核实路径：

```bash
# 事件 key 与它声明的 scope / auth 类型 / 控制台开关
lark-cli event list --domain im --json
lark-cli event list --domain card --json      # card.action.trigger
lark-cli event schema im.message.receive_v1

# 发消息/读群/读成员所需 scope（官方文档 markdown 原文档）
open.feishu.cn/document/.../im-v1/message/create.md   → im:message | im:message:send_as_bot | im:message:send
open.feishu.cn/document/.../im-v1/message/events/receive.md → 群内 @ 消息 = im:message.group_at_msg:readonly
open.feishu.cn/document/.../im-v1/chat/list.md        → im:chat / im:chat:read / im:chat:readonly / im:chat.group_info:readonly
open.feishu.cn/document/.../contact-v3/user/get.md    → contact:contact.base:readonly 等

# scope ↔ 方法对应表（lark-im 随包文档）
lark-cli skills read lark-im          # 权限表：chats.get=im:chat:read, chat.members.get=im:chat.members:read
lark-cli skills read lark-im/references/lark-im-card-action-reply.md

# SDK 形态
python -m pip download lark-oapi --no-deps   # 1.9.0: lark_oapi.ws.Client, register_p2_card_action_trigger
```
