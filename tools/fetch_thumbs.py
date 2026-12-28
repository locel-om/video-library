#!/usr/bin/env python3
"""Fetch thumbnails for every ready item in data/videos.json.

Uses Instagram's public oEmbed endpoint (with an embed-page fallback), downloads
each image to thumbs/<id>.jpg, records items with no thumbnail in
data/thumb_failures.json so later runs skip them, and commits in batches.
Safe to re-run: existing thumbnails and known failures are skipped.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "videos.json")
FAILS = os.path.join(ROOT, "data", "thumb_failures.json")
THUMBS = os.path.join(ROOT, "thumbs")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
WORKERS = int(os.environ.get("WORKERS", "6"))
CHUNK = 150


def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", "")


def oembed_thumb(url):
    api = "https://www.instagram.com/api/v1/oembed/?url=" + urllib.parse.quote(url, safe="")
    raw, _ = http_get(api)
    obj = json.loads(raw.decode("utf-8", "replace"))
    return obj.get("thumbnail_url")


def page_thumb(shortcode):
    html, _ = http_get("https://www.instagram.com/p/%s/embed/captioned/" % shortcode)
    text = html.decode("utf-8", "replace")
    for pat in (
        r'class="EmbeddedMediaImage"\s+src="([^"]+)"',
        r'"thumbnail_src":"([^"]+)"',
        r'property="og:image"\s+content="([^"]+)"',
    ):
        m = re.search(pat, text)
        if m:
            return m.group(1).replace("\\u0026", "&").replace("&amp;", "&")
    return None


def fetch_item(item):
    item_id = item.get("id") or ""
    if not item_id or not item.get("thumb"):
        return ("skip", item_id, "")
    out = os.path.join(THUMBS, item_id + ".jpg")
    if os.path.exists(out) and os.path.getsize(out) > 400:
        return ("skip", item_id, "")
    if item.get("platform", "instagram") != "instagram":
        return ("skip", item_id, "")
    url = item["url"]
    img_url = None
    last_err = ""
    for attempt in range(3):
        try:
            img_url = oembed_thumb(url)
            break
        except urllib.error.HTTPError as e:
            last_err = "oembed HTTP %s" % e.code
            if e.code in (429, 500, 502, 503):
                time.sleep(3 + attempt * 4)
                continue
            break
        except Exception as e:
            last_err = "oembed %s" % e
            time.sleep(1 + attempt * 2)
    if not img_url:
        try:
            img_url = page_thumb(item_id)
        except Exception as e:
            last_err = last_err or ("page %s" % e)
    if not img_url:
        return ("fail", item_id, last_err or "no thumbnail url")
    raw = b""
    ctype = ""
    for attempt in range(2):
        try:
            raw, ctype = http_get(img_url)
            break
        except Exception as e:
            last_err = "download %s" % e
            raw = b""
            time.sleep(1 + attempt * 2)
    if not raw or len(raw) < 400 or (ctype and not ctype.startswith("image")):
        return ("fail", item_id, last_err or "bad image")
    if raw[:3] != b"\xff\xd8\xff" and raw[:8] != b"\x89PNG\r\n\x1a\n" and raw[:4] != b"RIFF":
        return ("fail", item_id, "not an image")
    with open(out, "wb") as f:
        f.write(raw)
    return ("ok", item_id, "")


def git_commit(msg):
    subprocess.run(["git", "add", "-A", "thumbs", "data/thumb_failures.json"], cwd=ROOT, check=False)
    r = subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return
    for _ in range(3):
        p = subprocess.run(["git", "push"], cwd=ROOT, capture_output=True, text=True)
        if p.returncode == 0:
            return
        subprocess.run(["git", "pull", "--rebase", "--autostash"], cwd=ROOT, capture_output=True)
    print("push failed: " + p.stderr[-300:])


def main():
    os.makedirs(THUMBS, exist_ok=True)
    with open(DATA, encoding="utf-8") as f:
        lib = json.load(f)
    fails = set()
    if os.path.exists(FAILS):
        try:
            fails = set(json.load(open(FAILS, encoding="utf-8")).get("failed", []))
        except Exception:
            fails = set()
    items = []
    for c in lib["categories"]:
        if not c.get("ready"):
            continue
        items.extend(c["items"])
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
    todo = []
    for it in items:
        if not it.get("id") or not it.get("thumb"):
            continue
        if it["id"] in fails:
            continue
        out = os.path.join(THUMBS, it["id"] + ".jpg")
        if os.path.exists(out) and os.path.getsize(out) > 400:
            continue
        todo.append(it)
    if len(todo) > limit:
        todo = todo[:limit]
    print("todo: %d (known failures skipped: %d)" % (len(todo), len(fails)), flush=True)

    ok = fail = 0
    chunk = 0
    pending_commit = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for start in range(0, len(todo), CHUNK):
            batch = todo[start:start + CHUNK]
            futs = [pool.submit(fetch_item, it) for it in batch]
            for fu in as_completed(futs):
                status, item_id, why = fu.result()
                if status == "ok":
                    ok += 1
                    pending_commit += 1
                elif status == "fail":
                    fail += 1
                    fails.add(item_id)
                    pending_commit += 1
                    print("fail %s %s" % (item_id, why))
            chunk += 1
            with open(FAILS, "w", encoding="utf-8") as f:
                json.dump({"failed": sorted(fails)}, f, ensure_ascii=False, indent=1)
            if pending_commit:
                git_commit("Add thumbnails (chunk %d: +%d ok, %d fail)" % (chunk, ok, fail))
                pending_commit = 0
            print("progress: %d/%d (ok=%d fail=%d)" % (min(start + CHUNK, len(todo)), len(todo), ok, fail), flush=True)
    print("done: fetched=%d failed=%d" % (ok, fail))


if __name__ == "__main__":
    main()
