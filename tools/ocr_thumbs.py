# -*- coding: utf-8 -*-
"""OCR every thumbnail. Reads data/videos.json, writes data/ocr.json (n -> text).
Env: SELECT_NS, FORCE=1, CHUNK=100."""
import json, os, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageOps

CHUNK = int(os.environ.get('CHUNK', '100'))
OUT = 'data/ocr.json'
LOG = 'data/ocr_log.txt'
ENV = dict(os.environ, OMP_THREAD_LIMIT='1')


def git_commit(msg):
    subprocess.run(['git', 'config', 'user.name', 'Pally'], check=False)
    subprocess.run(['git', 'config', 'user.email', 'pally@users.noreply.github.com'], check=False)
    subprocess.run(['git', 'add', OUT, LOG], check=False)
    r = subprocess.run(['git', 'commit', '-m', msg], capture_output=True, text=True)
    if r.returncode == 0:
        for attempt in range(3):
            p = subprocess.run(['git', 'push'], capture_output=True, text=True)
            if p.returncode == 0:
                break
            subprocess.run(['git', 'pull', '--rebase'], capture_output=True, text=True)


LOG_LINES = []


def run_tess(path, psm, to=20):
    t0 = time.time()
    try:
        r = subprocess.run(['tesseract', path, 'stdout', '-l', 'ara+eng', '--psm', str(psm)],
                           capture_output=True, timeout=to, env=ENV)
        return r.stdout.decode('utf-8', 'ignore'), time.time() - t0
    except Exception as e:
        return '', time.time() - t0


def ocr_one(path):
    try:
        im = Image.open(path).convert('RGB')
    except Exception:
        return ''
    w, h = im.size
    if w and w < 480:
        f = 480.0 / w
        im = im.resize((int(w * f), int(h * f)))
    g = ImageOps.autocontrast(im.convert('L'))
    fd, tmp = tempfile.mkstemp(suffix='.png')
    os.close(fd)
    try:
        g.save(tmp)
        txt, dt1 = run_tess(tmp, 11)
        if len(txt.strip()) < 12:
            txt2, dt2 = run_tess(tmp, 6)
            if len(txt2.strip()) > len(txt.strip()):
                txt = txt2
        if len(LOG_LINES) < 40:
            LOG_LINES.append('%s %.1fs' % (os.path.basename(path), dt1))
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass
    return txt.strip()


def main():
    lib = json.load(open('data/videos.json', encoding='utf-8'))
    items = {}
    for c in lib['categories']:
        for it in c['items']:
            items[it['n']] = it
    ocr = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    sel = os.environ.get('SELECT_NS', '').strip()
    if sel:
        ns = [int(x) for x in sel.replace('\n', ',').split(',') if x.strip()]
    else:
        ns = sorted(items)
    force = os.environ.get('FORCE') == '1'
    todo = []
    for n in ns:
        it = items.get(n)
        if not it:
            continue
        th = it.get('thumb') or ''
        if not th or not os.path.exists(th):
            continue
        if force or str(n) not in ocr:
            todo.append((n, th))
    LOG_LINES.append('todo %d already %d' % (len(todo), len(ocr)))
    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i in range(0, len(todo), CHUNK):
            chunk = todo[i:i + CHUNK]
            res = list(ex.map(lambda p: (p[0], ocr_one(p[1])), chunk))
            for n, txt in res:
                ocr[str(n)] = txt
            json.dump(ocr, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            done += len(chunk)
            LOG_LINES.append('chunk %d done in %.0fs' % (done, time.time() - t0))
            open(LOG, 'w', encoding='utf-8').write('\n'.join(LOG_LINES[-80:]))
            git_commit('OCR thumbnails: %d items' % len(ocr))
    json.dump(ocr, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    open(LOG, 'w', encoding='utf-8').write('\n'.join(LOG_LINES[-80:]))
    git_commit('OCR finished: %d items' % len(ocr))


if __name__ == '__main__':
    main()
