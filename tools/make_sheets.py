# -*- coding: utf-8 -*-
"""Build contact sheets of thumbnails at a readable size.
Usage: make_sheets.py <select> <outdir>
 select: 'unclassified' | 'cat:<name>' | 'cat:<name>:<platform>' | 'ns:1,2,3' | path to queue json
Env: GRID (columns, default 3), CELL_W (default 340)"""
import json, sys, os, math
from PIL import Image, ImageDraw, ImageFont


def load_font(size):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def main():
    select, outdir = sys.argv[1], sys.argv[2]
    grid = int(os.environ.get('GRID', '3'))
    cw = int(os.environ.get('CELL_W', '340'))
    ch = int(cw * 1.45)
    lib = json.load(open('data/videos.json', encoding='utf-8'))
    q = []
    if select == 'unclassified':
        for c in lib['categories']:
            nm = c.get('name') or ''
            if nm == 'أخرى' or nm.startswith('غير مصنف'):
                for it in c.get('items', []):
                    q.append({'n': it['n'], 'thumb': it.get('thumb'), 'plat': c.get('platform') or ''})
    elif select.startswith('cat:'):
        parts = select.split(':')
        nm = parts[1]
        plat = parts[2] if len(parts) > 2 else None
        for c in lib['categories']:
            if c.get('name') == nm and (not plat or c.get('platform') == plat):
                for it in c.get('items', []):
                    q.append({'n': it['n'], 'thumb': it.get('thumb'), 'plat': c.get('platform') or ''})
    elif select.startswith('ns:'):
        want = [int(x) for x in select[3:].split(',') if x.strip()]
        idx = {}
        for c in lib['categories']:
            for it in c.get('items', []):
                idx[it['n']] = {'n': it['n'], 'thumb': it.get('thumb'), 'plat': c.get('platform') or ''}
        q = [idx[n] for n in want if n in idx]
    else:
        q = json.load(open(select, encoding='utf-8'))
    q.sort(key=lambda e: (e.get('plat') or '', e['n']))
    has = sum(1 for e in q if e.get('thumb'))
    print('queue', len(q), 'with thumb', has)
    per = grid * grid
    os.makedirs(outdir, exist_ok=True)
    manifest = {}
    font = load_font(max(16, cw // 16))
    for si in range(0, len(q), per):
        chunk = q[si:si + per]
        rows = math.ceil(len(chunk) / grid)
        canvas = Image.new('RGB', (grid * cw, rows * ch), (238, 238, 238))
        d = ImageDraw.Draw(canvas)
        for idx, ent in enumerate(chunk):
            r, c = divmod(idx, grid)
            x, y = c * cw, r * ch
            p = ent.get('thumb') or ''
            try:
                im = Image.open(p).convert('RGB')
                im.thumbnail((cw - 4, ch - 30))
                canvas.paste(im, (x + 2 + (cw - 4 - im.width) // 2, y + 26 + (ch - 30 - im.height) // 2))
            except Exception:
                d.rectangle([x + 2, y + 26, x + cw - 2, y + ch - 2], fill=(190, 190, 190))
                d.text((x + 12, y + ch // 2), 'no img', font=load_font(14), fill=(80, 80, 80))
            d.rectangle([x, y, x + cw - 1, y + 24], fill=(0, 0, 0))
            d.text((x + 6, y + 2), str(ent['n']), font=font, fill=(255, 255, 0))
        name = 'sheet_%03d.jpg' % (si // per + 1)
        canvas.save(os.path.join(outdir, name), quality=78, optimize=True)
        manifest[name] = [e['n'] for e in chunk]
    json.dump(manifest, open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('sheets:', len(manifest), 'items:', len(q))


if __name__ == '__main__':
    main()
