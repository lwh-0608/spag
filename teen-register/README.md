# 青年英语角（18–22 岁）· 在线报名页 + 报名二维码

> 2026-12-02 · 对应 Feishu 需求：「给此项目做一份报名名单，类似英语角的签到二维码，
> 确保外地进行扫码也能正常进入」。
> 线上落点：`http://localhost:8888/teen-register`（经 Pinggy 固定域名对外：
> `https://datafusion.a.pinggy.link/teen-register`）。

## 交付了什么

| 交付物 | 说明 |
|---|---|
| 报名页 `/teen-register` | 移动端优先，扫码即开；12 个字段，约 2 分钟填完 |
| 报名接口 `/api/teen-register` | 公开提交；服务端校验（占位值 / 年龄白名单 / 手机号 / PIPL / 去重） |
| 管理端名单 | 页脚「管理端 · 查看报名名单」→ 口令进入，可刷新、删除、导出 CSV |
| 二维码 | `teen_register_qr.png`（1200px 方图）+ `teen_register_deskcard_A5.png`（A5 300dpi 桌卡） |
| 公网可达 | 固定域名隧道，非局域网地址；已用第三方出口验证 200 |

**二维码内容**：`https://datafusion.a.pinggy.link/teen-register`
（A5 桌卡与方图均用 OpenCV 解码回读校验，见 `make_qr.py`）

## 字段与口径

| # | 字段 | 必填 | 说明 |
|---|---|---|---|
| 1 | 姓名 | 是 | 拦占位值（无 / test / 纯数字 / 零宽字符 / 单字重复） |
| 2 | 年龄 | 是 | 18 / 19 / 20 / 21 / 22（白名单，17 与 23 直接拒） |
| 3 | 身份 | 是 | 大学生 / 研究生 / 已工作 / 其他 |
| 4 | 学校或单位 | 否 | 填了就要像真实名称 |
| 5 | 英语基础 | 是 | 刚开始学 / 能简单对话 / 能讨论话题 / 不确定，现场评估 |
| 6 | 手机号 | 是 | 11 位；拒经典测试号、全同号、含 test/fake 的号 |
| 7 | 微信号 | 否 | 6–20 位、字母开头；填了才校验 |
| 8 | 参加场次 | 是 | 首场体验场（日期待定）/ 常规周六场 / 先占位等通知 |
| 9 | 紧急联系人 | 否 | 姓名 + 电话 |
| 10 | 照片授权 | 是 | 同意使用 / 仅可拍摄不用于宣传 / 不同意拍摄 |
| 11 | PIPL 同意 | 是 | 不同意则无法提交 |
| 12 | 备注 | 否 | ≤300 字 |

去重键：**姓名 + 手机 + 场次**。重复提交返回「这条报名已经提交过了」。

2026-12-02 口径更新：参与者 18–22 岁，取消监护人确认；年龄与身份改为白名单单选。

## 与成人英语角的关系

- **不共用存储**：`teen_register_records.json` 独立文件；成人报名 / 签到 / 反馈三份数据不受影响。
- **共用后台口令**：与签到 / 反馈 / 成人报名同一个 `.checkin_token`（`X-Checkin-Token` 头）。
- **共用版式基因**：同一套 JFC 品牌与移动端交互（chips 单选、成功页、再报一位）。

## Before / After

**Baseline**：改动前的部署（`app.py` 无 `/teen-register` 路由）。用同版本 Flask
在本机 8899 复现该 404，390×844 真 Chromium。
**Changed revision**：本分支 head，已部署 8888 与公网域名，同视口。

| | Before | After |
|---|---|---|
| 扫码打开 | ![before-404](screenshots/before-404.png) | ![after-form](screenshots/after-form-top.png) |

| 服务端护栏（姓名 = `test`） | 非监护人 | 提交成功 |
|---|---|---|
| ![placeholder](screenshots/after-placeholder-rejected.png) | ![guardian](screenshots/after-guardian-rejected.png) | ![done](screenshots/after-done.png) |

| 管理端名单（口令进入） |
|---|
| ![admin](screenshots/after-admin-list.png) |

> 名单截图里的「林小雨」是演示记录，截图后已删除；当前线上记录数为 0。

## 验证

| 项 | 结果 |
|---|---|
| 模块自检 `python3 teen_register.py` | 16 / 16 通过（占位姓名、年龄 17/23、假手机号、PIPL 拒绝、非白名单选项、零宽字符、重复提交） |
| 浏览器端到端 `capture.py`（390×844 真 Chromium） | 7 / 7 通过：本地 4 项 + 公网 3 项（空表单、占位姓名、拒绝 PIPL） |
| 接口 | 合法 payload → 200 落库；占位值 → 400；无口令读名单 → 401；删除 → 200 |
| 公网可达 | `https://datafusion.a.pinggy.link/teen-register` → 200（本机 curl 与第三方出口 `api.hackertarget.com/httpheaders` 各一次） |
| 二维码 | 两张 PNG 解码结果均等于报名 URL（H 级纠错，深蓝 `#1B2A4A`，静区 4 模块） |

## 部署与回滚

部署落点 `~/Desktop/待办事件/df/`：

| 本目录文件 | 落点 |
|---|---|
| `teen_register.py` | `df/teen_register.py` |
| `templates/teen_register.html` | `df/templates/teen_register.html` |
| `app.py` 补丁 | `df/app.py`：1 行 import + 5 条路由（`/teen-register`、`/api/teen-register`、`/list`、`/<id>` DELETE、`/export`） |

重启：`lsof -ti:8888 | xargs kill`，launchd 约 3 秒内拉起；`/api/health` 200 即恢复。
路由返回 `Cache-Control: no-store`：口径改过后（12–18 → 18–22），手机缓存会让扫码人看到旧文案，故禁缓存。
回滚：删除 `teen_register.py` 与模板、还原 `app.py` 备份、重启。

## 风险与已知限制

- **隧道是单点**：二维码指向 Pinggy 固定域名，隧道断则扫码打不开（今天 10:01 就断过一次，
  约 11 秒自动重连）。现场请带一张离线兜底：纸质报名表 + 工作人员手机热点。
- **域名一旦更换，已印二维码作废**：换域名后必须 `python3 make_qr.py --url <新地址>` 重出码并换印。
- 未做提交频率限制（本次范围是表单与二维码）；如遇恶意刷单另开。
- 未收集身份证、住址、成绩；学校选填 —— 最小化原则。
- 不含价格信息：定价仍待 CEO 确认，表单与桌卡都不出现金额。
