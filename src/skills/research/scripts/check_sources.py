#!/usr/bin/env python3
"""探测调研工作流所需的搜索/内容源在本机的可用状态。

用法:
  python3 check_sources.py                 # 人类可读报告
  python3 check_sources.py --json          # 机器可读
  python3 check_sources.py --quiet         # 只输出结论与建议（给 Agent 判断用）
  python3 check_sources.py --need 中文,公众号,英文   # 只关心这几类能力的缺口

退出码: 0 = 全部就绪 / 无关心缺口; 3 = 存在缺口（Agent 据此决定是否提醒用户）

无第三方依赖。换机器或改过 MCP 配置后可直接重跑。
"""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

# ── 源定义 ──────────────────────────────────────────────────────────────
# server: 在各客户端 MCP 配置里可能出现的关键字（小写匹配）
# covers: 缺失时受影响的能力标签，供 --need 过滤
SOURCES = [
    {
        "key": "doubao-search",
        "name": "豆包搜索",
        "server": ["doubao-search", "doubao_search", "search-infinity", "askecho"],
        "env": ["DOUBAO_SEARCH_API_KEY", "ASK_ECHO_SEARCH_INFINITY_API_KEY"],
        "covers": ["中文", "国内", "时效"],
        "tier": "core",
        "why": "中文资讯与国内平台的检索质量、时效性最好一档（官方定位：面向大模型构建的搜索服务）",
    },
    {
        "key": "cimidata",
        "name": "CimiData 次幂数据",
        "server": ["cimidata", "cimi-data"],
        "env": ["CIMIDATA_APP_ID", "CIMIDATA_APP_SECRET"],
        "covers": ["公众号", "微信"],
        "tier": "core",
        "why": "微信公众号文章目前唯一稳定可搜的通道（直出 mp.weixin.qq.com 原文链接）",
    },
    {
        "key": "exa",
        "name": "Exa",
        "server": ["exa"],
        "env": ["EXA_API_KEY"],
        "covers": ["英文", "语义", "海外"],
        "tier": "core",
        "why": "按语义（意思）而非关键词找英文资料，擅长博客 / 论文 / 文档类社区内容",
    },
    {
        "key": "tavily",
        "name": "Tavily",
        "server": ["tavily"],
        "env": ["TAVILY_API_KEY"],
        "covers": ["英文", "正文", "抓取"],
        "tier": "core",
        "why": "为 Agent 优化的英文搜索 + 网页正文全文提取，是抓正文最省事的通道",
    },
    {
        "key": "brave-search",
        "name": "Brave Search",
        "server": ["brave"],
        "env": ["BRAVE_API_KEY"],
        "covers": ["英文", "兜底"],
        "tier": "optional",
        "why": "自有索引的英文搜索，作为英文侧的第二个独立来源（可选）",
    },
    {
        "key": "serper",
        "name": "Serper",
        "server": ["serper"],
        "env": ["SERPER_API_KEY"],
        "covers": ["兜底", "英文"],
        "tier": "optional",
        "why": "Google 结果 API，通用兜底，可配地区/语言",
    },
    {
        # 社媒内容与市场数据。调研里唯一的来源：用户在原帖/评论里怎么说的。
        # 5 个工具（find / describe / call / read_more / account），一个端点，配置最轻。
        "key": "dataxapi",
        "name": "DataXAPI",
        "server": ["dataxapi"],
        "env": ["DATAXAPI_API_KEY"],
        "covers": ["社媒", "口碑", "趋势", "海外"],
        "tier": "optional",
        "why": "21 平台内容与广告数据：小红书/抖音/B站/微博/知乎的笔记与评论、蒲公英爆款与关联词、巨量算数趋势、海外 4 大广告库。find 与 describe 不花钱，调用失败不扣费",
    },
    {
        "key": "redfox",
        "name": "红狐数据",
        "server": ["redfox"],
        "env": ["REDFOX_API_KEY"],
        "covers": ["社媒", "热榜"],
        "tier": "optional",
        "why": "国内 8 站热榜聚合、公众号 10w+ 与原创爆款榜、11 个平台的内容与账号搜索，国内直连",
    },
]


# 场景 → 起手源。来自 references/source-routing.md。
# 只列「最少够用」的源，不是全部；gh / WebSearch / WebFetch 不是 MCP，单独标注。
SCENARIOS = {
    "W1": (
        "方案发现：有没有现成工具 / 开源项目",
        ["gh", "exa", "doubao-search"],
        "GitHub 查存量（gh CLI，非 MCP）、Exa 按语义找换了说法的项目、豆包补中文方案",
    ),
    "W2": (
        "用户洞察：用户在抱怨什么",
        ["dataxapi", "redfox", "doubao-search"],
        "评论只在社媒里（DataXAPI）、话题热度看热榜（红狐）、公开报道用豆包",
    ),
    "W3": (
        "技术评估：能不能实现",
        ["exa", "tavily"],
        "Exa 语义找实现、Tavily 抓正文、官方文档用 WebFetch（非 MCP）",
    ),
    "W4": (
        "最佳实践：别人怎么做",
        ["doubao-search", "cimidata", "exa"],
        "中文实践多在公众号（CimiData）、英文方法论在博客与文档（Exa）、豆包补资讯",
    ),
    "W5": (
        "知识扩展：最近有什么新东西",
        ["doubao-search", "exa", "redfox"],
        "中文时效靠豆包、英文前沿靠 Exa、想判断真在火就加热榜",
    ),
    "W6": (
        "文献研究：学术上怎么看",
        ["exa"],
        "语义检索命中率高于关键词；论文库需另行接入",
    ),
}

MCP_CONFIG_PATHS = [
    # 常见客户端。装在哪由客户端决定，这里穷举已知默认位置，
    # 都不命中时用 --config 手动指定。
    ("WorkBuddy", "~/.workbuddy/mcp.json"),
    ("Claude Code", "~/.claude.json"),
    ("Cursor", "~/.cursor/mcp.json"),
    ("Windsurf", "~/.codeium/windsurf/mcp_config.json"),
    ("Cline (VS Code)", "~/Library/Application Support/Code/User/globalStorage/"
                        "saoudrizwan.claude-dev/settings/cline_mcp_settings.json"),
    ("Cline (VS Code, Linux)", "~/.config/Code/User/globalStorage/"
                               "saoudrizwan.claude-dev/settings/cline_mcp_settings.json"),
    ("Claude Desktop", "~/Library/Application Support/Claude/claude_desktop_config.json"),
    ("共享/项目级", "~/.mcp.json"),
    ("通用 XDG", "~/.config/mcp.json"),
]

CODEX_CONFIG = "~/.codex/config.toml"


def _load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def collect_server_names():
    """收集所有客户端配置里的 MCP server 名（小写）。

    返回 (enabled, disabled) 两个 dict，值均为来源描述。
    带 ``"disabled": true`` 的 server 归入后者 —— 被禁用的 server 等于调不到，
    不能算「已就绪」。
    教训（2026-09-26 实测）：~/.workbuddy/mcp.json 里 9 个 server 全部
    ``disabled: true``，旧版只数键名存在与否，照样报 ``SOURCES_OK (6/6)``，
    导致调研子代理在运行时才发现工具加载不到。
    """
    found = {}
    off = {}

    def _add(name, origin, spec):
        key = name.lower()
        if isinstance(spec, dict) and spec.get("disabled"):
            off.setdefault(key, origin)
        else:
            found.setdefault(key, origin)

    for label, raw in MCP_CONFIG_PATHS:
        p = Path(raw).expanduser()
        if not p.is_file():
            continue
        data = _load_json(p)
        if not isinstance(data, dict):
            continue
        servers = data.get("mcpServers")
        if isinstance(servers, dict):
            for k, v in servers.items():
                _add(k, f"{label} ({raw})", v)
        # Claude Code 也会把 mcpServers 挂在每个 project 下
        projects = data.get("projects")
        if isinstance(projects, dict):
            for pdata in projects.values():
                if isinstance(pdata, dict) and isinstance(pdata.get("mcpServers"), dict):
                    for k, v in pdata["mcpServers"].items():
                        _add(k, f"{label} (project)", v)

    # Codex: TOML 里的 [mcp_servers.xxx] 段；段内 enabled = false 同样视为禁用
    cp = Path(CODEX_CONFIG).expanduser()
    if cp.is_file():
        try:
            text = cp.read_text(encoding="utf-8", errors="ignore")
            marks = list(re.finditer(r"^\s*\[mcp_servers\.([^\]]+)\]", text, re.M))
            for i, m in enumerate(marks):
                name = m.group(1).strip().strip('"').lower()
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                body = text[m.end():end]
                origin = f"Codex ({CODEX_CONFIG})"
                if re.search(r"^\s*enabled\s*=\s*false", body, re.M):
                    off.setdefault(name, origin)
                else:
                    found.setdefault(name, origin)
        except Exception:
            pass

    return found, off


def env_keys_present():
    """环境变量 + 常见 key 文件里出现的 API Key 名。"""
    keys = {k for k in os.environ if k.isupper()}
    for raw in ("~/.claude/api-vault.env", "~/.workbuddy/api-vault.env", "~/.env"):
        p = Path(raw).expanduser()
        if p.is_file():
            try:
                for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    m = re.match(r"\s*(?:export\s+)?([A-Z0-9_]+)\s*=", line)
                    if m:
                        keys.add(m.group(1))
            except Exception:
                pass
    return keys


def evaluate(need=None):
    servers, off_servers = collect_server_names()
    envs = env_keys_present()
    results = []

    for src in SOURCES:
        # 子串匹配：server 键可能带前缀/后缀（如 brave-search 对 brave）
        hit = next(
            (name for name in servers if any(s in name for s in src["server"])), None
        )
        off_hit = next(
            (name for name in off_servers if any(s in name for s in src["server"])), None
        )
        env_hit = next((e for e in src["env"] if e in envs), None)

        if hit is not None:
            state = "ready"
        elif off_hit is not None:
            state = "disabled"  # 配好了但被显式禁用，同样调不到
        elif env_hit:
            state = "key_only"  # 有 Key 但没接成 MCP，仍然调不到
        else:
            state = "missing"

        matched = hit or off_hit
        results.append(
            {
                "key": src["key"],
                "name": src["name"],
                "state": state,
                "tier": src.get("tier", "optional"),
                "covers": src["covers"],
                "why": src["why"],
                "server_matched": matched,
                "source": (
                    servers.get(hit) or off_servers.get(off_hit)
                ) if matched else None,
                "env_found": env_hit,
            }
        )

    # 关心的缺口
    if need:
        wanted = [w.strip() for w in need.split(",") if w.strip()]
        gaps = [r for r in results if r["state"] != "ready" and set(r["covers"]) & set(wanted)]
        missing_caps = sorted({c for r in gaps for c in r["covers"] if c in wanted})
    else:
        gaps = [r for r in results if r["state"] != "ready"]
        missing_caps = sorted({c for r in gaps for c in r["covers"]})

    return results, gaps, missing_caps


def main():
    ap = argparse.ArgumentParser(description="探测调研工作流的搜索/内容源可用状态")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--quiet", action="store_true", help="只输出结论与建议")
    ap.add_argument("--need", default=None, help="只关心这些能力（逗号分隔，如 中文,公众号,英文）")
    ap.add_argument(
        "--config",
        action="append",
        default=[],
        metavar="PATH",
        help="额外的 MCP 配置文件路径（可重复）。配置在非默认位置时用，如 --config ./mcp.json",
    )
    ap.add_argument(
        "--for",
        dest="scenario",
        default=None,
        metavar="W1-W6",
        help="只看某个调研场景的起手源。如 --for W2 用户洞察该配哪几个",
    )
    args = ap.parse_args()

    for extra in args.config:
        MCP_CONFIG_PATHS.append((Path(extra).name, extra))

    results, gaps, missing_caps = evaluate(args.need)

    if args.scenario:
        code = args.scenario.upper()
        if code not in SCENARIOS:
            print(f"未知场景 {args.scenario}，可选：" + " / ".join(SCENARIOS))
            return 2
        title, keys, note = SCENARIOS[code]
        by_key = {r["key"]: r for r in results}
        print(f"{code} {title}")
        print("=" * 46)
        print(f"起手 {len(keys)} 个源（不是全部，按需再加）\n")
        missing = []
        for k in keys:
            if k == "gh":
                ok = shutil.which("gh") is not None
                print(f"  {'✓' if ok else '✗'} gh CLI —— 命令行工具，不是 MCP")
                if not ok:
                    missing.append("gh")
                continue
            r = by_key.get(k)
            if not r:
                print(f"  ? {k}{'':<20}未定义")
                continue
            mark = {"ready": "✓", "key_only": "~", "disabled": "~"}.get(r["state"], "✗")
            label = {"ready": "已就绪", "key_only": "有 Key 但未接 MCP",
                     "disabled": "已配置但被禁用"}.get(r["state"], "未配置")
            print(f"  {mark} {r['name']} —— {label}")
            if r["state"] != "ready":
                missing.append(r["name"])
        print(f"\n说明：{note}")
        if missing:
            print(f"缺：{'、'.join(missing)}")
            print("→ 缺源时按 source-routing.md 的降级路径走，并在报告里标注覆盖局限")
        else:
            print("→ 起手源齐了，可以开工。不够再加一个，别铺满。")
        return 0
    ready = [r for r in results if r["state"] == "ready"]
    untethered = [r for r in results if r["state"] == "key_only"]
    off_list = [r for r in results if r["state"] == "disabled"]
    # 核心源缺失才值得打断用户；可选增强（Serper / Brave）缺失不提醒
    core_gaps = [g for g in gaps if g.get("tier") == "core"]
    opt_gaps = [g for g in gaps if g.get("tier") != "core"]
    # 核心能力缺口 = 只由核心源覆盖的能力
    core_caps = sorted({c for g in core_gaps for c in g["covers"]})

    if args.json:
        print(
            json.dumps(
                {
                    "results": results,
                    "disabled_sources": off_list,
                    "gaps": gaps,
                    "core_gaps": core_gaps,
                    "optional_gaps": opt_gaps,
                    "missing_capabilities": missing_caps,
                    "core_missing_capabilities": core_caps,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 3 if core_gaps else 0

    if args.quiet:
        if not core_gaps:
            tail = f"，可选增强未接：{'、'.join(g['name'] for g in opt_gaps)}" if opt_gaps else ""
            print(f"SOURCES_OK ({len(ready)}/{len(SOURCES)} 已就绪){tail}")
            if off_list:
                print(f"注意：{'、'.join(r['name'] for r in off_list)} 已配置但被禁用（disabled: true），实际调不到")
        else:
            names = "、".join(f"{g['name']}({g['state']})" for g in core_gaps)
            print(f"SOURCES_GAP: {names}")
            print(f"缺失能力: {'、'.join(core_caps)}")
            if opt_gaps:
                print(f"另（可选，不必提醒用户）: {'、'.join(g['name'] for g in opt_gaps)}")
            print("引导用户接入的文档: references/search-sources-user-guide.md")
            print("技术配置方法: references/search-sources-setup.md")
        return 3 if core_gaps else 0

    print("调研工作流 · 信息源就绪状态")
    print("=" * 46)
    for r in results:
        mark = {"ready": "✓", "disabled": "⏸", "key_only": "~", "missing": "✗"}[r["state"]]
        tag = "" if r.get("tier") == "core" else "（可选）"
        if r["state"] == "ready":
            note = r["source"] or ""
        elif r["state"] == "disabled":
            note = f"已配置但被禁用（disabled: true）—— 仍无法调用；{r['source']}"
        elif r["state"] == "key_only":
            note = f"检测到 {r['env_found']}，但未接入 MCP —— 仍无法调用"
        else:
            note = "未配置"
        print(f" {mark} {r['name'] + tag:<18} {note}")

    print()
    if not core_gaps:
        print(f"核心源全部就绪（{len(ready)}/{len(SOURCES)}）。")
        if opt_gaps:
            print(f"可选增强未接：{'、'.join(g['name'] for g in opt_gaps)}（不影响调研，缺了不会提醒）")
        return 0

    print(f"核心源缺 {len(core_gaps)} 项，受影响的能力：{'、'.join(core_caps) if core_caps else '—'}")
    for g in core_gaps:
        print(f"  · {g['name']}：{g['why']}")
    if opt_gaps:
        print(f"  （可选、不必提醒：{'、'.join(g['name'] for g in opt_gaps)}）")
    if untethered:
        print("  注意：上面标 ~ 的项有 Key 但没接成 MCP，仍然调不到。")
    if off_list:
        print("  注意：上面标 ⏸ 的项已配置但被禁用（disabled: true），需先启用才能调用。")
    print()
    print("接入引导（给用户看的说明与话术）: references/search-sources-user-guide.md")
    print("接入方法（配置与验证命令）: references/search-sources-setup.md")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
