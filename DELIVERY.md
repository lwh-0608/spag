# jfc-doc-standards-fe63010beee9 · 文档信息分层与图表规范

Levi 2026-12-08 在飞书（`om_x100b7e42176394a4df8272ed7ad108f`）提出：「内容杂乱没区分 不利于阅读 没有饼图和柱转图 请将这个点作为长期记忆 并记入Ob知识图 确保以后不用重复提」。本 ticket 把这句话落成**可自动判定的规范**，不是写一段说明。

## 交付了什么

| 件 | 位置 | 作用 |
|---|---|---|
| 规范正文 v1 | `standards/JFC 文档信息分层与图表规范 v1.md`（知识库同名笔记） | 7 条分层规则 + 7 条图表规则 + 10 项检查清单 + 反例 |
| 图表组件 + 合规闸门 | `standards/jfc_standards.py` | `pie()` 饼图、`columns()` 柱状图；`audit_html()` 逐页判 R1/R4/R8/R9/R11 |
| 合规示例页 | `demo/`（PDF + PNG + 审计 JSON） | 一页 A4 演示四层 + 饼图 + 柱状图，闸门 PASS |
| 现状体检 | `evidence/b2ts_v1.0_audit.json` | B2TS v1.0 实跑：11 页 0 图、4 页密排 → FAIL 6 |
| 已装入知识库 | `~/Desktop/JFC知识库/30_知识/文档信息分层与图表规范.md` + `CLAUDE.md` 硬规范 + 两份工作流互链 + 索引重建 | 以后会话自动套用 |
| 已装入模版 | `_模板/JFC 文件模版 · 服务组合体/jfc_standards.py`、`build*.py --strict` 闸门、README §2.7 | 出片即体检，缺图/密排直接 FAIL |
| 长期记忆 | `~/.dsh/AGENTS.md`「文档交付硬规范」 | 不依赖知识库也能生效 |
| 顺带修好的阻塞项 | 模版 `build.py` / `build_b2ts.py` | 模版搬进知识库后 `assets/` 在脚本同级，原代码仍找 `../assets`，两处构建直接 `FileNotFoundError`；改为先找同级、再回落旧路径 |

## 怎么验证

```bash
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
cd demo && $PY build_demo.py                 # 出片 + 闸门，应 PASS
cd .. && $PY evidence/audit_b2ts.py          # B2TS v1.0 体检，应 FAIL 6
$PY ~/Desktop/JFC知识库/scripts/vault.py lint # 0 新增问题（仅 2 篇历史日报孤儿）
端到端跑通（复制到 `/tmp` 跑的，避免污染知识库）：

```
$ python3 build_b2ts.py --strict
✓ 出片：B2TS_Program_Internal_Guide_v1.0.pdf (4.0 MB)
Pages: 11
✓ 版式体检：11 页均无溢出
判定：FAIL（FAIL 6 / WARN 0）        # 闸门 --strict → 退出码 1，交付被拦住
```

## 未做（不编造）

B2TS 指南 v1.1 的**重排没有在本 ticket 出片**：这份文件全篇是定性政策，唯一的量化内容是 p01 的四个宏观指标（16–24 岁、60%、63.48M、64%），其中只有「64% 缺数字人才」「60% 持学历」能构成占比——两片饼图不足以支撑一份「必配饼图+柱状图」的改版；柱状图所需要的对比数据（任务档位酬劳）属于 Bounty Lab 模拟周材料，且 p06 明确写「不要把任何单一数字说成 B2TS 工资」，并入会自相矛盾。按规范 R14，这类缺口只能补数据源或由 owner 书面确认，不允许估造百分比。闸门已把 B2TS 标成 FAIL 6，重排时会被强制拦住。
