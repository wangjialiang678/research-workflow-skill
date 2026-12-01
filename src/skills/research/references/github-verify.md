# GitHub 核实与选型筛选

> 用途：调研中要核实项目真实状态（star / license / 维护活跃度）、或在 GitHub 上筛候选项目时读这份。
> 前置：`gh` 用绝对路径（先 `command -v gh` 查，再确认 `gh auth status` 已登录）。**不要用 `curl api.github.com`**——匿名配额 Search 10/分钟、Core 60/小时，会被同 IP 的其他进程瞬间打满。

## 批量核实（省往返）

```bash
GH=$(command -v gh)
for r in owner1/repo1 owner2/repo2; do
  echo "--- $r"
  $GH api "repos/$r" --jq '{stars:.stargazers_count, license:(.license.spdx_id // "NONE"), pushed:.pushed_at, archived:.archived}'
done
```

精确计数（避免 `--json` 过滤语法差异导致返回空）：

```bash
$GH api "search/repositories?q=topic:xxx+created:>2026-01-01&per_page=1" --jq .total_count
```

## 取文件内容与目录树

```bash
# 取 LICENSE 原文（判断"是否真开源"只能靠这一步）
$GH api repos/{owner}/{repo}/contents/LICENSE -H "Accept: application/vnd.github.raw"
# 旧写法 --jq '.content' 必须补 tr -d '\n' | base64 -d，否则 base64 折行导致解码失败、grep 返回 0 行，
# 会让人误以为"文件里没有这个关键词"

# 看目录树（核实"某功能是否真的存在"，比读文档可靠）
$GH api repos/{owner}/{repo}/contents/{path} --jq '.[].name'
```

## 五个踩过的坑

1. **`--jq .content | base64 -d` 静默失败** → 用 `-H "Accept: application/vnd.github.raw"`。
2. **字段名两套**：`gh search repos` 用 `stargazersCount`，`gh repo view` 用 `stargazerCount`；写错会报 `Unknown JSON field` 并列出全部可用字段（可借机自检）。
3. **`gh repo view --json homepage` 不存在**，正确字段是 `homepageUrl`。
4. **`total_count` 分两种情形，处置相反**：
   | 现象 | 判定 | 处置 |
   |---|---|---|
   | 同一检索式连测结果不同 | 真·不稳定 | 降级为量级参考，或弃用 |
   | 连测 N 次完全一致，但换 query 写法差一倍 | **语义被污染** | 查清污染源再用 |
   实例：`filename:AGENTS.md` 连测 4 次都是 964,608，换 `path:/+filename:AGENTS.md` 得 505,856——因为 `filename:` 不区分大小写且不限路径深度，会同时命中仓库根文件、嵌套文件、以及 GitHub Copilot 的 persona 文件（另一个东西）。同理 `filename:SKILL.md` 会命中所有技能的 SKILL.md，得到数百万级假阳性。
   **规则：引用"某约定被多少项目采用"之前，先问这个 query 会不会把同名不同物混进来。**
5. **`search/code` 常返回 `total_count: 0`**（权限/索引限制），**不要据此断言"不存在"**，改用目录树核实。

## 限速的连锁后果

子代理若撞限速（4 次调用全失败是发生过的），它报告里所有"查不到 X"的结论性质是「**未查到**」而非「**不存在**」，证据强度必须降一级，并在汇编报告与 INDEX 的「争议与复核」里显式记录这条限定——不要让它伪装成"已验证不存在"。

## 筛选阈值（W1 方案发现 / W3 技术评估用）

| 指标 | 阈值 | 原因 |
|------|------|------|
| Stars | > 100 | 基本质量保证 |
| 最近更新 | < 6 个月 | 活跃维护 |
| License | MIT / Apache / BSD | 商用友好。**`license` 字段为 `NOASSERTION` 时几乎都是"自有许可/保留所有权利"，必须读 LICENSE 原文才能当开源** |
| Issues 关闭率 | > 50% | 维护者响应 |
| 有 README | 必须 | 基本文档 |
| 依赖数量 | 越少越好 | 轻量优先 |
| TypeScript | 优先 | 类型安全 |
| 测试覆盖 | 有则加分 | 代码质量 |

## 输出格式（Top 3）

每个项目给：项目名 + Stars + 链接、一句话描述、适用场景、潜在问题。

## 采用决策

| 方式 | 条件 | 行动 |
|------|------|------|
| 🟢 直接使用 | 功能完全匹配、维护良好、依赖可接受 | 安装并集成 |
| 🟡 借鉴实现 | 功能部分匹配、或依赖过重 | 读核心源码，理解关键逻辑后自己实现 |
| 🔵 参考 | 方向有启发但不可直接用 | 记入调研报告，不进实现 |
| ⚪ 自己写 | 无匹配或都不合适 | 从零实现 |
