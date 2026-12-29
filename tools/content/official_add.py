"""게임 공식 한국어 텍스트로 새 인격·E.G.O를 사이트 데이터에 넣는다 (나무위키를 쓸 수 없을 때).

    python tools/content/official_add.py spec.json --dry   # 만들어질 데이터·새 키워드만 출력
    python tools/content/official_add.py spec.json         # 반영 (그 뒤 check_new → emit_js → reorder_egos → check_data)

준비
  python tools/gamedata/fetch_static.py && python tools/gamedata/fetch_yeonsim.py          # 게임 데이터
  python -c "import sys; sys.path.insert(0,'tools/gamedata'); import official_text as T; T.fetch_kr()"   # 공식 텍스트
  그림은 spec의 img 폴더(tools/_work/<폴더>)에 미리 받아 둔다:
    인격: normal.png·synced.png(연심 static/images/personality/<수감자 번호>/<id>_normal·_gacksung.webp),
          <스킬 id>.png(static/images/skill/skill_icon, 수비는 _4판이 있으면 그것)
    E.G.O: ego.png(static/images/egoskill/<번호>/<id>_cg.webp, 512 RGBA), awk.png·cor.png(_awaken_profile·_erosion_profile)

spec.json 예
  {"identities": [{"id": 10516, "keywords": ["파열", "호흡"], "face": {"normal": [587, 187], "synced": [467, 227]},
                   "img": "off_10516", "specials": [[1051605, "스킬 3 참조", "skill3", 3]], "skip": []}],
   "egos": [{"id": 20811, "slug": "...", "img": "off_20811"}]}
- 패시브는 게임 데이터 personality-passive의 마지막 동기화 단계 목록에서 자동으로 고른다: 발동 조건이 있는 것(전투 패시브)을 먼저, 상시 패시브를 그다음에.
- 특수 스킬의 붙는 자리(attachTo)·참조 문구·단계(tier)는 spec에서 직접 정한다. 'HiddenSkill'(조건부로 바뀌는 같은 스킬의 다른 판)은 skip.
- 공식 키워드 설명 중 일반 키워드(GENERIC)는 사이트 설명 목록에 넣지 않는다(기존 관례)."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths
sys.path.insert(0, os.path.join(paths.TOOLS, 'gamedata'))
import official_text as OT
from PIL import Image

ROOT = paths.REPO
APP = os.path.join(ROOT, 'app.js'); REFS = os.path.join(ROOT, 'image_refs.js')
SIN = {'CRIMSON': '분노', 'SCARLET': '색욕', 'AMBER': '나태', 'SHAMROCK': '탐식', 'AZURE': '우울', 'INDIGO': '오만', 'VIOLET': '질투'}
SINNER = {1: '이상', 2: '파우스트', 3: '돈키호테', 4: '료슈', 5: '뫼르소', 6: '홍루', 7: '히스클리프', 8: '이스마엘', 9: '로쟈', 10: '싱클레어', 11: '오티스', 12: '그레고르'}
GENERIC = {'타격 취약', '관통 취약', '참격 취약', '진동 폭발', '공격 레벨 증가', '공격 위력 증가', '피해량 증가', '피해량 감소', '방어 레벨 감소',
           '방어 레벨 증가', '충전 인격', '호흡 인격', '합 위력 감소', '합 위력 증가', '위력 증가', '위력 감소', '취약', '신속', '속박', '보호', '보호막'}
EGO_SP = {'ZAYIN': '끈 20개 필요', 'TETH': '끈 25개 필요', 'HE': '끈 30개 필요', 'WAW': '끈 35개 필요', 'ALEPH': '끈 40개 필요'}

def js(v):
    if v is None: return 'null'
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, str): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list): return '[' + ','.join(js(x) for x in v) + ']'
    key = lambda k: str(k) if re.fullmatch(r'[A-Za-z_$][\w$]*|\d+', str(k)) else json.dumps(str(k), ensure_ascii=False)
    return '{' + ','.join(f'{key(k)}:{js(x)}' for k, x in v.items()) + '}'
def save(im, d, prefix=''):
    nums = [int(n[len(prefix):].split('.')[0]) for n in os.listdir(os.path.join(ROOT, d)) if n.startswith(prefix) and n[len(prefix):].split('.')[0].isdigit()]
    rel = f'{d}/{prefix}{max(nums) + 1:04d}.webp' if prefix else f'{d}/{max(nums) + 1}.webp'
    assert not os.path.exists(os.path.join(ROOT, rel))
    im.save(os.path.join(ROOT, rel), 'WEBP', quality=85)
    return rel
def img(d, n): return Image.open(os.path.join(paths.WORK, d, n + '.png'))
def full(d, n): return img(d, n).convert('RGB').resize((1280, 720), Image.LANCZOS)
def icon(d, n): return img(d, n).convert('RGB').resize((256, 256), Image.LANCZOS)
def portrait(im, fx, fy):
    left = max(0, min(1280 - 480, fx - 240)); top = max(0, min(720 - 640, fy - 160))
    return im.crop((left, top, left + 480, top + 640)).resize((300, 400), Image.LANCZOS)
def banner(im, fy):
    top = max(0, min(720 - 320, fy - 180))
    return im.crop((0, top, 1280, top + 320)).resize((640, 160), Image.LANCZOS)
def insert_entry(src, name, line, after_prefix=None):
    s = src.index(f'const {name} = '); e = src.index('\n};', s)
    if after_prefix:
        idx = src.rfind('\n' + after_prefix, s, e)
        if idx != -1:
            eol = src.index('\n', idx + 1)
            return src[:eol + 1] + line + '\n' + src[eol + 1:]
    prev = src[:e].rstrip()
    if not prev.endswith(',') and not prev.endswith('{'):
        src = prev + ',' + src[e:]; e = src.index('\n};', s)
    return src[:e] + '\n' + line + src[e:]
def insert_data_row(app, sinner, data_obj):
    """DATA 배열에서 그 수감자의 마지막 행 뒤에 넣는다. 마지막 행이 배열 맨 끝(쉼표 없음)이면 배열 끝에 붙인다."""
    last = app.rindex(f'"sinner":  "{sinner}"', 0, app.index('const SINS = '))
    data_end = app.index('\n]\n;', last)
    close = app.find('\n    },', last)
    if close == -1 or close > data_end:
        return app[:data_end] + ',' + data_obj.rstrip(',') + app[data_end:]
    close += len('\n    },')
    return app[:close] + data_obj + app[close:]

def gamedata(sub):
    out = []
    for f in glob.glob(os.path.join(paths.GAMEDATA, sub, '*.json')):
        try: out += json.load(open(f, encoding='utf-8-sig')).get('list', [])
        except Exception: pass
    return out
SKILLS = {x['id']: x for x in gamedata('skill')}
PASSIVES = {x['id']: x for x in gamedata('passive')}
PERS = {x['id']: x for x in gamedata('personality')}
PP = {x.get('personalityID'): x for x in gamedata('personality-passive')}
EGOS = {x['id']: x for x in gamedata('ego')}
def merged(sid):
    m = {}
    for lv in SKILLS[sid]['skillData']:
        for k, v in lv.items():
            if v is not None: m[k] = v
    return m
def kr_name(kind, i):
    f = {'personality': 'KR_Personalities', 'ego': 'KR_Egos'}[kind]
    for p in glob.glob(os.path.join(paths.GAMEDATA, 'loc', f + '*.json')):
        for x in json.load(open(p, encoding='utf-8-sig')).get('dataList', []):
            if x.get('id') == i: return re.sub(r'::\s+', '::', re.sub(r'\s+', ' ', x.get('title') or x.get('name') or '')).strip()
    return None

def skill_entry(sid, sinner_no):
    m = merged(sid)
    name, coins = OT.skill_texts(sid, sinner_no)
    assert name, f'공식 텍스트에 없는 스킬 {sid}'
    return {'name': name, 'sin': SIN[m['attributeType']], 'power': str(m['defaultValue']), 'coin': f"+{m['coinList'][0]['scale']}",
            'coinCount': len(m['coinList']), 'coinEffects': coins}
def passive_entry(pid):
    name, text = OT.passive_text(pid)
    x = PASSIVES[pid]
    e = {'name': name, 'sin': None, 'count': None}
    if x.get('attributeStockCondition'):
        e['conditions'] = [{'sin': SIN[c['type']], 'count': str(c['value'])} for c in x['attributeStockCondition']]
    elif x.get('attributeResonanceCondition'):
        c = x['attributeResonanceCondition'][0]; e['sin'] = SIN[c['type']]; e['count'] = str(c['value'])
    e['effect'] = text
    return e
def support_entry(pid):
    name, text = OT.passive_text(pid)
    x = PASSIVES[pid]
    if x.get('attributeResonanceCondition'):
        cond = ' + '.join(f"{SIN[c['type']]} {c['value']}" for c in x['attributeResonanceCondition']) + ' 공명'
    else:
        cond = ' + '.join(f"{SIN[c['type']]} {c['value']}" for c in x['attributeStockCondition']) + ' 보유'
    return name, cond, text

def build_identity(spec):
    pid = spec['id']; sn = int(str(pid)[1:3]); p = PERS[pid]
    tiers = {a['skillId']: a['number'] for a in p['attributeList']}
    base_ids = [sid for sid, n in tiers.items() if n > 0]
    base_ids.sort(key=lambda s: SKILLS[s].get('skillTier', 0))
    base = [skill_entry(s, sn) for s in base_ids]
    defense = skill_entry(p['defenseSkillIDList'][0], sn)
    specials = []
    for sid, ref, attach, tier in spec.get('specials', []):
        e = skill_entry(sid, sn); e.update(refNote=ref, attachTo=attach, tier=tier); specials.append(e)
    pp = PP[pid]
    battle = max(pp['battlePassiveList'], key=lambda g: g['level'])['passiveIDList']
    cond = [i for i in battle if PASSIVES[i].get('attributeStockCondition') or PASSIVES[i].get('attributeResonanceCondition')]
    always = [i for i in battle if i not in cond]
    support = max(pp['supporterPassiveList'], key=lambda g: g['level'])['passiveIDList'][0]
    profile = {'skills': [{'sin': s['sin'], 'tier': i + 1, 'num': tiers[sid]} for i, (s, sid) in enumerate(zip(base, base_ids))],
               'defense': [{'sin': defense['sin'], 'tier': 1}]}
    icons = {f'skill{i + 1}': str(s) for i, s in enumerate(base_ids)}; icons['def'] = str(p['defenseSkillIDList'][0])
    return dict(id=pid, sinner=SINNER[sn], identity=kr_name('personality', pid), img=spec['img'], face=spec['face'],
                icons=icons, special_icons=[str(s[0]) for s in spec.get('specials', [])], keywords=spec['keywords'],
                support=support_entry(support), profile=profile, detail={'skills': base, 'defense': defense},
                specials=specials, passive=[passive_entry(i) for i in cond + always],
                skill_ids=base_ids + list(p['defenseSkillIDList'][:1]) + [s[0] for s in spec.get('specials', [])], passive_ids=cond + always + [support])

def ego_skill(sid, sinner_no):
    m = merged(sid)
    for x in OT._load(f'KR_Skills_Ego_Personality-{sinner_no:02d}.json')['dataList']:
        if x['id'] == sid:
            lv = x['levelList'][-1]
            coins = {}
            for i, c in enumerate(lv.get('coinlist') or [], 1):
                coins[i] = ' '.join(OT.convert(d.get('desc')) for d in (c.get('coindescs') or []) if d.get('desc'))
            head = OT.convert(lv.get('desc'))
            if head: coins[1] = (head + ' ' + coins.get(1, '')).strip()
            op = '+' if m['coinList'][0].get('operatorType', 'ADD') == 'ADD' else '-'
            return {'name': lv.get('name'), 'sin': SIN[m['attributeType']], 'power': str(m['defaultValue']),
                    'coin': f"{op}{m['coinList'][0]['scale']}", 'weight': str(m.get('targetNum', 1)), 'coinEffects': {k: v for k, v in coins.items() if v}}, m
    raise SystemExit(f'공식 텍스트에 없는 E.G.O 스킬 {sid}')

def build_ego(spec):
    eid = spec['id']; e = EGOS[eid]; sn = e['characterId']
    awk, ma = ego_skill(e['awakeningSkillId'], sn)
    cor, mc = ego_skill(e['corrosionSkillId'], sn)
    pname = ptext = None
    for x in OT._load('KR_Passive_Ego.json')['dataList']:
        if x['id'] == (e.get('awakeningPassiveList') or [None])[0]: pname, ptext = x.get('name'), OT.convert(x.get('desc'))
    lvl = lambda m: f"{65 + m.get('skillLevelCorrection', 0)}(+{m.get('skillLevelCorrection', 0)})"
    title = f"{kr_name('ego', eid)} {SINNER[sn]}"
    return dict(id=eid, slug=spec['slug'], img=spec['img'],
                data={'sinner': SINNER[sn], 'title': title, 'grade': e['egoType'], 'sin': awk['sin'], 'season': spec.get('season', e.get('season'))},
                skill={'awakening': awk, 'corrosion': cor},
                passive={'name': pname, 'effect': ptext, 'atkLevel': f'{lvl(ma)} / {lvl(mc)}', 'sp': EGO_SP.get(e['egoType'])},
                cost=[{'sin': SIN[r['attributeType']], 'count': r['num']} for r in e['requirementList']],
                skill_ids=[e['awakeningSkillId'], e['corrosionSkillId']], passive_ids=list(e.get('awakeningPassiveList') or []))

def keyword_ids(skill_ids, passive_ids, ego_skill_ids=(), ego_passive_ids=()):
    tags, kws = OT.tables()
    raw = []
    def from_list(fname, ids):
        for x in OT._load(fname)['dataList']:
            if x.get('id') in ids:
                if 'levelList' in x:
                    lv = x['levelList'][-1]; raw.append(lv.get('desc') or '')
                    for c in lv.get('coinlist') or []: raw.extend(d.get('desc') or '' for d in c.get('coindescs') or [])
                else: raw.append(x.get('desc') or '')
    for sid in skill_ids: from_list(f'KR_Skills_personality-{int(str(sid)[1:3]):02d}.json', {sid})
    from_list('KR_Passives.json', set(passive_ids))
    for sid in ego_skill_ids: from_list(f'KR_Skills_Ego_Personality-{int(str(sid)[1:3]):02d}.json', {sid})
    from_list('KR_Passive_Ego.json', set(ego_passive_ids))
    ids = []
    for t in raw:
        for k in re.findall(r'\[([A-Za-z0-9_]+)\]', t):
            if k in kws and k not in tags and k not in ids: ids.append(k)
    return ids

def add_identity(app, refs, c):
    SN, ID = c['sinner'], c['identity']; IK = f'{SN}|{ID}'
    assert IK not in app, IK
    fn, fs = full(c['img'], 'normal'), full(c['img'], 'synced')
    (nx, ny), (sx, sy) = c['face']['normal'], c['face']['synced']
    P = {
        'full_normal': save(fn, 'images/portraits_full'), 'full_synced': save(fs, 'images/portraits_full_synced'),
        'por_normal': save(portrait(fn, nx, ny), 'images/portraits_normal'), 'por_synced': save(portrait(fs, sx, sy), 'images/portraits_synced'),
        'ban_normal': save(banner(fn, ny), 'images/banners_normal'), 'ban_synced': save(banner(fs, sy), 'images/banners_synced'),
    }
    sk = {k: save(icon(c['img'], n), 'images/ui/skill_icons', 'icon_') for k, n in c['icons'].items()}
    sp_icons = {s['name']: save(icon(c['img'], n), 'images/ui/skill_icons', 'icon_') for s, n in zip(c['specials'], c['special_icons'])}
    name, cond, eff = c['support']
    data_obj = (f'\n    {{\n        "sinner":  {js(SN)},\n        "identity":  {js(ID)},\n        "rarity":  "000",\n'
                f'        "supportPassiveName":  {js(name)},\n        "condition":  {js(cond)},\n'
                f'        "supportPassiveEffect":  {js(eff)}\n    }},')
    app = insert_data_row(app, SN, data_obj)
    pre = f'  "{SN}|'
    app = insert_entry(app, 'IDENTITY_KEYWORDS_DATA', f'  {js(IK)}: {js(c["keywords"])},', pre)
    app = insert_entry(app, 'IDENTITY_SKILL_PROFILE', f'  {js(IK)}: {js(c["profile"])},', pre)
    app = insert_entry(app, 'IDENTITY_SKILL_DETAIL', f'  {js(IK)}: {js(c["detail"])},', pre)
    app = insert_entry(app, 'IDENTITY_PASSIVE', f'  {js(IK)}: {js(c["passive"])},', pre)
    app = insert_entry(app, 'IDENTITY_SPECIAL_SKILLS', f'  {js(IK)}: {js(c["specials"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_BANNER_SYNCED_DATA', f'  {js(IK)}: {js(P["ban_synced"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_BANNER_NORMAL_DATA', f'  {js(IK)}: {js(P["ban_normal"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_SKILL_ICON_DATA', f'  {js(IK)}: {js(sk)},', pre)
    refs = insert_entry(refs, 'IDENTITY_SPECIAL_SKILL_ICON_DATA', f'  {js(IK)}: {js(sp_icons)},', pre)
    refs = insert_entry(refs, 'IDENTITY_PORTRAIT_SYNCED_DATA', f'  {js(IK)}: {js(P["por_synced"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_PORTRAIT_NORMAL_DATA', f'  {js(IK)}: {js(P["por_normal"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_PORTRAIT_FULL_NORMAL_DATA', f'  {js(IK)}: {js(P["full_normal"])},', pre)
    refs = insert_entry(refs, 'IDENTITY_PORTRAIT_FULL_SYNCED_DATA', f'  {js(IK)}: {js(P["full_synced"])},', pre)
    return app, refs

def add_ego(app, refs, c):
    slug = c['slug']; assert f'"{slug}"' not in app, slug
    p_ego = save(img(c['img'], 'ego').convert('RGBA').resize((512, 512), Image.LANCZOS), 'images/egos')
    p_awk = save(icon(c['img'], 'awk'), 'images/ui/skill_icons', 'icon_')
    p_cor = save(icon(c['img'], 'cor'), 'images/ui/skill_icons', 'icon_')
    app = insert_entry(app, 'EGO_DATA', f'  {js(slug)}: {js(c["data"])},')
    app = insert_entry(app, 'EGO_SKILL_DETAIL', f'  {js(slug)}: {js(c["skill"])},')
    app = insert_entry(app, 'EGO_PASSIVE_DETAIL', f'  {js(slug)}: {js(c["passive"])},')
    app = insert_entry(app, 'EGO_COST_DETAIL', f'  {js(slug)}: {js(c["cost"])},')
    refs = insert_entry(refs, 'EGO_ICON_DATA', f'  {js(slug)}: {js(p_ego)},')
    refs = insert_entry(refs, 'EGO_SKILL_ICON_DATA', f'  {js(slug)}: {js({"awakening": p_awk, "corrosion": p_cor})},')
    return app, refs

def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    ids = [build_identity(s) for s in spec.get('identities', [])]
    egos = [build_ego(s) for s in spec.get('egos', [])]
    app = open(APP, encoding='utf-8').read(); refs = open(REFS, encoding='utf-8').read()
    kw_block = app[app.index('const KEYWORD_DEFS'):app.index('const IDENTITY_KEYWORDS_DATA')]
    new_kw = {}
    kids = keyword_ids([s for c in ids for s in c['skill_ids']], [p for c in ids for p in c['passive_ids']],
                       [s for c in egos for s in c['skill_ids']], [p for c in egos for p in c['passive_ids']])
    for k in kids:
        name, desc = OT.keyword_desc(k)
        # '오만 취약'·'참격 위력 증가'처럼 속성 이름만 바뀌는 일반 키워드도 넣지 않는다
        if not name or name in GENERIC or re.search(r'(취약|위력 증가|위력 감소|피해량 증가|피해량 감소|내성 약화|레벨 증가|레벨 감소)$', name): continue
        if f'"{name}":' not in kw_block and name not in new_kw: new_kw[name] = re.sub(r'^-\s*', '', desc)
    if '--dry' in sys.argv:
        for c in ids: print(json.dumps({k: c[k] for k in ('sinner', 'identity', 'support', 'profile', 'detail', 'specials', 'passive')}, ensure_ascii=False, indent=1))
        for c in egos: print(json.dumps({k: c[k] for k in ('slug', 'data', 'skill', 'passive', 'cost')}, ensure_ascii=False, indent=1))
        print('새 키워드:', json.dumps(new_kw, ensure_ascii=False, indent=1)); print('이름을 못 찾은 태그:', OT.unknown)
        return
    for c in ids: app, refs = add_identity(app, refs, c)
    for c in egos: app, refs = add_ego(app, refs, c)
    for k, v in new_kw.items(): app = insert_entry(app, 'KEYWORD_DEFS', f'  {js(k)}: {js(v)},')
    open(APP, 'w', encoding='utf-8').write(app); open(REFS, 'w', encoding='utf-8').write(refs)
    print('반영:', [c['identity'] for c in ids], [c['data']['title'] for c in egos], '새 키워드:', list(new_kw), '이름을 못 찾은 태그:', OT.unknown)

if __name__ == '__main__':
    main()
