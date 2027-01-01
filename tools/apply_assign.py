# -*- coding: utf-8 -*-
"""Apply the v2 reclassification assignment (review/assign.b64) to data/videos.json,
regenerate data.js and update the footer in index.html."""
import json, base64, zlib, re, collections

b64 = open('review/assign.b64', encoding='utf-8').read().strip()
payload = json.loads(zlib.decompress(base64.b64decode(b64)).decode('utf-8'))
cats_names = payload['cats']
subs_names = payload['subs']
raw = base64.b64decode(payload['seq'])
TD = {int(k): v for k, v in payload.get('td', {}).items()}
lib = json.load(open('data/videos.json', encoding='utf-8'))

items = {}
for c in lib['categories']:
    for it in c['items']:
        it = dict(it)
        it['platform'] = c['platform']
        items[it['n']] = it

ordered = sorted(items.keys())
assign = {}
for i, n in enumerate(ordered):
    if 2 * i + 1 >= len(raw):
        break
    assign[n] = (cats_names[raw[2 * i]], subs_names[raw[2 * i + 1]])

# Manual review overrides: review/pending_ent.json carries per-item category moves
# from the sheet-by-sheet review ({"changes": {"<n>": "<category>"}}).
OVERRIDE = set()
try:
    _pend = json.load(open('review/pending_ent.json', encoding='utf-8'))
    for _k, _v in (_pend.get('changes') or {}).items():
        _n = int(_k)
        assign[_n] = (_v, 'عام')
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
        categories.append({
            'id': '%s:%s' % (ID_PREFIX[plat], cname),
            'platform': plat, 'name': cname, 'count': len(ci), 'ready': True,
            'subs': [], 'items': Y{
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

try:
    html = open('index.html', encoding='utf-8').read()
    total_cats = sum(s['categories'] for s in sources)
    parts = [s['name'] + ' ' + format(s['count'], ',') for s in sources]
    foot = 'مكتبة الفيديوهات · %s فيديو في %s فئة · %s' % (
        format(len(out_items), ','), total_cats, ' · '.join(parts))
    if 'id="footNote"' in html:
        html = re.sub(r'(<span id="footNote">).*?(</span>)', lambda m: m.group(1) + foot + m.group(2), html, flags=re.S)
        open('index.html', 'w', encoding='utf-8').write(html)
except Exception as e:
    print('footer skip', e)

print('done', len(out_items), 'items,', len(categories), 'categories')
