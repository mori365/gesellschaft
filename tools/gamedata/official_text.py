"""게임의 공식 한국어 텍스트(연심 저장소 data/lang/kr 사본)를 사이트 데이터 형식의 글자로 바꾼다.
나무위키를 쓸 수 없을 때(2026-12부터 이 PC에서도 Cloudflare 봇 확인으로 막힘) 새 인격·E.G.O 텍스트를 만드는 데 쓴다.

    python tools/gamedata/official_text.py 10117         # 인격 하나의 스킬·패시브 공식 텍스트를 변환해 출력 (확인용)

- 받기: fetch_kr() 가 연심 저장소에서 data/lang/kr/parsingdata(태그·키워드 이름), 스킬·패시브 텍스트를 tools/_work/yeonsim_kr 로 받는다.
- 변환: [WhenUse] 같은 태그는 KR_SkillTag 이름([사용시])으로, [Breath] 같은 키워드는 KR_BattleKeywords 이름(호흡)으로 바꾸고
  <style>·<color>·<noparse> 같은 서식 태그는 지운다. 이름을 못 찾은 태그는 그대로 두고 unknown 에 모은다.
- 텍스트·키워드의 저작권은 Project Moon. 연심은 이 자료에 권리를 주장하지 않음(저장소 NOTICE.md)."""
import glob, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths

REPO = 'yeon-sim/yeon-sim.github.io'
KR = os.path.join(paths.WORK, 'yeonsim_kr')

def _get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'gesellschaft-tools'})
    tok = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    if tok and 'api.github.com' in url: req.add_header('Authorization', f'Bearer {tok}')
    return urllib.request.urlopen(req, timeout=120).read()

def fetch_kr():
    """태그·키워드 이름표와 스킬·패시브 한국어 텍스트를 받는다(바뀐 파일만)."""
    tree = json.loads(_get(f'https://api.github.com/repos/{REPO}/git/trees/master?recursive=1'))['tree']
    os.makedirs(KR, exist_ok=True)
    n = 0
    for x in tree:
        p = x['path']
        if not (p.startswith('data/lang/kr/parsingdata/') or p.startswith('data/lang/kr/skill/')
                or p.startswith('data/lang/kr/passive/') or p.startswith('data/lang/kr/egoskill/')): continue
        dst = os.path.join(KR, os.path.basename(p))
        data = _get(f'https://raw.githubusercontent.com/{REPO}/master/{p}')
        if os.path.exists(dst) and open(dst, 'rb').read() == data: continue
        open(dst, 'wb').write(data); n += 1; time.sleep(0.2)
    return n

def _load(name):
    return json.load(open(os.path.join(KR, name), encoding='utf-8-sig'))

_tags = _keywords = None
def tables():
    global _tags, _keywords
    if _tags is None:
        _tags = {x['id']: x['name'] for x in _load('KR_SkillTag.json')['dataList']}
        _keywords = {}
        for f in sorted(glob.glob(os.path.join(KR, 'KR_BattleKeywords*.json'))):
            for x in json.load(open(f, encoding='utf-8-sig')).get('dataList', []):
                _keywords.setdefault(x['id'], x)
    return _tags, _keywords

unknown = set()
def convert(text):
    """공식 텍스트 한 덩어리 → 한 줄 글자"""
    if not text: return ''
    tags, kws = tables()
    def rep(m):
        k = m.group(1)
        if k in tags: return tags[k]
        if k in kws: return kws[k].get('name') or k
        unknown.add(k); return m.group(0)
    # 서식 태그만 지운다. 소속 이름은 '<흑수 - 사> 소속'처럼 꺾쇠로 감싸 오므로 꺾쇠만 떼고 남긴다
    t = re.sub(r'</?(?:style|color|noparse|link|sprite|size|b|i|u|font|material|align|mark|indent)\b[^>]*>', '', text)
    t = re.sub(r'<([^<>]+)>', r'\1', t)
    t = re.sub(r'\[([A-Za-z0-9_]+)\]', rep, t)
    t = t.replace('‘', "'").replace('’', "'")
    t = re.sub(r'\s*\n\s*', ' ', t)
    return re.sub(r'[ \t]+', ' ', t).strip()

def keyword_desc(kid):
    _, kws = tables()
    x = kws.get(kid)
    return (x.get('name'), convert(x.get('desc') or '')) if x else (None, None)

def skill_texts(skill_id, sinner_no):
    """스킬 id → (이름, {코인 번호: 효과}). 스킬 공통 효과는 1번 코인 앞에 붙인다(사이트 데이터 관례)."""
    for x in _load(f'KR_Skills_personality-{sinner_no:02d}.json')['dataList']:
        if x['id'] == skill_id:
            lv = x['levelList'][-1]
            coins = {}
            for i, c in enumerate(lv.get('coinlist') or [], 1):
                coins[i] = ' '.join(convert(d.get('desc')) for d in (c.get('coindescs') or []) if d.get('desc'))
            head = convert(lv.get('desc'))
            if head: coins[1] = (head + ' ' + coins.get(1, '')).strip()
            return lv.get('name'), {k: v for k, v in coins.items() if v}
    return None, {}

def passive_text(pid):
    for f in ('KR_Passives.json',):
        for x in _load(f)['dataList']:
            if x['id'] == pid: return x.get('name'), convert(x.get('desc'))
    return None, None

if __name__ == '__main__':
    pid = int(sys.argv[1]); sinner_no = int(str(pid)[1:3])
    def L(sub):
        out = []
        for f in glob.glob(os.path.join(paths.GAMEDATA, sub, '*.json')):
            try: out += json.load(open(f, encoding='utf-8-sig')).get('list', [])
            except Exception: pass
        return out
    skills = {x['id']: x for x in L('skill') if str(x['id']).startswith(str(pid))}
    for sid in sorted(skills):
        name, coins = skill_texts(sid, sinner_no)
        print(f'== {sid} {name}')
        for k, v in coins.items(): print(f'  [{k}] {v}')
    pp = next((x for x in L('personality-passive') if x.get('personalityID') == pid), {})
    ids = []
    for g in (pp.get('battlePassiveList') or []) + (pp.get('supporterPassiveList') or []):
        for i in g['passiveIDList']:
            if i not in ids: ids.append(i)
    for i in ids:
        print(f'== passive {i}', *passive_text(i))
    if unknown: print('이름을 못 찾은 태그:', sorted(unknown))
