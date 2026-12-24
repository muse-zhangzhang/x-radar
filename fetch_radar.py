#!/usr/bin/env python3
"""X选题雷达抓取: FxTwitter API, 低并发+重试+media兜底, 过滤回复/广告/重复, 排序输出JSON.
用法: python3 fetch_radar.py [--limit-per-cat N] [--hours 24] [--accounts accounts.json] [--out latest.json]
"""
import urllib.request, urllib.error, json, time, os, sys, re, argparse
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api.fxtwitter.com/2/profile"
AD_PATTERNS = [r"\bsponsored\b", r"[#*]ad\b", r"推广", r"广告合作", r"giveaway.*follow.*retweet"]

def get_json(url, retries=3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 x-radar"})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read())
                if d.get("code") == 200:
                    return d
                last = f"code={d.get('code')}"
        except Exception as e:
            last = str(e)
        time.sleep(1.2 * (i + 1))
    raise RuntimeError(last or "unknown")

def fetch_account(acct, hours):
    handle = acct["handle"]; cutoff = time.time() - hours * 3600
    source = "statuses"
    try:
        d = get_json(f"{BASE}/{handle}/statuses?count=20")
    except Exception as e1:
        try:
            d = get_json(f"{BASE}/{handle}/media?count=20"); source = "media-fallback"
        except Exception as e2:
            return {"handle": handle, "category": acct["category"], "ok": False,
                    "error": f"statuses:{e1} media:{e2}", "posts": []}
    posts = []
    for s in d.get("results", []):
        ts = s.get("created_timestamp") or 0
        if ts < cutoff: continue
        if s.get("replying_to"): continue  # 过滤回复
        text = (s.get("text") or "").strip()
        if any(re.search(p, text, re.I) for p in AD_PATTERNS): continue  # 广告
        author = s.get("author") or {}
        followers = author.get("followers") or acct.get("followers") or 0
        views = s.get("views") or 0
        posts.append({
            "id": s.get("id"), "url": s.get("url"), "text": text[:500],
            "author": author.get("screen_name", handle), "category": acct["category"],
            "followers": followers, "views": views, "likes": s.get("likes") or 0,
            "bookmarks": s.get("bookmarks") or 0, "reposts": s.get("reposts") or 0,
            "replies": s.get("replies") or 0,
            "views_per_follower": round(views / followers, 2) if followers else None,
            "created_at": s.get("created_at"), "created_timestamp": ts, "source": source,
            "monitored_by": handle, "is_repost": bool(s.get("reposted_by")),
        })
    return {"handle": handle, "category": acct["category"], "ok": True, "source": source, "posts": posts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-per-cat", type=int, default=0)
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--accounts", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounts.json"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "latest.json"))
    a = ap.parse_args()
    with open(a.accounts) as f: accounts = json.load(f)["accounts"]
    if a.limit_per_cat:
        picked, counts = [], {}
        for acct in accounts:
            c = acct["category"]; counts[c] = counts.get(c, 0)
            if counts[c] < a.limit_per_cat:
                picked.append(acct); counts[c] += 1
        accounts = picked
    # 第一轮低并发(3)
    with ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(lambda acct: fetch_account(acct, a.hours), accounts))
    # 失败隔一轮重试
    failed = [r for r in results if not r["ok"]]
    if failed:
        time.sleep(5)
        by_handle = {acct["handle"]: acct for acct in accounts}
        with ThreadPoolExecutor(max_workers=2) as ex:
            retries = list(ex.map(lambda r: fetch_account(by_handle[r["handle"]], a.hours), failed))
        rmap = {r["handle"]: r for r in retries}
        results = [rmap.get(r["handle"], r) if not r["ok"] else r for r in results]
    # 去重(按帖子id+文本前80字)
    seen, posts = set(), []
    for r in results:
        for p in r["posts"]:
            k = p["id"] or p["text"][:80]
            if k in seen: continue
            seen.add(k); posts.append(p)
    posts.sort(key=lambda p: (p["views"], p["bookmarks"]), reverse=True)
    out = {
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hours": a.hours, "accounts_total": len(accounts),
        "accounts_ok": sum(1 for r in results if r["ok"]),
        "accounts_failed": [r["handle"] for r in results if not r["ok"]],
        "fallback_used": [r["handle"] for r in results if r.get("source") == "media-fallback"],
        "posts_24h": len(posts), "posts": posts,
    }
    with open(a.out, "w") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ["fetched_at","accounts_total","accounts_ok","accounts_failed","fallback_used","posts_24h"]}, ensure_ascii=False))

if __name__ == "__main__":
    main()
