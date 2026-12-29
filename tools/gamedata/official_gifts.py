"""게임 공식 데이터로 사이트에 없는 E.G.O 기프트를 찾아 넣는다 (나무위키 기프트 문서를 쓸 수 없을 때).

    python tools/gamedata/official_gifts.py            # 사이트에 없는 기프트와 만들어질 데이터 출력
    python tools/gamedata/official_gifts.py --apply    # ego_gift_data.js에 추가 (아이콘은 images/ego_gifts/에 저장)

- 기프트 수치(등급·키워드·가격·하드 여부)는 연심 저장소 data/egogift/*.json(게임 추출본, tools/_work/gamedata/ego-gift-ys/ 로 받음),
  이름·효과(+, ++ 강화 포함)는 공식 한국어(loc/KR_EGOgift_*.json, fetch_yeonsim.py), 영문명은 loc_en/EN_EGOgift_*.json,
  테마팩 한정은 테마 데이터의 specificEgoGiftPool, 아이콘은 연심 저장소 static/images/egogift/<id>.png.
- 나무위키에만 있던 '연관'(환상체 등)은 비워 둔다. '첫 등장'은 기프트 파일 이름(mirrordungeon8 → 거울 던전 8)으로 채운다.
- 이름 끝이 '+'인 것(강화판)은 기프트로 치지 않는다."""
import glob, io, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths
import official_text as OT
import md_enemies
sys.path.insert(0, os.path.join(paths.TOOLS, 'namu'))
import jsobj

REPO = 'yeon-sim/yeon-sim.github.io'
GIFT_DIR = os.path.join(paths.GAMEDATA, 'ego-gift-ys')
FLOOR_DIR = os.path.join(paths.GAMEDATA, 'theme-floor-ys')
KEYWORD = {'Combustion': '화상', 'Laceration': '출혈', 'Vibration': '진동', 'Burst': '파열', 'Sinking': '침잠', 'Charge': '충전', 'Breath': '호흡',
           'Slash': '참격', 'Penetrate': '관통', 'Hit': '타격', 'None': '범용'}
BASIC7 = {'화상', '출혈', '진동', '파열', '침잠', '충전', '호흡'}
ROMAN = {1: 'Ⅰ', 2: 'Ⅱ', 3: 'Ⅲ', 4: 'Ⅳ', 5: 'Ⅴ'}
SEASON_TITLE = {8: '시지프의 거울 (거울 던전 8)', 7: '이름과 거미의 거울 (거울 던전 7)'}
FIELDS = ['name', 'icon', 'rank', 'rankNum', 'keyword', 'cost', 'purchasable', 'restriction', 'grade', 'associated', 'firstAppearance',
          'upgradable', 'effect', 'extraNotes', 'sourcePage', 'english', 'aliases', 'recipe', 'usedIn']

def norm(s): return re.sub(r'[\s\[\]]+', '', s or '')
def js(v):
    if v is None: return 'null'
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, str): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list): return '[' + ','.join(js(x) for x in v) + ']'
    return '{' + ','.join(f'{k}:{js(x)}' for k, x in v.items()) + '}'
def entry_line(g): return '  {' + ','.join(f'{k}:{js(g.get(k))}' for k in FIELDS) + '},'

def _get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'gesellschaft-tools'}), timeout=120).read()

def fetch_gift_data():
    tree = json.loads(_get(f'https://api.github.com/repos/{REPO}/git/trees/master?recursive=1'))['tree']
    os.makedirs(GIFT_DIR, exist_ok=True)
    for x in tree:
        p = x['path']
        if p.startswith('data/egogift/ego-gift-') and p.endswith('.json'):
            open(os.path.join(GIFT_DIR, os.path.basename(p)), 'wb').write(_get(f'https://raw.githubusercontent.com/{REPO}/master/{p}')); time.sleep(0.2)
        elif re.match(r'(data|data_override)/floor_data/mirrordungeon-theme-floor-.*\.json$', p):
            # 테마 전용 기프트 목록(specificEgoGiftPool)은 OpenLethe 판보다 연심 판이 먼저 채워지기도 함(2026-12)
            os.makedirs(FLOOR_DIR, exist_ok=True)
            open(os.path.join(FLOOR_DIR, p.split('/')[0] + '__' + os.path.basename(p)), 'wb').write(_get(f'https://raw.githubusercontent.com/{REPO}/master/{p}')); time.sleep(0.2)

def lines_convert(text):
    """줄바꿈을 살려 변환 (사이트 기프트 효과는 줄 단위)"""
    return '\n'.join(OT.convert(l) for l in (text or '').split('\n')).strip('\n')

def loc(prefix, sub):
    out = {}
    for f in glob.glob(os.path.join(paths.GAMEDATA, sub, prefix + '*.json')):
        for x in json.load(open(f, encoding='utf-8-sig')).get('dataList', []):
            out.setdefault(x['id'], x)
    return out

def build():
    site = json.loads(jsobj._to_json(jsobj._find_block(open(os.path.join(paths.REPO, 'ego_gift_data.js'), encoding='utf-8').read(), 'EGO_GIFT_DATA')))
    have = {norm(g['name']) for g in site} | {norm(a) for g in site for a in (g.get('aliases') or [])}
    kr, en = loc('KR_EGOgift', 'loc'), loc('EN_EGOgift', 'loc_en')
    data, src = {}, {}
    for f in glob.glob(os.path.join(GIFT_DIR, '*.json')):
        for x in json.load(open(f, encoding='utf-8-sig')).get('list', []):
            data.setdefault(x['id'], x); src.setdefault(x['id'], os.path.basename(f))
    themes = md_enemies.theme_names(); theme_of = {}
    floors = md_enemies._list('mirrordungeon-theme-floor')
    extreme_themes = set()   # t6 = 평행중첩 EXTREME 테마
    for f in glob.glob(os.path.join(paths.GAMEDATA, 'mirrordungeon-theme-floor', '*-t6.json')) + glob.glob(os.path.join(FLOOR_DIR, '*-t6.json')):
        extreme_themes |= {themes.get(t['id']) for t in json.load(open(f, encoding='utf-8-sig')).get('list', [])}
    for f in glob.glob(os.path.join(FLOOR_DIR, '*.json')):
        floors += json.load(open(f, encoding='utf-8-sig')).get('list', [])
    for t in floors:
        for gid in t.get('specificEgoGiftPool') or []:
            n = themes.get(t['id'])
            if n and n not in theme_of.setdefault(gid, []): theme_of[gid].append(n)
    out = []
    for gid, k in sorted(kr.items()):
        name = (k.get('name') or '').strip()
        if not name or name.endswith('+') or norm(name) in have or gid not in data: continue
        d = data[gid]
        tier = int(next((t.split('_')[1] for t in d.get('tag', []) if t.startswith('TIER_')), '0') or 0)
        kw = KEYWORD.get(d.get('keyword'), '범용')
        hard = d.get('difficulty') == 'hard'
        th = theme_of.get(gid, [])
        # 사이트 표기 관례: -hb 파일 기프트와 EXTREME 테마 전용 기프트는 '익스트림 난이도'
        level = '익스트림 난이도' if (src[gid].endswith('-hb.json') or any(x in extreme_themes for x in th)) else ('하드 난이도' if hard else None)
        if th: restr = (level + ',' if level else '') + ', '.join(f"'{x}'" for x in th) + ' 한정'
        else: restr = level + ' 한정' if level else None
        base = lines_convert(k.get('desc'))
        ups = [lines_convert(kr[i]['desc']) for i in (gid + 10000, gid + 20000) if i in kr and kr[i].get('desc')]
        effect = '기본 효과\n' + base + ''.join(f"\n{'+' * (i + 1)}\n{u}" for i, u in enumerate(ups)) if ups else base
        season = re.search(r'mirrordungeon(\d+)', src[gid] or '')
        out.append({'id': gid, 'name': name, 'icon': None, 'rank': ROMAN.get(tier, str(tier)), 'rankNum': tier, 'keyword': kw,
                    'cost': d.get('price'), 'purchasable': True, 'restriction': restr, 'grade': str(tier), 'associated': None,
                    'firstAppearance': SEASON_TITLE.get(int(season.group(1))) if season else None,
                    'upgradable': '가능' if ups else '불가', 'effect': effect, 'extraNotes': [],
                    'sourcePage': 'theme' if th else ('basic7' if kw in BASIC7 else 'non7'),
                    'english': (en.get(gid) or {}).get('name'), 'aliases': [], 'recipe': None, 'usedIn': None})
    return out

def save_icon(gid):
    from PIL import Image
    im = Image.open(io.BytesIO(_get(f'https://raw.githubusercontent.com/{REPO}/master/static/images/egogift/{gid}.png'))).convert('RGBA')
    im = im.resize((256, 256), Image.LANCZOS)
    d = os.path.join(paths.REPO, 'images', 'ego_gifts')
    n = max(int(x.split('.')[0]) for x in os.listdir(d) if x.split('.')[0].isdigit()) + 1
    im.save(os.path.join(d, f'{n}.webp'), 'WEBP', quality=90)
    return f'images/ego_gifts/{n}.webp'

def main():
    if '--no-fetch' not in sys.argv: fetch_gift_data()
    gifts = build()
    for g in gifts:
        print(f"{g['id']} {g['rank']} {g['keyword']} {g['cost']} | {g['name']} | {g['restriction']} | {g['english']} | 강화 {g['upgradable']}")
    if OT.unknown: print('이름을 못 찾은 태그:', OT.unknown)
    if '--apply' not in sys.argv or not gifts: return
    path = os.path.join(paths.REPO, 'ego_gift_data.js'); src = open(path, encoding='utf-8').read()
    lines = []
    for g in gifts:
        g['icon'] = save_icon(g['id']); time.sleep(0.3)
        lines.append(entry_line(g))
    end = src.rindex('\n];'); prev = src[:end].rstrip()
    if not prev.endswith(','): src = prev + ',' + src[end:]; end = src.rindex('\n];')
    src = src[:end] + '\n' + '\n'.join(lines) + src[end:]
    open(path, 'w', encoding='utf-8').write(src)
    print(f'추가: {len(gifts)}개')

if __name__ == '__main__':
    main()
