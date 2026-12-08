# JFC 服务组合 · 演示版（16 页，16:9 中英对照）

源文件：`JFC_Service_Portfolio_v5.4_CN-EN.pdf`（18 页，飞书群文件，2026-12-07）
用途：把该文件做成可放映的 PPT——**文字只留核心信息**，配真人插图与饼图/柱状图，
版式骨架沿用《JFC CSCV Service Deck v2（现场档案版）》，**配色另起一套**。

## 文件

| 文件 | 说明 |
|---|---|
| `deliverables/JFC服务组合_演示版.pptx` | 可编辑演示稿，16 页，16:9，原生图表（数据可改），含演讲者备注 |
| `deliverables/JFC服务组合_演示版_预览.pdf` | 固定版式预览（LibreOffice 导出，用于快速查阅与发送） |
| `assets/photos/SOURCES.md` | 8 张照片的来源、作者与授权（Pexels License） |
| `deck/` | 生成脚本：`jfc_deck.py`（版式层）/ `jfc_charts.py`（图表）/ `build_deck.py`（内容与页序）/ `prep_photos.py`（照片调色） |
| `qa/check_deck.py` | 自检：页数/画布、越界、必配图、关键口径、备注 |

## 版式骨架（沿用 CSCV，不沿用配色）

CSCV 的页型语法被保留：眉标（编号 / 英文栏目 · 中文栏目）→ 大标题（中）→ 英文副题 →
一句主张（中英）→ 证据块（数字卡 / 表 / 图 / 流程）→ 边界注记 → 页脚（徽标 / 栏目 / 页码）。
封面与两个章节页为深底实拍满版页，内容页为浅纸面。

配色改用 JFC 品牌色系（2026-12-08 两轮群内反馈修订；骨架与文字未动，**不用绿色**）：

| 令牌 | 值 | 用途 |
|---|---|---|
| 暖墨 INK | `#1E1A18` | 正文、页脚 |
| 米白 PAPER | `#FBF7EF` | 内容页底 |
| 标志蓝 BLUE | `#0F5FE0` | 主强调、IC、章节 I、支柱一、条形图 |
| 深蓝 BLUE_D | `#0A3C99` | 章节 II、支柱二、补充服务 |
| 琥珀 AMBER | `#E29E22` | 章节 III、支柱三、提示 |
| 珊瑚 CORAL | `#E14E38` | 章节 IV、EC、警示注记 |
| 深蓝底 INK_BG | `#0B1C3D` | 封面与章节 II 实拍底 |

每章一个主色（I 蓝 / II 深蓝 / III 琥珀 / IV 珊瑚），卡片用同色浅底，
页顶细色带与色块做节奏；文字、页序、口径与图表数据均未改动。
绿色已全部移除；环形图的数值标签改用高对比切片（38% 的琥珀底色加深到 `#A57012`），
白字不再被亮色盖住。

（CSCV 用的是墨绿 `#0F1B17` / 米白 `#EFE9DC` / 橙红 `#E0502A` / 金 `#C98B3E`，未复用。）

## 内容取舍

- 18 页文件压成 16 页演示：目录、章节页合并，表格改为卡片与要点；每页中文 ≤ 420 字。
- 五张表（服务清单、阶段构成、能力矩阵、定价阶梯、补充服务）改为卡片/条形/环形图，
  数字与口径未改；每页都有「边界注记」（免责/合规限制），与源文件表述一致。
- 图：4 张原生图表——13 项服务分布（环形）、各支柱服务数（条形）、IC/EC 92:8（环形）、
  CSCV 美元定价阶梯（条形）；每张带中英标题、单位与口径注。
- 照片 8 张，全部真人（黑人、东亚出镜者），标注「示意插图」，来源见 `assets/photos/SOURCES.md`。

## 复现

```bash
cd deck
python3 prep_photos.py      # 原图 → 统一色温
python3 build_deck.py       # → deliverables/JFC服务组合_演示版.pptx
cd .. && python3 qa/check_deck.py
soffice --headless --convert-to pdf --outdir deliverables "deliverables/JFC服务组合_演示版.pptx"
```

字体：中文「冬青黑体简体 / Hiragino Sans GB」（macOS 自带，具备真体字重），西文 Arial。
在 Windows 上打开会回退到系统中文黑体，版式不受影响。

## 已知边界

- 预览 PDF 由 LibreOffice 导出；PowerPoint 内个别字距可能略有差异（文本均为可编辑文本，非图片）。
- 照片为示意插图，非 JFC 客户、员工或合作方；不得当作人物背书使用。
- 定价与阶段分类以源文件 v5.4 为准；若 v5.4 之后有修订，需同步更新第 12–14 页。

## 交付记录

- 2026-12-08 11:23 已发来源飞书群 `oc_9fbae5cace679f1974eb3068c6221fd5`：
  - 清单消息（post）`om_x100b7e43ccca54b8c38a4da04f168b5`
  - `JFC服务组合_演示版.pptx` `om_x100b7e43cc6d3ca8c086502a692545b`
  - `JFC服务组合_演示版_预览.pdf` `om_x100b7e43cc3cb8acc06a5bd3f1b5360`
  - 另有一条同名 PPTX 重复上传（`om_x100b7e43cc8670a8dd5291fd35128b0`），内容相同，可忽略或撤回。
- 2026-12-08 11:57 配色修订 v2（青色章节版，已被 12:06 v3 取代）：
  - 清单消息（post）`om_x100b7e4c4f9024a8df2d3ff8a29354f`
  - `JFC服务组合_演示版.pptx` `om_x100b7e4c4f5b0d00de65579301b149e`
  - `JFC服务组合_演示版_预览.pdf` `om_x100b7e4c4f1490acc309fbb95522dd2`
- 2026-12-08 12:06 配色修订 v3（去绿色页面 + 饼图数字对比）已发同一飞书群：
  - 清单消息（post）`om_x100b7e4c6c41bcb8c0ba68a4e75cbbe`
  - `JFC服务组合_演示版.pptx` `om_x100b7e4c6c1d10a4dd30a1430f6ce3f`
  - `JFC服务组合_演示版_预览.pdf` `om_x100b7e4c6dd80cacc424b0b0a506457`
- 本目录与 `~/Desktop/JFC_Output/02_演示文稿/` 各存一份成品。
