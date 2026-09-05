# 接入搜索与内容源 · 方法文档（给 AI Agent 看）

> 本文是 **research-workflow（调研工作流）** 的配套方法文档：教 Agent 为「用户 + 自己的 Agent 环境」接入五类搜索 / 内容源。
> 读者：**AI Agent**（Claude Code / Codex / WorkBuddy / Cline 等支持 MCP 的客户端）。执行者是 Agent，用户只做「机器做不了」的注册与付款。
> 事实核验时间：2026-09。价格与免费额度以各家官网实时页面为准。
> 配套的用户版（给真人看，含可直接复制给 AI 的开场话术）：见 [search-sources-user-guide.md](search-sources-user-guide.md)。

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

1. **探测现状**
   - 查该客户端已配置的 MCP 列表（如 `claude mcp list`、Codex/WorkBuddy 的连接器面板、或读 `~/.codex/config.toml` / `~/.workbuddy/mcp.json` / 项目 `.mcp.json`）。
   - 已存在同名 server → 检查 env 里是否已有 Key → 已有则跑一次验证命令确认能用，然后**跳过这家**。
   - CimiData 额外探测余额：调 `check_balance` 工具或查官网后台。
2. **生成待填配置**：把第 3 节对应模板中的 Key 值留空，其余写好。
3. **把第 3 节的「用户要做」清单精简成一屏**（用用户版指南的措辞，不要贴技术文档原文），连同注册链接一起给用户，然后**停在这里等用户**。

不要在同一轮把五家的注册链接一次全丢给用户。一家一家来。

---

## 3. 五家接入卡（每家：用户要做 / Agent 配置 / 验证 / 排查）

### 3.1 豆包搜索（火山引擎）—— 中文第一优先级

- 官网/控制台：https://console.volcengine.com/search-infinity/web-search-exp （先有火山引擎账号，完成个人或企业实名认证）
- 用户要做：① 登录火山引擎并实名 ② 在「豆包搜索」控制台开通服务 ③ 在「API Key 管理」创建 Key（`DOUBAO_SEARCH_API_KEY`；注意它不是方舟 `ARK_API_KEY`，是豆包搜索专用 Key）④ 把 Key 交给 Agent。
- 免费额度：每火山主账号每月 500 次搜索（个人/企业认证后生效），超量按量付费；默认约 10 QPS。
- Agent 配置（社区封装 `huashu-doubao-search`，把豆包搜索包成一个 `doubao_search` 工具，本机已验证可跑）：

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

  - 可选「AI 增强层」（上下文压缩、多信源交叉核查）需另配 `ARK_API_KEY`（火山方舟控制台 https://console.volcengine.com/ark 创建）。不需要增强层就只填 `DOUBAO_SEARCH_API_KEY`。
  - Claude Code 一条命令装：`claude mcp add doubao-search -e DOUBAO_SEARCH_API_KEY=你的Key -- npx -y github:alchaincyf/huashu-doubao-search`
  - 项目主页：https://github.com/alchaincyf/huashu-doubao-search
- 验证：调 `doubao_search` 工具，query 用中文（如「2026 年 AI 编程工具最新进展」），期望返回：多条结果、每条带来源名、URL、**精确到秒的发布时间**、千字级正文摘要。返回空/报错 → 检查 Key 是否在「豆包搜索」服务下创建（不是方舟）、账号是否已实名、是否触发当月 500 次上限。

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

## 4. 接入后的工具路由（写进调研执行时怎么选源）

| 调研内容 | 首选 | 备选/降级 |
|---|---|---|
| 中文资讯、实体问答、时效判断 | 豆包搜索 | WebSearch |
| 微信公众号文章/某个号动态/微信热度 | CimiData（主线程调用） | 让用户贴链接 + wechat-article-to-markdown 下载 |
| 英文语义搜索、找论文/博客/文档 | Exa | Tavily → Brave → WebSearch |
| Agent 需要网页正文全文 | Tavily `tavily_extract` / Exa contents | WebFetch（易被反爬时优先前两者） |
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
