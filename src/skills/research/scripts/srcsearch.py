#!/usr/bin/env python3
"""按能力检索，自动降级。调研工作流的统一取数入口。

为什么要有这个脚本：调研时真正的问题不是「有哪些源」，而是「这个源没装 / 额度用完 / 
MCP 没加载时，我还能不能用别的拿到同样的东西」。脚本把每条能力写成一条源链，
首选不通就自动换下一家；首选通了就停，不再调后面的（省钱、省时间、少噪音）。

用法：
  python3 srcsearch.py <能力> "<查询词>" [--limit N] [--only 源名] [--json]

能力：
  wechat   公众号文章（按关键词）
  xhs      小红书笔记
  douyin   抖音视频
  bili     B站视频
  en       英文网页（Exa / Tavily）
  hot      中文热榜（红狐）

示例：
  python3 srcsearch.py wechat "AI 模拟面试"
  python3 srcsearch.py xhs "AI 面试 体验" --limit 5
  python3 srcsearch.py en "AI interview copilot real-time" --json
  python3 srcsearch.py wechat "AI 面试" --only redfox   # 强制指定源，用于横向对比

退出码：0 成功 / 3 全部源失败 / 2 参数错误

环境变量（任一方式提供即可）：
  REDFOX_API_KEY / DATAXAPI_API_KEY / EXA_API_KEY / TAVILY_API_KEY
  或写在 ~/.claude/api-vault.env / ~/.workbuddy/api-vault.env（export 前缀可省略）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

VAULTS = ["~/.claude/api-vault.env", "~/.workbuddy/api-vault.env", "~/.env"]
TIMEOUT = 60


# ── 凭据：只读内存，绝不回显 ────────────────────────────────────────────────
def load_key(name: str) -> str:
    v = os.environ.get(name, "").strip()
    if v:
        return v
    for raw in VAULTS:
        p = Path(raw).expanduser()
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(rf"^\s*(?:export\s+)?{re.escape(name)}\s*=\s*(.+)$", txt, re.M)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    return ""


# ── MCP over HTTP（红狐、DataXAPI 都走这个） ────────────────────────────────
def mcp_call(url: str, headers: dict, tool: str, args: dict) -> dict:
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": tool, "arguments": args}}
    h = {"Content-Type": "application/json",
         "Accept": "application/json, text/event-stream", **headers}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read().decode("utf-8", "replace")
    if raw.lstrip().startswith("{"):
        return json.loads(raw)
    for line in raw.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    raise RuntimeError(f"无法解析返回：{raw[:120]}")


def _mcp_text(resp: dict) -> str:
    r = resp.get("result") or {}
    if r.get("isError"):
        raise RuntimeError(str(r)[:300])
    for c in r.get("content", []):
        if c.get("text"):
            return c["text"]
    return json.dumps(r, ensure_ascii=False)


def _json_or_text(t: str):
    t = t.strip()
    if t.startswith("{") or t.startswith("["):
        try:
            return json.loads(t)
        except json.JSONDecodeError:
            pass
    return t


# ── 各源的取数实现 ─────────────────────────────────────────────────────────
def fetch_redfox_wechat(q: str, limit: int) -> list[dict]:
    k = load_key("REDFOX_API_KEY")
    if not k:
        raise RuntimeError("缺 REDFOX_API_KEY")
    resp = mcp_call("https://mcp.redfox.hk/gongzhonghao/mcp",
                    {"REDFOX_API_KEY": k},
                    "wechat_search_articles", {"keyword": q, "offset": 0})
    data = _json_or_text(_mcp_text(resp))
    out = []
    for it in (data.get("list") if isinstance(data, dict) else []) or []:
        out.append({"title": it.get("title"), "author": it.get("author"),
                    "time": it.get("publishTime"), "url": it.get("workUrl"),
                    "reads": it.get("readCount")})
    return out[:limit]


def fetch_redfox_xhs(q: str, limit: int) -> list[dict]:
    k = load_key("REDFOX_API_KEY")
    if not k:
        raise RuntimeError("缺 REDFOX_API_KEY")
    resp = mcp_call("https://mcp.redfox.hk/xiaohongshu/mcp",
                    {"REDFOX_API_KEY": k},
                    "xiaohongshu_search_articles", {"keyword": q, "offset": 0})
    data = _json_or_text(_mcp_text(resp))
    out = []
    for it in (data.get("list") if isinstance(data, dict) else []) or []:
        out.append({"title": (it.get("workDesc") or "")[:60],
                    "author": it.get("accountNickname"),
                    "likes": it.get("workLikedCount"),
                    "url": it.get("workUrl")})
    return out[:limit]


def _dataxapi(cap: str, q: str, limit: int) -> list[dict]:
    k = load_key("DATAXAPI_API_KEY")
    if not k:
        raise RuntimeError("缺 DATAXAPI_API_KEY")
    resp = mcp_call("https://api.dataxapi.com/mcp",
                    {"Authorization": f"Bearer {k}"},
                    "call", {"capability": cap, "query": q})
    # 返回是「一行摘要 + 每行一个 JSON」，不是单个 JSON 数组
    text = _mcp_text(resp)
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if not items:
        whole = _json_or_text(text)
        if isinstance(whole, list):
            items = whole
        elif isinstance(whole, dict):
            for v in whole.values():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    items = v
                    break
    out = []
    for it in items[:limit]:
        # 作者可能是 dict（{"name": ...}）
        au = it.get("author")
        if isinstance(au, dict):
            au = au.get("name") or au.get("nickname")
        mt = it.get("metrics") if isinstance(it.get("metrics"), dict) else {}
        out.append({"title": (it.get("title") or it.get("desc") or it.get("text") or "")[:70],
                    "author": au or it.get("nickname") or it.get("account"),
                    "time": it.get("publish_time") or it.get("published_at") or it.get("time"),
                    "url": it.get("url") or it.get("link"),
                    "reads": mt.get("likes") or it.get("read_count") or it.get("reads")})
    return out


def fetch_dataxapi_wechat(q, limit):  return _dataxapi("wechat.posts.search", q, limit)
def fetch_dataxapi_xhs(q, limit):     return _dataxapi("xiaohongshu.notes.search", q, limit)
def fetch_dataxapi_douyin(q, limit):  return _dataxapi("douyin.videos.search", q, limit)


def fetch_exa(q: str, limit: int) -> list[dict]:
    k = load_key("EXA_API_KEY")
    if not k:
        raise RuntimeError("缺 EXA_API_KEY")
    body = json.dumps({"query": q, "numResults": limit,
                       "contents": {"text": {"maxCharacters": 400}}}).encode()
    req = urllib.request.Request("https://api.exa.ai/search", data=body,
                                 headers={"x-api-key": k,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        data = json.loads(r.read())
    return [{"title": it.get("title"), "url": it.get("url"),
             "published": it.get("publishedDate"),
             "text": (it.get("text") or "")[:160]}
            for it in data.get("results", [])[:limit]]


def fetch_tavily(q: str, limit: int) -> list[dict]:
    k = load_key("TAVILY_API_KEY")
    if not k:
        raise RuntimeError("缺 TAVILY_API_KEY")
    body = json.dumps({"query": q, "max_results": limit,
                       "search_depth": "basic"}).encode()
    req = urllib.request.Request("https://api.tavily.com/search", data=body,
                                 headers={"Authorization": f"Bearer {k}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        data = json.loads(r.read())
    return [{"title": it.get("title"), "url": it.get("url"),
             "published": it.get("published_date"),
             "text": (it.get("content") or "")[:160]}
            for it in data.get("results", [])[:limit]]


# ── 源链：顺序即优先级。首选通了就不再调后面的 ──────────────────────────────
CHAINS = {
    # 实测（2026-12-01，同一 query「AI 模拟面试」）：CimiData 一次 36 条、含深度媒体与
    # 实测横评，质量最高；DataXAPI 5 条能捞到技术号；红狐偏机构推广文。CimiData 只能走
    # MCP，脚本调不到，所以这里从 DataXAPI 起。
    "wechat": [("dataxapi", fetch_dataxapi_wechat), ("redfox", fetch_redfox_wechat)],
    "xhs":    [("dataxapi", fetch_dataxapi_xhs), ("redfox", fetch_redfox_xhs)],
    "douyin": [("dataxapi", fetch_dataxapi_douyin)],
    "en":     [("exa", fetch_exa), ("tavily", fetch_tavily)],
}
NOTES = {
    "wechat": "CimiData 质量最高（一次 36 条、有深度媒体与横评）但只能走 MCP；本脚本从 DataXAPI 起，是兜底路径",
    "xhs": "先 DataXAPI（可按时间与排序筛、失败不扣费），红狐兜底",
    "douyin": "目前只有 DataXAPI 能按关键词搜（红狐需先知道账号）",
    "en": "Exa 擅长按意思找，Tavily 擅长取正文；按需二选一，不要都调",
}


def run(cap: str, q: str, limit: int, only: str | None) -> int:
    chain = CHAINS.get(cap)
    if not chain:
        print(f"未知能力 {cap}，可选：" + " / ".join(CHAINS), file=sys.stderr)
        return 2
    if only:
        chain = [c for c in chain if c[0] == only]
        if not chain:
            print(f"{cap} 的源链里没有 {only}", file=sys.stderr)
            return 2

    tried = []
    for name, fn in chain:
        t0 = time.time()
        try:
            items = fn(q, limit)
            dt = round(time.time() - t0, 2)
            if not items:
                # 空结果等于没拿到，换下一家。静默返回 0 条是最坏的降级——
                # 调用方会以为「这个话题没人聊」，其实是这家没数据。
                raise RuntimeError("返回 0 条")
            print(f"[{cap}] {q}")
            print(f"用 {name}（第 {len(tried) + 1} 顺位）｜ {len(items)} 条 ｜ {dt}s")
            if tried:
                print("降级原因：" + "；".join(f"{n} — {e}" for n, e in tried))
            for i, it in enumerate(items, 1):
                t = it.get("title") or ""
                extra = " | ".join(str(x) for x in [
                    it.get("author"), it.get("time") or it.get("published"),
                    f"阅读{it['reads']}" if it.get("reads") else None] if x)
                print(f"  {i}. {t}" + (f" —— {extra}" if extra else ""))
                if it.get("url"):
                    print(f"     {it['url']}")
            if NOTES.get(cap):
                print(f"\n注：{NOTES[cap]}")
            return 0
        except Exception as e:  # 任何失败都换下一家，不中断
            tried.append((name, str(e)[:120]))
            print(f"[{cap}] {name} 失败：{str(e)[:120]}", file=sys.stderr)
    print(f"[{cap}] 源链全部失败，试过：" + "；".join(f"{n} — {e}" for n, e in tried),
          file=sys.stderr)
    print("→ 报告里必须写明这块覆盖缺失，不要静默降级。", file=sys.stderr)
    return 3


def main() -> int:
    ap = argparse.ArgumentParser(description="按能力检索，自动降级")
    ap.add_argument("cap", help="能力：" + " / ".join(CHAINS))
    ap.add_argument("query", nargs="?", default="", help="查询词")
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--only", default=None, help="强制指定源（横向对比用）")
    args = ap.parse_args()
    return run(args.cap, args.query, args.limit, args.only)


if __name__ == "__main__":
    sys.exit(main())
