# -*- coding: utf-8 -*-
"""Apply the reclassification edits to data/videos.json, regenerate data.js, update the
footer in index.html and write data/summary.json.

The base assignment is the cat/sub already stored on each item in data/videos.json.
Layers applied in order: base -> review/changes_*.txt -> review/pending_ent.json
  changes_*.txt  : lines "category|subcategory|n,n,n"
  pending_ent.json: {"changes": {n: "category" | {"cat": ..., "sub": ...}}}
"""
import json, base64, zlib, re, glob, os, collections

lib = json.load(open('data/videos.json', encoding='utf-8'))

items = {}
for c in lib['categories']:
    for it in c['items']:
        it = dict(it)
        it['platform'] = c['platform']
        it['cat'] = c['name']
        items[it['n']] = it

ordered = sorted(items.keys())
# Base = current assignment carried in data/videos.json; review/changes_*.txt and
# review/pending_ent.json are applied on top as incremental moves.
assign = {}
for n in ordered:
    assign[n] = (items[n].get('cat') or 'أخرى', items[n].get('sub') or 'عام')
TD = {}

# Compact review change files: review/changes_*.txt, lines "category|subcategory|n,n,n".
CHANGED = set()
for _p in sorted(glob.glob(os.path.join('review', 'changes_*.txt'))):
    _cnt = 0
    for _line in open(_p, encoding='utf-8'):
        _line = _line.strip()
        if not _line or _line.startswith('#'):
            continue
        _cat, _sub, _ns = _line.split('|', 2)
        for _n in _ns.split(','):
            _n = _n.strip()
            if _n:
                assign[int(_n)] = (_cat.strip(), (_sub.strip() or 'عام'))
                CHANGED.add(int(_n))
                _cnt += 1
    print('changes file', _p, _cnt)

# Manual review overrides: review/pending_ent.json carries per-item category/sub moves.
OVERRIDE = set()
try:
    _pend = json.load(open('review/pending_ent.json', encoding='utf-8'))
    for _k, _v in (_pend.get('changes') or {}).items():
        _n = int(_k)
        if isinstance(_v, dict):
            _c = _v.get('cat') or assign.get(_n, ('أخرى', 'عام'))[0]
            _s = _v.get('sub') or 'عام'
        else:
            _c, _s = _v, 'عام'
        assign[_n] = (_c, _s)
        OVERRIDE.add(_n)
    print('pending overrides', len(OVERRIDE))
except Exception as _e:
    print('pending skip', _e)

PREFIX = {
    'اقتباسات': 'اقتباس', 'الأنمي': 'لقطة أنمي', 'الأغاني': 'مقطع غنائي', 'المهرجانات': 'مهرجان',
    'فيديوهات حزينة': 'فيديو حزين', 'الترفيه': 'فيديو ترفيهي', 'الدين': 'مقطع ديني',
    'علم النفس': 'فيديو عن علم النفس', 'تطوير الذات': 'فيديو تطوير ذات', 'تحفيز': 'فيديو تحفيزي',
    'الحب والحياة العاطفية': 'فيديو عن الحب والعلاقات', 'الأكل والوصفات': 'فيديو طبخ',
    'ريفيوهات أكل': 'ريفيو أكل', 'اللبس والستايل': 'فيديو لبس وستايل', 'العناية الشخصية': 'فيديو عناية شخصية',
    'الجيم': 'فيديو جيم', 'السفر': 'فيديو سفر', 'رياضة وكورة': 'فيديو كورة ورياضة',
    'البوكس': 'فيديو بوكس', 'المهارات القتالية': 'فيديو مهارات قتالية', 'الأفلام': 'مقطع من فيلم',
    'المسلسلات': 'مقطع من مسلسل', 'الكتب والقراءة': 'فيديو عن الكتب', 'تصوير': 'فيديو تصوير',
    'طرق ووضعيات التصوير': 'فيديو تصوير', 'الأصوات': 'فيديو عن الصوت والإلقاء',
    'فلسفة': 'فيديو فلسفي', 'المهارات الحياتية': 'فيديو مهارات حياتية',
    'نصائح عامة': 'فيديو نصائح', 'معلومات عامة': 'معلومات عامة', 'دراسة وجامعة': 'فيديو دراسة',
    'سياسة وأخبار': 'فيديو أخبار', 'قطط وحيوانات': 'فيديو حيوانات', 'تصميم وفن': 'فيديو تصميم وفن',
    'أثاث وديكور': 'فيديو ديكور', 'سيارات': 'فيديو سيارات', 'صحة': 'فيديو صحة',
    'الروحانيات والعالم الآخر': 'فيديو روحانيات', 'الإلحاد': 'فيديو فكري', 'الألعاب': 'فيديو ألعاب',
    'محتوى تقني': 'فيديو تقني', 'التليفونات': 'فيديو موبايلات', 'البرمجة': 'فيديو برمجة',
    'محتوى الذكاء الاصطناعي': 'فيديو ذكاء اصطناعي', 'البيزنس': 'فيديو بيزنس', 'الأموال': 'فيديو عن الفلوس',
    'التداول': 'فيديو تداول', 'العادات والروتين': 'فيديو عادات وروتين', 'شعر وأدب': 'فيديو شعر وأدب',
    'اللغات': 'فيديو لغات', 'العطور': 'فيديو عطور', 'الساعات والأكسسوار': 'فيديو ساعات وإكسسوار',
    'ريفيوهات': 'ريفيو', 'محتوى +18': 'فيديو', 'وظائف وشغل': 'فيديو وظائف', 'ستوريات': 'ستوري',
    'بروفايلات وحسابات': 'بروفايل حساب', 'أخرى': 'فيديو',
}
PLAT_AR = {'instagram': 'إنستجرام', 'tiktok': 'تيك توك', 'facebook': 'فيسبوك',
           'youtube': 'يوتيوب', 'threads': 'ثريدز', 'other': 'الويب'}
PLAT_ORDER = ['instagram', 'tiktok', 'facebook', 'youtube', 'threads', 'other']
PLAT_NAMES = {'instagram': 'إنستجرام', 'tiktok': 'تيك توك', 'facebook': 'فيسبوك',
              'youtube': 'يوتيوب', 'threads': 'ثريدز', 'other': 'لينكات تانية'}
ID_PREFIX = {'instagram': 'ig', 'tiktok': 'tt', 'facebook': 'fb', 'youtube': 'yt', 'threads': 'th', 'other': 'web'}

CLEAN_RX = re.compile(r'https?://\S+|#\S+|@[\w.]+')
EMOJI_RX = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+')

GEN_START = ('بوست من', 'ريل من', 'فيديو من', 'بروفايل:', 'فيديو ترفيهي من', 'اقتباس من')


def meaningful(s):
    s = CLEAN_RX.sub(' ', s or '')
    s = EMOJI_RX.sub('', s)
    return len(re.findall(r'[\u0600-\u06FFA-Za-z0-9]', s)) >= 6


def generic_title(it):
    t = (it.get('title') or '').strip()
    return any(t.startswith(p) for p in GEN_START)


def fill_generated(it, cat, sub):
    au = (it.get('author') or '').strip()
    pref = PREFIX.get(cat, 'فيديو من نوع ' + cat)
    it['title'] = (pref + ' من ' + au) if au else pref
    extra = (' — النوع: ' + sub) if sub != 'عام' else ''
    who = ('حساب ' + au) if au else 'حساب محفوظ'
    it['desc'] = 'مقطع مصنّف ضمن «%s»%s من %s على %s. الفيديو من غير كابشن في التصدير.' % (
        cat, extra, who, PLAT_AR.get(it['platform'], ''))


out_items = []
for n, it in items.items():
    it = dict(it)
    cat, sub = assign.get(n, ('أخرى', 'عام'))
    sub = (sub or 'عام').strip() or 'عام'
    plat = it['platform']
    it['cat'] = cat
    it['sub'] = sub
    if n in TD:
        it['title'], it['desc'] = TD[n]
    elif plat in ('instagram', 'tiktok'):
        t = (it.get('title') or '').strip()
        d = (it.get('desc') or '').strip()
        need = (not t) or generic_title(it) or (not d) \
            or d.startswith(('بدون كابشن', 'بدون وصف')) or not meaningful(d)
        if n in OVERRIDE and generic_title(it):
            need = True
        if need:
            fill_generated(it, cat, sub)
    out_items.append(it)

categories = []
sources = []
for plat in PLAT_ORDER:
    its = [it for it in out_items if it['platform'] == plat]
    if not its:
        continue
    cnt = collections.Counter(it['cat'] for it in its)
    names = [c for c, v in cnt.most_common() if c != 'أخرى']
    if 'أخرى' in cnt:
        names.append('أخرى')
    for cname in names:
        ci = [it for it in its if it['cat'] == cname]
        ci.sort(key=lambda x: (x.get('date') or ''), reverse=True)
        sc = collections.Counter(it.get('sub') or 'عام' for it in ci)
        categories.append({
            'id': '%s:%s' % (ID_PREFIX[plat], cname),
            'platform': plat, 'name': cname, 'count': len(ci), 'ready': True,
            'subs': [{'name': k, 'count': v} for k, v in sc.most_common()],
            'items': [{
                'id': it['id'], 'n': it['n'], 'title': it.get('title') or '',
                'desc': it.get('desc') or '', 'author': it.get('author') or '',
                'url': it.get('url') or '', 'type': it.get('type') or 'video',
                'sub': it.get('sub'), 'date': it.get('date'), 'thumb': it.get('thumb'),
            } for it in ci],
        })
    sources.append({'id': plat, 'name': PLAT_NAMES[plat], 'count': len(its),
                    'categories': len(names), 'ready': True})

newlib = {'generated': '2026-12-29', 'sources': sources,
          'total_classified': len(out_items), 'categories': categories}
json.dump(newlib, open('data/videos.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
with open('data.js', 'w', encoding='utf-8') as f:
    f.write('window.LIB = ')
    json.dump(newlib, f, ensure_ascii=False, separators=(',', ':'))
    f.write(';\n')

total_cats = sum(s['categories'] for s in sources)
try:
    html = open('index.html', encoding='utf-8').read()
    parts = [s['name'] + ' ' + format(s['count'], ',') for s in sources]
    foot = 'مكتبة الفيديوهات · %s فيديو في %s فئة · %s' % (
        format(len(out_items), ','), total_cats, ' · '.join(parts))
    if 'id="footNote"' in html:
        html = re.sub(r'(<span id="footNote">).*?(</span>)', lambda m: m.group(1) + foot + m.group(2), html, flags=re.S)
        open('index.html', 'w', encoding='utf-8').write(html)
except Exception as e:
    print('footer skip', e)

# Small summary file for quick verification of categories and subcategories.
summary = {'total': len(out_items), 'categories': total_cats,
           'platforms': {s['id']: {'count': s['count'], 'categories': s['categories']} for s in sources},
           'top': {}, 'all': {}, 'songs': {}}
for plat in PLAT_ORDER:
    sc = collections.Counter(it['cat'] for it in out_items if it['platform'] == plat)
    summary['top'][plat] = dict(sc.most_common(12))
    summary['all'][plat] = dict(sc.most_common())
for plat in PLAT_ORDER:
    ci = [it for it in out_items if it['platform'] == plat and it['cat'] == 'الأغاني']
    if not ci:
        continue
    sc = collections.Counter((it.get('sub') or 'عام') for it in ci)
    summary['songs'][plat] = {'total': len(ci), 'artists': len(sc),
                              'list': dict(sc.most_common(200))}
json.dump(summary, open('data/summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('done', len(out_items), 'items,', len(categories), 'categories')
