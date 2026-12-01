# Changelog

## v2.3.0 — 2026-12-01

### 加了降级链，并用实测推翻了两个想当然

用户装的东西不一样，写死某一家的方案到别人机器上跑不通。这一版补两件事：**同一个能力有多个源时按顺位取、首选不通自动换**；以及**用真实 query 实测各家效果，而不是看功能列表**。

- **新增 `scripts/srcsearch.py`**：按能力检索的统一入口（`wechat` / `xhs` / `douyin` / `en`）。走 HTTP 直调，不依赖 MCP 是否加载成功；首选失败、返回 0 条都会自动换下一家。`--only` 可强制指定源，专门用于横向对比。
- **新增 `references/source-benchmark.md`**：同一 query 在各家真跑一遍的对比，含条数、相关性、耗时、单价，以及由此修正的选源判断。
- **`references/source-routing.md` 新增第三节**：能力 → 源顺位的完整表 + 四条降级规则。
- **`SKILL.md` 新增「0.5 实战教训」**：把此前只在本地维护的十几条实测结论并进公开版（子代理不会自动用 MCP、自检 OK 不等于能用、空结果要当失败、日期字段不可信等）。

### 两个被实测推翻的判断

| 原来 | 实测后 |
|---|---|
| 公众号先红狐（快、便宜、国内直连） | **先 CimiData**。同一 query：CimiData 一次 36 条，含南方周末、新周刊、Vista看天下的深度稿与两篇工具横评；红狐 5 条全是招生广告，阅读数 7–279 |
| 英文 Exa + Tavily 都上 | **按问题分工二选一**。找玩家用 Exa（返回全是精准产品页），搞原理用 Tavily（带解释性博客） |

补一条原来没写的：**技术类问题不要从公众号起手**。同一技术问题，公众号给的是产品推广文，豆包给的是声网工程博客（RTC + 对话式 AI 引擎的完整链路）和 arXiv 论文。

### 降级规则（写进 source-routing 第三节）

1. 第 1 顺位可用就用它，不再调第 2
2. 第 1 顺位不可用（没装/额度完/报错/**返回 0 条**）就换第 2
3. **返回 0 条等于没拿到**——最坏的降级是让调用方以为「没人聊这个话题」
4. 全部不可用就在报告里写明缺失，不要拿薄结论冒充完整结论

---

## v2.2.0 — 2026-12-01

### 按场景选源，不再每次全开

源从 5 个涨到 8 个之后，新的问题是「有没有必要每次都调」。答案是没必要——实测超过 4 个源之后，新增内容大半是重复，成本与耗时线性涨，判断质量基本不涨。

- **新增 `references/source-routing.md`**：场景 → 起手源（每个场景 2-3 个，不是全部）、成本分级（免费额度 → 按次计费 → 兜底）、**什么时候可以停**（四条停止条件、三条必须加源的情况）。附一个全开 vs 按需的反例对照。
- **`check_sources.py` 新增 `--for W1..W6`**：直接输出该场景的起手源与就绪状态，缺哪个、怎么降级都写在同一屏。
- **`SKILL.md` Step 3 新增「选源」步骤**，给出四条硬约束：3 个源起手、先用免费额度、社媒源按问题性质决定、组合场景取并集后压到 4 个以内。
- **`SKILL.md` Step 5 执行声明新增两行**：「本批源」与「未开」。「未开」要求写明为什么不用，这是防止每次都全开的主要手段。
- **`agents/researcher.md`**：明确只使用 prompt 里列出的通道，不要自行扩展。

### 一个具体判断

同样查中文资讯：豆包每月 500 次免费，红狐按次 ¥0.02–0.06。**先用豆包**。同理查正文先 Tavily（每月 1000 次），不要先开 CimiData（¥0.02–0.05/次）。按次计费的那三家只在「免费那档拿不到这个东西」时才开。

---

## v2.1.0 — 2026-12-01

### 补上社媒内容源：用户洞察原来做不了

前置五家源（豆包 / CimiData / Tavily / Exa / Brave）解决的都是「网上写了什么」——资讯、文章、博客、文档。缺了「人在社交平台上怎么说的」那一整块：小红书笔记、抖音评论区、知乎回答。这类内容通用搜索引擎拿不到，而 W2 用户洞察全靠它。

- **新增 DataXAPI**：21 平台、254 端点，一个 MCP（`https://api.dataxapi.com/mcp`）5 个工具（`find` / `describe` / `call` / `read_more` / `account`）。`find` 与 `describe` 不花钱，调用失败不扣费。补的能力：小红书与抖音的内容和评论、蒲公英爆款榜与关联词、巨量算数趋势、微信指数、海外 4 大广告库。
- **新增红狐数据**：11 个平台各一个 MCP server，调研只配公众号 / 小红书 / 抖音 / B 站四个。独家强项是国内 8 站热榜一次拿 50 条。已知限制：广域库对中小账号常返回 0 条，查具体小号别用它。
- `check_sources.py` 增加这两个源，能力标签 `社媒 / 口碑 / 趋势 / 热榜`，可用 `--need 社媒` 单独查。
- `SKILL.md` 与 `agents/researcher.md` 的选源表增加三行：社媒口碑、话题热度、竞品广告。
- `references/search-sources-setup.md` 增两节接入卡（3.6 / 3.7），含两家的分工建议。

### 取舍说明

- **TikHub 不纳入**：定位是大批量采集（上百页扫库），调研是交互式少量查询，用不上。真要批量时走 social-data-hub 一类工具。
- **Apify 不纳入**：非标网页与 Google Maps 的兜底，调研偶尔用，不必进主线。
- 两家都按次计费、无包月，适合按需开。做 W1/W3/W6 不开也能跑。

---

## v2.0.0 — 2026-12-01

### 跨客户端通用（破坏性变化）

技能不再绑定 Claude Code。此前 `SKILL.md` 里写死了 `~/.claude/` 路径、`ToolSearch` / `DeferExecuteTool` 调用方式和 `subagent_type: "Researcher"`，换到 Codex 或 WorkBuddy 就断。

- 全部硬编码路径改为相对引用（`workflows/`、`references/`），技能装在哪由客户端决定
- 工具调用改为「能力描述 + 客户端映射表」，不再指定具体工具名
- 子代理启动给出各客户端写法；**没有子代理能力时降级为主线程顺序执行**，并标注 `executed_by: 主线程`
- `references/workbuddy-env.md` → `references/agent-env.md`：从「列本机清单」改为「怎么自查环境」，任何机器都适用
- `scripts/check_sources.py` 扩展客户端检测：WorkBuddy / Claude Code / Cursor / Windsurf / Cline / Claude Desktop / 通用 XDG；新增 `--config` 指定非默认路径
- 子代理定义内置于 `src/skills/research/agents/researcher.md`，技能自包含；`src/agents/` 保留一份供 Claude Code 的 agents 目录使用
- README 重写安装段，覆盖 6 类客户端

### 新增

- `references/output-templates.md`、`references/field-lessons.md`、`references/github-verify.md` 入库（此前只在本地）
- 搜索源接入的两份文档更新到 2026-09 口径：豆包搜索每月 500 次免费（旧的按套餐分级已作废）
- `SKILL.md` 新增 Step 0 客户端映射，开工前先确认四类能力是否齐备

### 保留

- L1/L2/L3 分级、W1-W6 场景模板、冲突消解纪律、官方文档引用五条、否定结论需附检索过程——全部不变

---

## v1.2.2 — 2026-09-13

### 子代理结论冲突消解 + 官方文档引用纪律

**起因**：一次真实的多路并行调研（线上课"教师多路巡看学生屏幕"能力对比）中，两个子代理给出了**互相矛盾的结论**——一个报"Zoom 支持无上限同时共享"，另一个报"Zoom 只支持 4 路"。主线程回官方文档复核后发现：4 路是 **Zoom Webinar** 的限制，**Meetings 场景官方原文为 "There are no limitation on how many participants can share simultaneously"**。两个子代理各对了一半，不复核就会把错误数字写进结论。

同一次调研还暴露了第二个更普遍的概念坑：把"**多人可以同时共享**"（权限）误读成"**教师能一屏同看多路**"（视图布局）——在会议/协作类产品里这两件事几乎从不一致。

#### SKILL.md

- Step 6「汇编质量检查」新增 **「冲突消解（强制，不可跳过）」** 小节：
  - 3 条必查触发信号（A/B 结论相反、同一功能跨产品线限制不同、仅二手源支撑）
  - 复核后必做的 3 件事（写正确结论+官方原文+复核链接；单独写「复核与纠错」节；未证实项移入待实测清单）
  - 附上述真实教训作为案例锚点
- 新增 **「复核与纠错」** 作为综合文档的标准章节（记录子代理原结论 → 复核结果 → 处理方式）

#### agents/researcher.md

- 新增 **「官方文档引用纪律（数字与能力类结论必守）」** 五条：
  1. 看清条款作用域（Meetings vs Webinars、免费版 vs 企业版…）
  2. 区分"权限"与"视图"（能不能开 ≠ 屏幕上同时渲染几路）
  3. 关键数字必须摘官方**原文片段**，而非转述
  4. 先定义术语再用术语（避免 "Multistreaming" 之类的术语撞车）
  5. 二手源必须降级标注"未获官方确认"
- 返回值模板新增 **「关键数字与作用域」** 表格（必填，作用域一栏不许留空）——**这是让主线程能自动识别"两个子代理其实在说不同场景"的机制**
- 注意事项补一条对应检查项

---

## v1.2.1 — 2026-05-26

### 公开分享准备

- 重写 README，面向朋友/外部使用者解释调研工作流引擎的定位、安装方式和触发示例
- 明确澄清当前路由是 L1/L2/L3 调研深度 + W1-W6 调研场景，不是 L1-L6
- 补充与早期 GitHub 仓库 `research-first-workflow`、`research-first-workflow-v2` 的关系说明
- 补充 Claude Code、Codex / 其他 Agent 的安装说明

---

## v1.1.0 — 2026-04-19

### 触发门修复 + 资产合并

#### 触发词补缺（根因修复）
- SKILL.md description：补了"信息查询（新版本/新功能/现状调研）"触发词
  - 根因：之前"调研 Claude Code 最新版本"这类信息查询任务不在触发词里，skill 自动识别不会命中

#### 命名与输出规范
- contexts/research.md 命名规则：补了中英文约定（通用产物英文，主题型中文）
- SKILL.md Step 8 输出模板：`{文件路径}` → `{绝对路径}`

#### 资产合并
- `docs/user-guide.md` ← 从 `~/AI工作流/docs/调研工作流/README.md` 迁入（用户说明文档）
- `docs/origins/`（7 篇）← 从 `~/AI工作流/docs/调研报告/调研方法/` 迁入（方法论奠基文档，2026-03-08 ~ 03-11）
- `archive/`（3 份旧 skill）← 从 `.agents/`、`.qoderwork/`、`Claude Code Skills/` 归档
- `src/` 同步为最新活跃版本（含触发词修复 + 命名规则修复）

#### 已知的外部调研资产（不迁入，仅记录）
- `~/.claude/memory-bank/research/`：63 个旧 Researcher 子代理报告（v2 时代保存路径）
- `~/AI工作流/docs/research/`：~50 个具体调研报告（工作流产物，不是工作流定义）
- `~/AI工作流/docs/调研报告/`：分类调研报告（上下文与记忆/多智能体/工具与平台/Harness）

---

## v1.0.0 — 2026-04-19

### 起因
Hermes Agent 调研任务的流程自审，发现三个结构性缺陷：温规则不可靠、Researcher 子代理无 MCP 工具、速度信号导致跳过元步骤。

### 变更

#### researcher.md v2 → v3
- **tools 列表**：6 → 20 个（新增 14 个 MCP 搜索工具：tavily×2, exa×2, context7×2, baidu×1, jina×1, brave×2, gitmcp×2, scrapling×1, hotnews×1）
- **搜索优先级表**：新增 9 行场景→首选/次选/兜底映射
- **保存路径**：`.claude/memory-bank/research/` → 项目级 `docs/research/{板块}/`（修复与 CLAUDE.md 的冲突）
- **输出模板**：新增 `[调研子代理 | tools: xxx×N | saved: path]` 模式标记

#### research-first skill → research skill
- **目录重命名**：`~/.claude/skills/research-first/` → `~/.claude/skills/research/`
- **name 字段**：`research-first` → `research`
- **description**：追加"用户可通过 `/research` 命令确定性激活"
- **内部路径**：所有 `research-first` 引用更新为 `research`

#### CLAUDE.md
- 第 14 行：`research-first skill` → `research skill（用户可用 /research 命令确定性激活）`（+7 字，零段落新增）

### 已验证的 MCP 工具（来自 ~/.claude.json 注册）
tavily-search, exa, context7, baidu-search, brave-search, jina, gitmcp, scrapling, hotnews

### 未变更
- `contexts/research.md`（分级规则不变）
- `workflows/W1-W6.md`（场景模板不变）
- SKILL.md 的 Step 1-8 主控流程（不变，只改路径引用）
