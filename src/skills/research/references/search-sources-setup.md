# 接入搜索与内容源 · 方法文档（给 AI Agent 看）

> 本文是 **research-workflow（调研工作流）** 的配套方法文档：教 Agent 为「用户 + 自己的 Agent 环境」接入七类搜索 / 内容源。
> **何时读**：用户在 Step 0 选择「现在接入」时；或某个源报错需要排查重配时。
> 读者：**AI Agent**（Claude Code / Codex / WorkBuddy / Cline 等支持 MCP 的客户端）。执行者是 Agent，用户只做「机器做不了」的注册与付款。
> 事实核验时间：2026-09-25。价格与免费额度以各家官网实时页面为准。
> 配套的用户版（给真人看，含可直接复制给 AI 的开场话术、"装与不装的区别"、豆包三个产品的辨析）：见 [search-sources-user-guide.md](search-sources-user-guide.md)。

---

## 0. 这个文档怎么用：两段式执行模型

接入任何一家服务都分两段，**Agent 只做段 A 与段 C，段 B 必须交棒给用户**：

```
段 A  Agent 自动（预配置）
  ├─ 探测：本机已有哪些工具 / 哪些已配置 / 有没有余额
  ├─ 生成配置模板、写好待填的 Key 占位
  ├─ 把「用户注册清单」整理成一页能看懂的操作说明
  ↓
段 B  用户人工（只有人能做）        ← 交接点
  ├─ 打开注册页 → 注册 / 登录 / 实名
  ├─ 开通服务 / 充值 / 订阅（涉及身份证、钱包、信用卡）
  ├─ 创建 API Key（可能还要短信 / 邮箱验证）
  ↓  把 Key 发给 Agent（粘贴到对话，或写入 Agent 提示的本地文件）
段 C  Agent 自动（收尾）
  ├─ 把 Key 写入 MCP 配置（不落 git、不进日志）
  ├─ 重启 / 重载工具
  ├─ 跑一次「最小真实验证」（见第 4 节每家验证命令）
  └─ 向用户汇报：装好了什么、每月免费额度多少、什么时候会开始花钱
```

**Agent 行为红线（必须遵守）**
1. **绝不代替用户注册、登录、充值、订阅、绑卡**——这些需要身份与资金，只能用户本人做。你只负责把「到哪、点什么、拿什么」讲清楚。
2. **拿到 Key 后只写入本地配置文件**（MCP 配置 / 环境变量文件），不写进 git 管理文件、不写进对话记录以外的明文文件、不回显完整 Key。
3. **一次只推进一家**，完成验证再开始下一家，避免让用户在一堆注册页之间晕头转向。默认顺序见第 5 节。
4. 用户说「不想弄了」→ 立刻停下，改用免费降级路径（WebSearch / WebFetch / 让用户自己贴链接），不纠缠、不推销。

---

## 1. 五个信息源：各自补哪块能力

| 源 | 类型 | 补什么 | 路由建议 | 成本模式 |
|---|---|---|---|---|
| **豆包搜索**（火山引擎官方） | 中文 AI 搜索 | 字节系信源（今日头条、抖音百科）、中文资讯、**千字级正文摘要**、发布时间精确到秒；国内直连 | 中文事实/资讯/时效查询的第一优先级 | 每月 500 次免费（实名个人/企业账号），超量按量 |
| **CimiData 次幂数据** | 微信公众号数据 API | **微信生态唯一稳定搜索通道**：微信搜一搜直出真实 `mp.weixin.qq.com` 链接，另含爆款文章、热榜、文章阅读/点赞数据 | 一切「搜公众号文章/盯某个号/查微信热度」的调研 | 按次充值扣费（约 0.01–0.1 元/次），无订阅 |
| **Exa** | 神经/语义搜索 | 按"意思"而非关键词搜英文网页，能读正文全文/摘要；擅长文档、博客、学术型内容 | 英文语义检索 + 正文抓取（网页被反爬时的替代） | 注册送 $20，此后每月送 $10，纯按量、无自动扣款风险 |
| **Brave Search** | 独立搜索引擎 API | 自有索引的 Web/News/Image/Video 结果，可选 AI 摘要 | 英文通用搜索兜底 | 每月送 $5 额度；**需绑外币信用卡**（门槛最高，见第 5 节可后置） |
| **Tavily** | Agent 专用搜索+提取 | 为 LLM 优化的搜索（低延迟）+ 网页正文提取/爬取/站点地图；MCP 工具齐全 | Agent 化调研的标准件：search → extract 链路 | 每月 1000 credits 免费（1 次基础搜索≈1 credit），升级才付费 |

**没接这些之前，调研会缺什么**：中文结果只有通用搜索引擎的二手摘要；公众号文章基本搜不到（微信内容不对通用引擎开放）；英文语义检索与正文全文能力弱；Agent 抓网页正文时频繁被反爬挡住。

---

## 2. 段 A 自动步骤（每家都一样）

对每一家服务执行：

1. **探测现状**——一条命令：

   ```bash
   python3 scripts/check_sources.py
   ```

   它扫各客户端的默认 MCP 配置位置（WorkBuddy / Claude Code / Cursor / Windsurf / Cline / 通用 XDG），并区分四种状态：已接入（ready）/ 只有 Key 但没接成 MCP（key_only，**仍然调不到**）/ 未配置（missing）。加 `--need 中文,公众号,英文` 可只问关心的能力。
   - 已就绪的源 → 跑一次验证命令确认真能用，然后**跳过这家**
   - CimiData 额外探测余额：调 `check_balance` 工具或查官网后台
2. **生成待填配置**：把第 3 节对应模板中的 Key 值留空，其余写好。
3. **把第 3 节的「用户要做」清单精简成一屏**（用用户版指南的措辞，不要贴技术文档原文），连同注册链接一起给用户，然后**停在这里等用户**。

不要在同一轮把几家的注册链接一次全丢给用户。一家一家来。

> ⚠️ **唯一可能要"翻墙"的环节**：多数 MCP server 的安装是从 GitHub 拉包（`npx -y github:...` / `uvx --from git+https://github.com/...`），国内网络下可能很慢或直接失败。**调 API 本身全都不需要代理**（豆包/CimiData 国内直连，Tavily/Exa API 可直连，Brave 需代理）。所以：拉包失败先查本机代理是否可用，别误判成"Key 配错了"。已配好 MCP 之后再拉包只发生在首次安装或升级时。

---

## 3. 接入卡（每家：用户要做 / Agent 配置 / 验证 / 排查）

### 3.1 豆包搜索（火山引擎）—— 中文第一优先级

- 官方定义（逐字）：**"豆包搜索是面向大模型构建的搜索服务，通过灵活 API 形式提供多垂类、多信源搜索能力，用于补充模型训练数据截止后的最新事实、核验信息出处、获取时效性内容，提升大模型回答的知识面和可信度。"** 原名"联网搜索 / 融合信息搜索"，2026-06-22 由 Agent Plan 的联网搜索（Beta）升级而来。
- 控制台入口：<https://console.volcengine.com/search-infinity>
  - 创建 Key：<https://console.volcengine.com/search-infinity/api-key>
  - 用量查询：<https://console.volcengine.com/search-infinity/web-search-interface>
  - 官方文档：产品简介 <https://www.volcengine.com/docs/87772/2272949>、权益与 FAQ <https://www.volcengine.com/docs/82379/2301412>、AI 工具接入指南 <https://www.volcengine.com/docs/87772/2297384>
- 用户要做：① 登录火山引擎并完成实名 ② 在「豆包搜索」控制台开通服务（**注意：是在豆包搜索控制台单独开通，不是火山方舟**）③ 创建 **豆包搜索专用 Key** ④ 把 Key 交给 Agent。
- 免费额度：以火山引擎**主账号**为维度，**每月 500 次**（每月 1 日重置），在所有开通方式下优先消耗；超量按量后付费；默认约 10 QPS。
  > 额度规则变更史：2026-07-01 前为按 Agent Plan 套餐分级（Small 50 / Medium 150 / Large 400 / Max 800 次）；**现行口径只有"每月 500 次"这一种**。用户若看到旧资料提到分级额度，以 500 次为准。
- 两个版本，按调研内容选：**Global 版**覆盖全球站点、摘要长度可调（单次最多 20 条）；**Custom 版**时延更低（官方标称平均 700ms）、支持行业领域与权威分级、单次最多 50 条、**可直接返回网页正文（txt/markdown）**。国内/中文选题优先 Custom，海外选题用 Global。具体走哪版取决于所选接入方式。
- 能力：网页搜索（标题/来源站点/URL/摘要/正文）、多模态搜图、权威来源过滤、时间范围筛选（近一天/周/月/年或自定义区间）、Query 改写（口语化问题自动改写）。

**给用户解释三个"豆包"的区别**（几乎每个用户都会问）：

| | 是什么 | 能否被 Agent 调用 |
|---|---|---|
| 豆包 App | 消费级聊天应用，自带联网搜索 | ❌ 不提供对外搜索接口 |
| 豆包大模型（火山方舟 Doubao / Seed） | 生成/推理模型，方舟的 `ARK_API_KEY` 是给它的 | ⚠️ 只能生成，不能搜网页；模型知识有截止日期 |
| **豆包搜索** | 独立的搜索 API 服务 | ✅ 就是这一层要装 |

两把钥匙在同一个火山引擎账号下但服务不同：**方舟 Key 不能用来搜网页，必须到豆包搜索控制台单独创建。**

- Agent 配置（社区封装 `huashu-doubao-search`，把豆包搜索包成一个 `doubao_search` 工具，**本机已验证可跑**）：

```json
{
  "mcpServers": {
    "doubao-search": {
      "command": "npx",
      "args": ["-y", "github:alchaincyf/huashu-doubao-search"],
      "env": {
        "DOUBAO_SEARCH_API_KEY": "<火山豆包搜索控制台创建的Key>"
      }
    }
  }
}
```

  - 官方接入方式（2026-09 新增，适合愿意用官方包的场景；需已装 `uv` / `uvx`，本机已具备）：
    - 官方 MCP Server：`uvx --from git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity mcp-server-askecho-search-infinity`，env 变量名是 `ASK_ECHO_SEARCH_INFINITY_API_KEY`（**与社区封装的 `DOUBAO_SEARCH_API_KEY` 不同名，别混用**）
    - 官方 Skill：`npx skills add https://skills.volces.com/skills/bytedance/agentkit-samples -s byted-web-search --agent claude-code`
    - 走 Agent Plan 套餐开通的路径还需在控制台 Harness 里打开豆包搜索抵扣开关，并使用 Agent Plan 专属 Key
  - 可选「AI 增强层」（上下文压缩、多信源交叉核查）需另配 `ARK_API_KEY`（火山方舟控制台创建）。不需要增强层就只填搜索 Key。
  - Claude Code 一条命令装：`claude mcp add doubao-search -e DOUBAO_SEARCH_API_KEY=你的Key -- npx -y github:alchaincyf/huashu-doubao-search`
  - 项目主页：https://github.com/alchaincyf/huashu-doubao-search
- 验证：调 `doubao_search` 工具，query 用中文（如「2026 年 AI 编程工具最新进展」），期望返回：多条结果、每条带来源名、URL、**精确到秒的发布时间**、千字级正文摘要。返回空/报错 → 依次查：Key 是否在「豆包搜索」服务下创建（不是方舟）、账号是否已实名、是否触发当月 500 次上限。

### 3.2 CimiData 次幂数据 —— 微信公众号（微信生态唯一稳定通道）

- 官网：https://www.cimidata.com （次幂数据）。API 开通入口在站内「API 服务 / API 密钥管理」（官方文档托管于其 ShowDoc 文档站，需登录可见）。
- 用户要做：① 注册/登录 ② 开通 API 服务，拿到 **AppID + AppSecret** ③ 小额充值（按次扣费：搜索约 0.05 元/次、文章正文约 0.01 元/次、爆款榜单约 0.1 元/次；充 10 元约够 200 次搜索）④ 把 AppID/AppSecret 给 Agent。
- MCP：无官方 MCP server，使用社区开源封装（MIT）https://github.com/oychao1988/cimi-data-mcp 。它把搜一搜/历史文章/正文/榜单等包成 13 个 MCP 工具（`search_articles_wechat`、`get_article_content_full`、`check_balance` 等）。
- 安装与配置（二选一）：
  - 全局安装：`npm install -g cimi-data-mcp`，然后 MCP 配置 command 指向全局包（不同客户端写法不同，可用 `node <全局包路径>/index.js`）。
  - 克隆到本地：`git clone https://github.com/oychao1988/cimi-data-mcp.git && cd cimi-data-mcp && npm install`，配置如下（本机已验证）：

```json
{
  "mcpServers": {
    "cimidata": {
      "command": "node",
      "args": ["/绝对路径/cimi-data-mcp/index.js"],
      "env": {
        "host": "https://www.cimidata.com/",
        "app_id": "<用户后台的AppID>",
        "app_secret": "<用户后台的AppSecret>"
      }
    }
  }
}
```

- 验证：先调 `check_balance`（免费）——能返回余额即配置成功；再用 `search_articles_wechat` 搜一个关键词，期望返回带**真实 `mp.weixin.qq.com` 链接**的结果（这是搜狗通道失效后直出真链接的可靠方式）。余额为 0 → 提示用户充值。
- 花钱纪律：脚本/工具若有预算参数先设小（如默认 100 单位≈1 元），先搜 1 页看质量再决定加页；接口有频率限制，不要并发轰炸。

### 3.3 Exa —— 英文语义搜索 + 正文全文

- 官网/控制台：https://dashboard.exa.ai （注册无需绑卡）。Key 在 `dashboard.exa.ai/api-keys` 创建，UUID 格式，仅显示一次。
- 免费额度：注册送 **$20**（约 2800 次基础搜索），此后**每月自动送 $10**；搜索约 $7/千次、正文 $1/千页。纯预付费按量，不主动充值不会产生账单——对用户最无风险的一家之一。
- Agent 配置（官方 `exa-mcp-server`；也可用远程 MCP `https://mcp.exa.ai/mcp`，免 Key 有限流）：

```json
{
  "mcpServers": {
    "exa": {
      "command": "npx",
      "args": ["-y", "exa-mcp-server"],
      "env": { "EXA_API_KEY": "<dashboard.exa.ai 创建的Key>" }
    }
  }
}
```

- 验证：调 MCP 的 `web_search_exa`，query 用英文，`numResults: 3`，期望返回带标题/URL/正文摘要的结果。或用 curl：

```bash
curl -X POST https://api.exa.ai/search \
  -H "x-api-key: $EXA_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"AI agents survey","numResults":3}'
```

- 排查：401 → Key 复制不完整（UUID 全量）；空结果 → 换英文关键词或 `type: "auto"`。

### 3.4 Brave Search API —— 英文独立索引兜底（可选，门槛最高）

- 注册：https://api-dashboard.search.brave.com/register —— 邮箱注册，**必须绑一张外币信用卡（Stripe）**，免费额度内不扣款但卡要能验证。中国大陆用户通常还需要代理才能访问官网与 API。
- 额度（2026 年现行）：无独立免费档；每账户每月送 **$5 credits**（约 1000 次搜索）；最低按量计费约 $5/千次。Key 形如 `BS...`，请求头用 `X-Subscription-Token`。
- Agent 配置（官方包）：

```json
{
  "mcpServers": {
    "brave-search": {
      "command": "npx",
      "args": ["-y", "@brave/brave-search-mcp-server"],
      "env": { "BRAVE_API_KEY": "<api-dashboard 生成的 subscription token>" }
    }
  }
}
```

- 验证（curl）：

```bash
curl -s "https://api.search.brave.com/res/v1/web/search?q=AI+agents" \
  -H "Accept: application/json" -H "X-Subscription-Token: $BRAVE_API_KEY"
```

- 处置建议：**把这家放在最后一档**。用户没有外币卡、或网络到不了 Brave，就明确告知「这家的能力由 Tavily/Exa 覆盖，不接不影响」，不要为了它折腾用户。

### 3.5 Tavily —— Agent 化调研标准件

- 注册/控制台：https://app.tavily.com （邮箱/GitHub/Google 登录，免费档**不需要信用卡**）。Key 在 API Keys 页生成，前缀 `tvly-`。
- 免费额度：每月 **1000 credits** 重置（1 次基础搜索 ≈ 1 credit）；最低付费档约 $30/月（4000 credits）或按量 $0.008/credit。工具：`tavily_search` / `tavily_extract` / `tavily_crawl` / `tavily_map`（新版另含 research/search_context）。
- Agent 配置（两种，任选）：
  - 远程 URL（官方推荐，无需本地进程）：`https://mcp.tavily.com/mcp/?tavilyApiKey=<key>`
  - 本地：

```json
{
  "mcpServers": {
    "tavily": {
      "command": "npx",
      "args": ["-y", "tavily-mcp@latest"],
      "env": { "TAVILY_API_KEY": "<app.tavily.com 创建的Key>" }
    }
  }
}
```

- 验证（curl）：

```bash
curl -X POST https://api.tavily.com/search \
  -H "Authorization: Bearer $TAVILY_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"latest AI news"}'
```

- 期望 HTTP 200 且返回 `results` 数组。大陆直连 API 延迟可能 200–400ms 属正常；401 → Key 过期或多了空格。

---

### 3.6 DataXAPI —— 社媒内容与市场数据（调研补空白的那家）

前面五家解决的是「网上写了什么」。这一家解决「人在社交平台上怎么说的」——用户洞察、竞品口碑、趋势判断，只能从这类源里拿。

- 官网 / 控制台：<https://dataxapi.com>。Key 前缀 `dx_`。
- **AI 接入文档**：<https://dataxapi.com/agents.md>（专门写给 Agent 看的四步流程，中文版在页面下半部分）。让 Agent 读这个地址即可自助接入。
- 覆盖：21 平台、254 个端点。调研常用的几类：
  - 小红书笔记搜索与详情、抖音视频搜索、B 站 / 微博 / 知乎内容
  - **蒲公英爆款榜与关联词**（找选题、拓词）
  - **巨量算数**关键词指数与达人趋势
  - **海外 4 大广告库**（Meta / Google / TikTok / LinkedIn）
  - 微信指数、公众号低粉爆文
- MCP 配置（Streamable HTTP，一个端点、5 个工具）：

```json
{
  "mcpServers": {
    "dataxapi": {
      "type": "http",
      "url": "https://api.dataxapi.com/mcp",
      "headers": { "Authorization": "Bearer <你的 dx_ Key>" }
    }
  }
}
```

  - Codex 用 `~/.codex/config.toml`：`[mcp_servers.dataxapi]` + `url` + `bearer_token_env_var = "DATAXAPI_API_KEY"`
  - 有 Node 20+ 时一条命令写入：`npx dataxapi setup --client claude-code,cursor,codex`

- **5 个工具，分工很清楚**：

| 工具 | 做什么 | 收费 |
|---|---|---|
| `find` | 用大白话（中英文都行）描述需求，返回最多 5 个可用端点，带参数、价格和现成调用 | **免费** |
| `describe` | 看 1-5 个端点的契约：参数含义与取值、返回字段、分页、价格上限、示例 | **免费** |
| `call` | 取一页数据 | 按次/按条/按分钟，**出错不扣费** |
| `read_more` | 读 `call` 被截断的余下部分，或换一个视图 | 免费，不重新拉取 |
| `account` | 余额、预算、消费；单次调用的明细；按天或按能力的用量；各能力在线状态 | 免费 |

- **正确用法是 `find` → `describe` → `call`**，不要猜端点名。
- 验证：不填 Key 也能调 `account` 的 status 看各能力是否在线；填了 Key 调 `account` 的 balance 看余额。
- 排查：`find` 说「Nothing matched word for word」不是失败——它会退回列出该平台的全部能力，从中挑一个即可。中文口语词（如「吐槽」「差评」）可能不命中词表，改用「评论」「笔记」这类平台术语更准。
- 成本：从 \$0.0003/次起，海外主流 \$0.002，小红书/微信类 \$0.015–0.06。失败不扣费。

### 3.7 红狐数据 RedFoxHub —— 热榜与爆款（补充，按需）

- 官网：<https://redfox.hk>。MCP 接入说明：<https://redfox.hk/mcp>。
- 特点：11 个平台**各一个独立 MCP server**（远程 Streamable HTTP），URL 形如 `https://mcp.redfox.hk/<平台>/mcp`，认证走 header `REDFOX_API_KEY`。
- 调研值得配的只有四个平台：

| server | URL | 为什么配 |
|---|---|---|
| 公众号 | `https://mcp.redfox.hk/gongzhonghao/mcp` | 16 个工具，含 10w+ 榜、原创爆款榜、综合实力榜 |
| 小红书 | `https://mcp.redfox.hk/xiaohongshu/mcp` | 15 个工具，含每日/七日爆款笔记榜 |
| 抖音 | `https://mcp.redfox.hk/douyin/mcp` | 16 个工具，含广域库搜索 |
| B 站 | `https://mcp.redfox.hk/bilibili/mcp` | 8 个工具 |

```json
{
  "mcpServers": {
    "redfox-gongzhonghao": {
      "url": "https://mcp.redfox.hk/gongzhonghao/mcp",
      "headers": { "REDFOX_API_KEY": "<你的 Key>" }
    }
  }
}
```

- 独家强项：**国内 8 站热榜聚合**（抖音/快手/小红书/微博/B站/知乎/头条/百度），一次拿 50 条。做「最近大家在聊什么」这类判断时最省事。
- 成本：¥0.02–0.06/次，阶梯递减。实测一次小红书笔记搜索扣 0.4 积分。
- **已知限制**：广域库对中小账号常返回 0 条（视频号尤其明显）。查具体某个中小号时不要指望它，改用 DataXAPI 或 TikHub。

> **两家怎么分工**：要「热点和爆款榜」用红狐，国内直连、一次拿全；要「某话题下的真实内容和评论」用 DataXAPI，端点多、可按时间与排序筛、失败不扣费。两家都按次计费，没有包月，适合按需开。

---

## 4. 接入后的工具路由（写进调研执行时怎么选源）

| 调研内容 | 首选 | 备选/降级 |
|---|---|---|
| 中文资讯、实体问答、时效判断 | 豆包搜索 | WebSearch |
| 微信公众号文章/某个号动态/微信热度 | CimiData（主线程调用） | 让用户贴链接，用 `wechat-search-download` 的 `wx_plain.py` 直连抓正文 |
| 英文语义搜索、找论文/博客/文档 | Exa | Tavily → Brave → WebSearch |
| Agent 需要网页正文全文 | Tavily `tavily_extract` / Exa contents | WebFetch（易被反爬时优先前两者） |
| **用户在原帖/评论里怎么说的**（口碑、痛点、使用场景） | **DataXAPI**（`xiaohongshu.notes.search`、`douyin.videos.search`，再按编号取评论） | 红狐对应平台的内容搜索 |
| **什么人在聊、话题热度多高** | **红狐热榜**（8 站一次拿 50 条） | DataXAPI `trends/*` 或巨量算数 |
| **找爆款、拓选题** | DataXAPI 蒲公英爆款榜与关联词 | 红狐 10w+ 榜 / 小红书爆款榜 |
| **竞品在投什么广告**（出海调研） | DataXAPI 海外 4 大广告库 | Apify 专用 Actor |
| 通用兜底 | WebSearch / Tavily | — |

已有更偏好配置（如 WorkBuddy 已装豆包搜索 MCP）时，按该环境的实测优先级执行，不必照抄此表。

---

## 5. 给用户的推进顺序建议（Agent 拿着这个节奏走）

1. **第一批（中文刚需，先接）**：豆包搜索 → CimiData。都不需要外币卡、国内直连、免费/小额即可用。多数用户到这里就已覆盖 80% 场景。
2. **第二批（英文与抓取，推荐）**：Tavily → Exa。注册免费、不用绑卡，每月白送额度足够个人调研。
3. **第三批（可选）**：Brave Search。只有用户自己有外币卡且愿意为「多一个英文源」折腾时才接；否则明确跳过。

> 段 B 交接话术模板（Agent 在每次交棒时打印给用户）：
> 「接下来需要你花约 X 分钟做一件事：打开 <链接>，[注册/登录]→[开通/充值]→[创建 API Key]。做完把 Key 发给我（形如 <格式示例>），我负责配置和验证。如果卡在哪一步，把页面提示原样发我。」

---

## 6. 常见问题

- **Key 安全吗？** 每家 Key 只写进本机 MCP 配置，Agent 不把它写进 git、日志或任何会被分享的文件。用户可随时在官网后台吊销重建。
- **用户不想注册任何一家？** 完全可以。调研工作流会降级：中文用 WebSearch、公众号让用户提供链接后走免费下载、英文用 WebSearch 兜底。接入是为了召回率与一手信源，不是硬前提。
- **会不会悄悄扣钱？** 豆包/CimiData/Exa/Tavily 都是「先有额度/预充值，用超才需要主动付费」模式，不会自动从卡里扣；唯一必须绑卡的是 Brave（按量，额度内不扣）。Agent 有责任在交棒前把「免费额度是多少、什么时候才会产生费用」讲清楚。
- **一次接 5 家太多？** 按第 5 节分三批，接完第一批就可以开始干活，后两批随时可补。
