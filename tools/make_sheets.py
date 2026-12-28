# -*- coding: utf-8 -*-
"""Build contact sheets from the library's unreviewed items (captions missing or category أخرى)
so every video can be reviewed visually. Usage: make_sheets.py unclassified review/batch1"""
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
    lib = json.load(open('data/videos.json', encoding='utf-8'))
    q = []
    if select == 'unclassified':
        for c in lib['categories']:
            nm = c.get('name') or ''
            if nm == 'أخرى' or nm.startswith('غير مصنف'):
                for it in c.get('items', []):
                    if it.get('thumb'):
                        q.append({'n': it['n'], 'thumb': it['thumb'], 'plat': c.get('platform') or ''})
    else:
        q = json.load(open(select, encoding='utf-8'))
    q.sort(key=lambda e: (e.get('plat') or '', e['n']))
    print('queue', len(q), 'with thumb', sum(1 for e in q if e.get('thumb')))
    per = 100
    cols = 10
    cw, ch = 120, 150
    os.makedirs(outdir, exist_ok=True)
    manifest = {}
    font = load_font(19)
    for si in range(0, len(q), per):
        chunk = q[si:si + per]
        rows = math.ceil(len(chunk) / cols)
        canvas = Image.new('RGB', (cols * cw, rows * ch), (238, 238, 238))
        d = ImageDraw.Draw(canvas)
        for idx, ent in enumerate(chunk):
            r, c = divmod(idx, cols)
            x, y = c * cw, r * ch
            p = ent.get('thumb') or ''
            try:
                im = Image.open(p).convert('RGB')
                im.thumbnail((cw - 4, ch - 24))
                canvas.paste(im, (x + 2 + (cw - 4 - im.width) // 2, y + 22 + (ch - 24 - im.height) // 2))
            except Exception:
                d.rectangle([x + 2, y + 22, x + cw - 2, y + ch - 2], fill=(190, 190, 190))
                d.text((x + 12, y + 74), 'no img', font=load_font(13), fill=(80, 80, 80))
            d.rectangle([x, y, x + cw - 1, y + 20], fill=(0, 0, 0))
            d.text((x + 5, y + 1), str(ent['n']), font=font, fill=(255, 255, 255))
        name = 'sheet_%02d.jpg' % (si // per + 1)
        canvas.save(os.path.join(outdir, name), quality=74, optimize=True)
        manifest[name] = [e['n'] for e in chunk]
    json.dump(manifest, open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('sheets:', len(manifest), 'items:', len(q))


if __name__ == '__main__':
    main()
