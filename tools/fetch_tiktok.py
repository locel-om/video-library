#!/usr/bin/env python3
"""Fetch TikTok metadata (caption, author, cover) for ids in data/tiktok_ids.json.

Reads TikTok's public page HTML (the __UNIVERSAL_DATA_FOR_REHYDRATION__ JSON),
stores compact records in data/tiktok_meta.json, downloads cover images to
thumbs/tt_<id>.jpg, records failures in data/tiktok_failures.json and commits
in chunks. Safe to re-run: ids already in tiktok_meta.json or failures are skipped.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = os.path.join(ROOT, "data", "tiktok_ids.json")
META = os.path.join(ROOT, "data", "tiktok_meta.json")
FAILS = os.path.join(ROOT, "data", "tiktok_failures.json")
THUMBS = os.path.join(ROOT, "thumbs")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
WORKERS = int(os.environ.get("WORKERS", "8"))
CHUNK = 100


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", "")


def find_item(obj, vid, depth=0):
    if depth > 12:
        return None
    if isinstance(obj, dict):
        if str(obj.get("id", "")) == vid and ("desc" in obj or "video" in obj):
            return obj
        for v in obj.values():
            r = find_item(v, vid, depth + 1)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_item(v, vid, depth + 1)
            if r:
                return r
    return None


def parse_page(html, vid):
    m = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return None
    data = json.loads(m.group(1))
    scope = data.get("__DEFAULT_SCOPE__", {})
    vd = scope.get("webapp.video-detail", {})
    item = vd.get("itemInfo", {}).get("itemStruct")
    if not item or str(item.get("id")) != vid:
        item = find_item(scope, vid) or item
    return item


def fetch_one(vid):
    out = os.path.join(THUMBS, "tt_%s.jpg" % vid)
    if os.path.exists(out) and os.path.getsize(out) > 400:
        return ("skip", vid, None)
    html = None
    last_err = ""
    for attempt in range(3):
        try:
            raw, _ = http_get("https://www.tiktokv.com/share/video/%s/" % vid)
            html = raw.decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            last_err = "HTTP %s" % e.code
            if e.code in (429, 500, 502, 503):
                time.sleep(4 + attempt * 5)
                continue
            break
        except Exception as e:
            last_err = str(e)
            time.sleep(2 + attempt * 3)
    if not html:
        return ("fail", vid, last_err or "fetch failed")
    try:
        item = parse_page(html, vid)
    except Exception as e:
        return ("fail", vid, "parse %s" % e)
    if not item:
        if '"itemStruct"' not in html and "Video is not available" in html:
            return ("dead", vid, "unavailable")
        return ("fail", vid, "no itemStruct")
    author = item.get("author") or {}
    video = item.get("video") or {}
    cover = video.get("cover") or video.get("originCover") or video.get("dynamicCover") or ""
    stats = item.get("stats") or {}
    tags = []
    for t in (item.get("textExtra") or []):
        h = t.get("hashtagName")
        if h:
            tags.append(h)
    rec = {
        "id": vid,
        "desc": (item.get("desc") or "").strip(),
        "author": (author.get("nickname") or "").strip(),
        "username": (author.get("uniqueId") or "").strip(),
        "cover": cover,
        "date": item.get("createTime"),
        "duration": item.get("duration") or video.get("duration"),
        "likes": stats.get("diggCount"),
        "plays": stats.get("playCount"),
        "comments": stats.get("commentCount"),
        "shares": stats.get("shareCount"),
        "saves": stats.get("collectCount"),
        "music": (item.get("music") or {}).get("title") or "",
        "tags": tags[:12],
    }
    ok_img = False
    if cover:
        for attempt in range(2):
            try:
                img, ctype = http_get(cover, timeout=25)
                if img and len(img) > 400 and (not ctype or ctype.startswith("image") or "octet" in ctype):
                    with open(out, "wb") as f:
                        f.write(img)
                    ok_img = True
                break
            except Exception as e:
                last_err = "cover %s" % e
                time.sleep(1 + attempt * 2)
    rec["has_thumb"] = ok_img
    return ("ok", vid, rec)


def git_commit(msg):
    subprocess.run(["git", "add", "-A", "thumbs", "data/tiktok_meta.json", "data/tiktok_failures.json"],
                   cwd=ROOT, check=False)
    r = subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return
    for _ in range(3):
        p = subprocess.run(["git", "push"], cwd=ROOT, capture_output=True, text=True)
        if p.returncode == 0:
            return
        subprocess.run(["git", "pull", "--rebase", "--autostash"], cwd=ROOT, capture_output=True)
    print("push failed: " + p.stderr[-300:])


def load_json(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def main():
    os.makedirs(THUMBS, exist_ok=True)
    ids = load_json(IDS, [])
    meta = load_json(META, {})
    fails = load_json(FAILS, {"failed": [], "dead": []})
    failed = set(fails.get("failed", []))
    dead = set(fails.get("dead", []))
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    todo = [v for v in ids if v not in meta and v not in failed and v not in dead]
    if limit > 0:
        todo = todo[:limit]
    print("todo: %d (meta=%d failed=%d dead=%d)" % (len(todo), len(meta), len(failed), len(dead)), flush=True)
    ok = fail = deadn = nothumb = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for start in range(0, len(todo), CHUNK):
            batch = todo[start:start + CHUNK]
            futs = [pool.submit(fetch_one, v) for v in batch]
            for fu in as_completed(futs):
                status, vid, data = fu.result()
                if status == "ok":
                    meta[vid] = data
                    ok += 1
                    if not data.get("has_thumb"):
                        nothumb += 1
                elif status == "dead":
                    dead.add(vid); deadn += 1
                    print("dead %s %s" % (vid, data), flush=True)
                elif status == "fail":
                    failed.add(vid); fail += 1
                    print("fail %s %s" % (vid, data), flush=True)
            with open(META, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False)
            with open(FAILS, "w", encoding="utf-8") as f:
                json.dump({"failed": sorted(failed), "dead": sorted(dead)}, f, ensure_ascii=False)
            git_commit("TikTok meta chunk %d (+%d ok, %d fail, %d dead)" % ((start // CHUNK) + 1, ok, fail, deadn))
            print("progress %d/%d ok=%d fail=%d dead=%d nothumb=%d" % (
                min(start + CHUNK, len(todo)), len(todo), ok, fail, deadn, nothumb), flush=True)
    print("done: ok=%d fail=%d dead=%d nothumb=%d" % (ok, fail, deadn, nothumb))


if __name__ == "__main__":
    main()
