# -*- coding: utf-8 -*-
"""OCR every thumbnail so each video can be judged from the text written on its own image.
Reads data/videos.json, writes data/ocr.json (n -> text). Commits in chunks.
Env: SELECT_NS (comma list of n), FORCE=1, CHUNK=100."""
import json, os, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageOps

CHUNK = int(os.environ.get('CHUNK', '100'))
OUT = 'data/ocr.json'


def git_commit(msg):
    subprocess.run(['git', 'config', 'user.name', 'Pally'], check=False)
    subprocess.run(['git', 'config', 'user.email', 'pally@users.noreply.github.com'], check=False)
    subprocess.run(['git', 'add', OUT], check=False)
    r = subprocess.run(['git', 'commit', '-m', msg], capture_output=True, text=True)
    if r.returncode == 0:
        subprocess.run(['git', 'push'], check=False)


def run_tess(path, psm):
    try:
        r = subprocess.run(['tesseract', path, 'stdout', '-l', 'ara+eng', '--psm', str(psm)],
                           capture_output=True, timeout=8)
        return r.stdout.decode('utf-8', 'ignore')
    except Exception:
        return ''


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
        txt = run_tess(tmp, 11)
        if len(txt.strip()) < 12:
            txt2 = run_tess(tmp, 6)
            if len(txt2.strip()) > len(txt.strip()):
                txt = txt2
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
    print('todo', len(todo), 'already', len(ocr), flush=True)
    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for i in range(0, len(todo), CHUNK):
            chunk = todo[i:i + CHUNK]
            res = list(ex.map(lambda p: (p[0], ocr_one(p[1])), chunk))
            for n, txt in res:
                ocr[str(n)] = txt
            json.dump(ocr, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            done += len(chunk)
            print('done', done, '/', len(todo), 'in', round(time.time() - t0), 's', flush=True)
            git_commit('OCR thumbnails: %d items' % len(ocr))
    json.dump(ocr, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('finished', len(ocr), flush=True)


if __name__ == '__main__':
    main()
