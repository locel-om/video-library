# -*- coding: utf-8 -*-
"""Open the actual video links: fetch metadata + subtitles (yt-dlp), download the clip,
grab frames from the first half (15% and 45% of its length) and build sheets of 3 videos
(one column per video, top frame 15%, bottom frame 45%).
Env: SELECT_NS (comma list), TAG (output folder under review/probe/)."""
import json, os, subprocess, time, glob, re
from PIL import Image, ImageDraw, ImageFont


def font(size):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def run(cmd, timeout=90):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, '', 'timeout'
    except Exception as e:
        return 1, '', str(e)


def parse_subs(folder, n):
    texts = []
    for p in glob.glob(os.path.join(folder, str(n) + '*.vtt')) + glob.glob(os.path.join(folder, str(n) + '*.srt')):
        try:
            raw = open(p, encoding='utf-8', errors='ignore').read()
        except Exception:
            continue
        lines = []
        for ln in raw.splitlines():
            if '-->' in ln or ln.strip().isdigit() or ln.startswith(('WEBVTT', 'NOTE')):
                continue
            ln = re.sub(r'<[^>]+>', '', ln).strip()
            if ln and (not lines or ln != lines[-1]):
                lines.append(ln)
        if lines:
            texts.append(' '.join(lines))
    return ' | '.join(texts)[:3000]


def probe_one(n, it, workdir):
    url = it.get('url') or ''
    rec = {'n': n, 'url': url, 'meta': {}, 'subs': '', 'frames': [], 'err': ''}
    if not url:
        rec['err'] = 'no url'
        return rec
    base = os.path.join(workdir, str(n))
    rc, out, err = run(['yt-dlp', '--no-warnings', '--skip-download', '--write-info-json',
                        '--write-auto-subs', '--write-subs', '--sub-langs', 'ar.*,en.*,ar,en',
                        '-o', base + '.%(ext)s', url], timeout=75)
    info_path = base + '.info.json'
    if os.path.exists(info_path):
        try:
            info = json.load(open(info_path, encoding='utf-8'))
            rec['meta'] = {k: info.get(k) for k in (
                'title', 'description', 'duration', 'uploader', 'uploader_id', 'like_count',
                'comment_count', 'view_count', 'upload_date', 'width', 'height', 'channel') if info.get(k) is not None}
        except Exception as e:
            rec['err'] = 'info parse: ' + str(e)[:80]
    rec['subs'] = parse_subs(workdir, n)
    if not rec['meta'] and rc != 0:
        rec['err'] = (err or '').strip()[-200:]
    vid = None
    if rc == 0 or rec['meta']:
        rc2, o2, e2 = run(['yt-dlp', '--no-warnings', '-f',
                           'b[height<=720]/bv*[height<=720]+ba/b[height<=720]/b',
                           '--merge-output-format', 'mp4', '-o', base + '.%(ext)s', url], timeout=150)
        for ext in ('mp4', 'mkv', 'webm'):
            if os.path.exists(base + '.' + ext):
                vid = base + '.' + ext
                break
        if not vid and not rec['err']:
            rec['err'] = 'download: ' + (e2 or '').strip()[-160:]
    dur = rec['meta'].get('duration')
    if vid:
        if not dur:
            rc3, o3, e3 = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                               '-of', 'default=nw=1:nk=1', vid], timeout=30)
            try:
                dur = float(o3.strip().splitlines()[0])
            except Exception:
                dur = 0
        if dur and dur > 1:
            for frac in (0.15, 0.45):
                t = max(0.2, dur * frac)
                outjpg = os.path.join(workdir, '%d_%d.jpg' % (n, int(frac * 100)))
                rc4, o4, e4 = run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '%.2f' % t, '-i', vid,
                                   '-frames:v', '1', '-vf', 'scale=320:-2', outjpg], timeout=40)
                if os.path.exists(outjpg):
                    rec['frames'].append({'t': round(t, 1), 'path': outjpg})
        try:
            os.remove(vid)
        except Exception:
            pass
    rec['dur'] = dur
    return rec


def build_sheets(recs, outdir, tag):
    os.makedirs(outdir, exist_ok=True)
    f = font(22)
    cw, ch = 320, 570
    per = 3
    manifest = {}
    for i in range(0, len(recs), per):
        chunk = recs[i:i + per]
        canvas = Image.new('RGB', (cw * per + 8 * (per - 1), ch + 2), (245, 245, 245))
        d = ImageDraw.Draw(canvas)
        for col, rec in enumerate(chunk):
            x0 = col * (cw + 8)
            d.rectangle([x0, 0, x0 + cw, ch], fill=(30, 30, 30))
            d.text((x0 + 6, 4), str(rec['n']), font=f, fill=(255, 255, 0))
            frames = rec.get('frames') or []
            if frames:
                for row, fr in enumerate(frames[:2]):
                    try:
                        im = Image.open(fr['path']).convert('RGB')
                        im.thumbnail((cw - 4, (ch - 30) // 2 - 2))
                        y = 32 + row * ((ch - 30) // 2)
                        canvas.paste(im, (x0 + (cw - im.width) // 2, y))
                    except Exception:
                        pass
            else:
                msg = 'ERR' if rec.get('err') else 'no frames'
                d.text((x0 + 10, ch // 2), msg, font=font(18), fill=(255, 80, 80))
                if rec.get('err'):
                    d.text((x0 + 10, ch // 2 + 26), str(rec['err'])[:48], font=font(12), fill=(200, 200, 200))
        name = '%s_%03d.jpg' % (tag, i // per + 1)
        canvas.save(os.path.join(outdir, name), quality=80, optimize=True)
        manifest[name] = [{'n': r['n'], 'dur': r.get('dur'), 'subs': bool(r.get('subs')),
                           'desc': (r.get('meta', {}).get('description') or '')[:200],
                           'err': r.get('err', '')[:120]} for r in chunk]
    json.dump(manifest, open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    dump = {}
    for r in recs:
        dump[str(r['n'])] = {'url': r['url'], 'meta': r['meta'], 'subs': r['subs'], 'dur': r.get('dur'),
                             'err': r.get('err', '')}
    prev = {}
    mp = os.path.join(outdir, 'meta.json')
    if os.path.exists(mp):
        try:
            prev = json.load(open(mp, encoding='utf-8'))
        except Exception:
            prev = {}
    prev.update(dump)
    json.dump(prev, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return manifest


def git_commit(folder, msg):
    subprocess.run(['git', 'config', 'user.name', 'Pally'], check=False)
    subprocess.run(['git', 'config', 'user.email', 'pally@users.noreply.github.com'], check=False)
    subprocess.run(['git', 'add', folder], check=False)
    r = subprocess.run(['git', 'commit', '-m', msg], capture_output=True, text=True)
    if r.returncode == 0:
        subprocess.run(['git', 'push'], check=False)


def main():
    lib = json.load(open('data/videos.json', encoding='utf-8'))
    items = {}
    for c in lib['categories']:
        for it in c['items']:
            items[it['n']] = it
    sel = os.environ.get('SELECT_NS', '').strip()
    ns = [int(x) for x in sel.replace('\n', ',').split(',') if x.strip()] if sel else []
    tag = os.environ.get('TAG') or 'p1'
    outdir = os.path.join('review', 'probe', tag)
    os.makedirs(outdir, exist_ok=True)
    workdir = '/tmp/probe_work'
    os.makedirs(workdir, exist_ok=True)
    recs = []
    chunk = 30
    for i in range(0, len(ns), chunk):
        for n in ns[i:i + chunk]:
            it = items.get(n)
            if not it:
                continue
            recs.append(probe_one(n, it, workdir))
        build_sheets(recs, outdir, tag)
        print('probed', len(recs), '/', len(ns), flush=True)
        git_commit(os.path.join('review', 'probe'), 'Probe videos %s: %d items' % (tag, len(recs)))
    if recs:
        build_sheets(recs, outdir, tag)
        git_commit(os.path.join('review', 'probe'), 'Probe videos %s: %d items' % (tag, len(recs)))
    print('done', len(recs), flush=True)


if __name__ == '__main__':
    main()
