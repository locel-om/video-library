#!/usr/bin/env python3
"""Fetch Instagram thumbnails for the video library.

Reads data/videos.json, asks Instagram's public oEmbed endpoint for each item's
thumbnail, downloads it to thumbs/<shortcode>.jpg and commits progress in batches.
Items that already have a thumbnail are skipped, so the job can be re-run.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "videos.json")
THUMBS = os.path.join(ROOT, "thumbs")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
BATCH = 40
SLEEP = 0.8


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
    # fallback: read the embed page HTML and pull the image URL out of it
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


def fetch_one(item, out_path):
    url = item["url"]
    img_url = None
    for attempt in range(2):
        try:
            img_url = oembed_thumb(url)
            break
        except Exception as e:
            last = e
            time.sleep(2 + attempt * 3)
    if not img_url:
        try:
            img_url = page_thumb(item["id"])
        except Exception:
            img_url = None
    if not img_url:
        return False, "no thumbnail url"
    try:
        raw, ctype = http_get(img_url)
    except Exception as e:
        return False, "download failed: %s" % e
    if not raw or len(raw) < 500 or (ctype and not ctype.startswith("image")):
        return False, "bad image (%s bytes, %s)" % (len(raw), ctype)
    if raw[:3] != b"\xff\xd8\xff" and raw[:8] != b"\x89PNG\r\n\x1a\n" and not raw[:4] == b"RIFF":
        return False, "not an image"
    with open(out_path, "wb") as f:
        f.write(raw)
    return True, ""


def git_commit(msg):
    subprocess.run(["git", "add", "thumbs"], cwd=ROOT, check=False)
    r = subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        subprocess.run(["git", "push"], cwd=ROOT, check=False)


def main():
    os.makedirs(THUMBS, exist_ok=True)
    with open(DATA, encoding="utf-8") as f:
        lib = json.load(f)
    items = []
    for c in lib["categories"]:
        if not c.get("ready"):
            continue
        items.extend(c["items"])
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
    done = ok = fail = 0
    since_commit = 0
    for item in items:
        if ok >= limit:
            break
        out = os.path.join(THUMBS, item["id"] + ".jpg")
        if os.path.exists(out) and os.path.getsize(out) > 500:
            continue
        done += 1
        good, why = fetch_one(item, out)
        if good:
            ok += 1
            since_commit += 1
            print("ok   %s %s" % (item["id"], item.get("author", "")))
        else:
            fail += 1
            print("fail %s %s" % (item["id"], why))
        time.sleep(SLEEP)
        if since_commit >= BATCH:
            git_commit("Add thumbnails (batch of %d)" % since_commit)
            since_commit = 0
    if since_commit:
        git_commit("Add remaining thumbnails (%d)" % since_commit)
    print("done: fetched=%d failed=%d" % (ok, fail))


if __name__ == "__main__":
    main()
