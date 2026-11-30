"""An Amazing Wizard 한글패치 설치·제거 — 추가 파일만 넣고(게임 원본을 덮지 않는다), 실패하면 되돌리고, 제거는 해시가 같은 우리 파일만 지운다.
윈도우판(An Amazing Wizard.exe · winhttp.dll)과 리눅스판(An_Amazing_Wizard.x86_64 · run_bepinex.sh — 스팀덱은 이쪽)을 한 묶음으로 다룬다.
본보기: tools/dressmaker/installer/engine.py (2026-11-26 Claude Fable 5.2)"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile
EXE = {'win': 'An Amazing Wizard.exe', 'linux': 'An_Amazing_Wizard.x86_64'}
DATA = {'win': 'An Amazing Wizard_Data', 'linux': 'An_Amazing_Wizard_Data'}
PLUG = 'BepInEx/plugins/AmazingWizard.Korean/'
RECORD = PLUG + 'installed_manifest.json'
BEP_CFG = 'BepInEx/config/BepInEx.cfg'       # 없을 때만 넣는다(다른 모드의 설정은 건드리지 않는다). 우리 소유로 적지 않는다 — BepInEx 가 실행 중에 다시 쓴다.
LOADER = ('winhttp.dll', 'doorstop_config.ini', '.doorstop_version', 'run_bepinex.sh', 'libdoorstop.so')

def sha(data): return hashlib.sha256(data).hexdigest()
def platform_of(game):
    game = Path(game)
    for k in ('win', 'linux'):
        if (game / EXE[k]).is_file() and (game / DATA[k] / 'Managed/Assembly-CSharp.dll').is_file(): return k
    return None
def running():
    if os.name == 'nt':
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE['win'], '/FO', 'CSV', '/NH'], capture_output=True, creationflags=0x08000000)
        return ('"' + EXE['win'] + '"').encode() in r.stdout
    names = {EXE['win'].lower().encode('utf8'), EXE['linux'].lower().encode('utf8')}
    for q in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args = q.read_bytes().split(b'\0')
            if any(a.replace(b'\\', b'/').rsplit(b'/', 1)[-1].lower() in names for a in args): return True
        except OSError: pass
    return False
def safe(game, rel):
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or '..' in p.parts or ':' in rel or '\\' in rel: raise ValueError('배포물 경로 검사에 실패했습니다.')
    dest = (game / Path(*p.parts)).resolve()
    if not dest.is_relative_to(game) or dest == game: raise ValueError('게임 폴더 밖의 경로입니다.')
    return dest
def allowed(rel):
    return rel in LOADER or rel == BEP_CFG or rel.startswith(('BepInEx/core/', PLUG))
def validate_game(game):
    game = Path(game).resolve()
    plat = platform_of(game)
    if plat is None: raise ValueError('An Amazing Wizard 실행 파일이 있는 게임 설치 폴더를 선택해 주세요.')
    if running(): raise ValueError('게임을 완전히 종료한 뒤 다시 시도해 주세요.')
    return game, plat
def record(game):
    p = safe(game, RECORD)
    data = json.loads(p.read_text('utf-8')) if p.exists() else {'files': {}}
    for rel, h in data['files'].items():
        safe(game, rel)
        if not allowed(rel) or rel in (RECORD, BEP_CFG) or not isinstance(h, str) or len(h) != 64: raise ValueError('설치 기록이 손상되었습니다.')
    return data
def atomic(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.awko-', dir=p.parent)
    try:
        with os.fdopen(fd, 'wb') as f: f.write(data)
        os.replace(tmp, p)
    finally:
        if Path(tmp).exists(): Path(tmp).unlink()
def install(game, payload, log=lambda s: None, fail_after=None):
    game, plat = validate_game(game); old = record(game); staged = {}; owned = {}
    with zipfile.ZipFile(payload) as z:
        names = z.namelist()
        if len(names) != len(set(names)): raise ValueError('중복된 배포 경로입니다.')
        man = json.loads(z.read('manifest.json'))
        if set(names) != {'manifest.json', *man['files']}: raise ValueError('배포물 목록이 다릅니다.')
        only = man.get('os', {})                       # 경로 → 'win' | 'linux' (없으면 공통)
        want = {rel: h for rel, h in man['files'].items() if only.get(rel) in (None, plat)}
        for rel, h in want.items():
            if not allowed(rel) or rel == RECORD: raise ValueError('허용하지 않는 배포 경로입니다.')
            dest = safe(game, rel); data = z.read(rel)
            if sha(data) != h: raise ValueError('설치 자료가 손상되었습니다: ' + rel)
            current = sha(dest.read_bytes()) if dest.exists() else None
            if rel == BEP_CFG:
                if current is None: staged[rel] = data   # 없을 때만. 소유로 적지 않는다.
                continue
            previous = old['files'].get(rel)
            if current is not None and current not in (h, previous): raise ValueError('다른 패치 또는 수정된 파일과 충돌합니다: ' + rel)
            # 이미 있던 같은 내용의 로더 파일(다른 모드 것)은 함께 쓸 뿐 소유하지 않는다 — 제거 때 지우지 않는다.
            if current is None or previous is not None: owned[rel] = h
            if current != h: staged[rel] = data
    obsolete = {r for r, h in old['files'].items() if r not in want and safe(game, r).is_file() and sha(safe(game, r).read_bytes()) == h}
    changes = {**staged, **{r: None for r in obsolete}}
    receipt = {'version': man['version'], 'tr_round': man['tr_round'], 'stage': man.get('stage', ''), 'platform': plat, 'files': owned, 'original_assets_modified': False}
    changes[RECORD] = json.dumps(receipt, ensure_ascii=False, indent=1).encode('utf-8')
    backups = {}; written = []
    try:
        for rel, data in changes.items():
            dest = safe(game, rel); backups[rel] = dest.read_bytes() if dest.exists() else None
            written.append(rel)
            if data is None: dest.unlink()
            else: atomic(dest, data)
            if fail_after is not None and len(written) >= fail_after: raise OSError('Injected write failure')
        for rel, h in want.items():
            if rel != BEP_CFG and sha(safe(game, rel).read_bytes()) != h: raise ValueError('설치 후 해시가 다릅니다: ' + rel)
        if plat == 'linux' and os.name != 'nt':
            for rel in ('run_bepinex.sh', 'libdoorstop.so'):
                if rel in want: os.chmod(safe(game, rel), 0o755)
    except BaseException:
        for rel in reversed(written):
            dest = safe(game, rel)
            if backups[rel] is None: dest.unlink(missing_ok=True)
            else: atomic(dest, backups[rel])
        raise
    log('설치 완료 — ' + str(man.get('stage', '')) + ' 번역 · 한글 글꼴 ' + str(man['fonts']) + '종 (' + ('윈도우판' if plat == 'win' else '리눅스판') + ')')
    return receipt
def uninstall(game, log=lambda s: None):
    game, plat = validate_game(game); p = safe(game, RECORD)
    if not p.exists(): raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    data = record(game); kept = {}
    for rel, h in data['files'].items():
        dest = safe(game, rel)
        if dest.is_file():
            if sha(dest.read_bytes()) == h: dest.unlink()
            else: kept[rel] = h; log('수정된 파일 보존: ' + rel)
    if kept:
        data['files'] = kept; atomic(p, json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8'))
    else:
        p.unlink(); cleanup_runtime(game, log)
    log('패치 제거 완료. 저장 데이터와 다른 모드는 보존했습니다.')
    return {'preserved_modified': list(kept)}
# BepInEx·플러그인이 실행 중에 스스로 만든 것(로그·설정·캐시). 다른 모드가 하나도 없을 때만 지우고, 빈 폴더를 걷는다.
RUNTIME = ('BepInEx/LogOutput.log', 'BepInEx/ErrorLog.log', BEP_CFG, 'BepInEx/config/com.summerspring.amazingwizard.ko.cfg')
def cleanup_runtime(game, log=lambda s: None):
    root = game / 'BepInEx'
    if not root.is_dir(): return
    mine = game / 'BepInEx/config/com.summerspring.amazingwizard.ko.cfg'      # 우리 플러그인 설정은 다른 모드가 있어도 지운다
    rest = [q for q in root.rglob('*') if q.is_file() and q.relative_to(game).as_posix() not in RUNTIME and not q.relative_to(game).as_posix().startswith('BepInEx/cache/')]
    if rest:
        mine.unlink(missing_ok=True)
        log('다른 모드 파일이 있어 BepInEx 폴더는 남겼습니다.'); return
    for q in sorted(root.rglob('*'), key=lambda x: len(x.parts), reverse=True):
        if q.is_file(): q.unlink()
        elif q.is_dir() and not any(q.iterdir()): q.rmdir()
    if root.is_dir() and not any(root.iterdir()): root.rmdir()


# ---------- 스팀덱 입구 (deck/CONTRACT_DECK_SCRIPT.md) ----------
# build_installer.py 가 engine.py 뒤에 이 파일을 붙여 deck_install.py 한 파일로 만든다 — 윈도우 마법사와 같은 설치·제거 코드를 쓴다.
# 표준 라이브러리만. 인터넷·Proton 실행·게임 폴더 밖 쓰기 없음. 게임 원본 파일은 덮지 않는다.
# 이 게임은 스팀덱에서 리눅스판으로 돈다(스팀 권장 실행 환경 native) → BepInEx 리눅스판(run_bepinex.sh).
# 사용자가 Proton 을 강제해 윈도우판이 깔려 있으면 윈도우판 로더(winhttp.dll)를 넣는다.
LAUNCH = {'linux': './run_bepinex.sh %command%', 'win': 'WINEDLLOVERRIDES="winhttp=n,b" %command%'}

def deck_main():
    import argparse, sys
    ap = argparse.ArgumentParser(); g = ap.add_mutually_exclusive_group(required=True)
    for mode in ('status', 'install', 'uninstall'): g.add_argument('--' + mode, action='store_true')
    ap.add_argument('--game', required=True); ap.add_argument('--steam-root'); ap.add_argument('--json', action='store_true'); ap.add_argument('--yes', action='store_true')
    a, _ = ap.parse_known_args(); game = Path(a.game).resolve()
    try:
        own = safe(game, RECORD)
        if a.status:
            installed = own.is_file(); old = record(game) if installed else {'version': '', 'files': {}}
            plat = platform_of(game)
            blocked = '' if plat else 'An Amazing Wizard 게임 폴더를 찾지 못했습니다. 게임을 설치한 뒤 다시 눌러 주세요.'
            if plat and running(): blocked = '게임을 종료한 뒤 설치해 주세요.'
            result = {'ok': True, 'installed': installed, 'version': old.get('version', ''), 'blocked': blocked, 'code': '', 'notes': []}
        elif a.install:
            if not a.yes: raise ValueError('--yes is required')
            here = Path(__file__).resolve().parent; man = json.loads((here / 'manifest.json').read_text('utf-8'))
            payload = here / 'payload.zip'
            if sha(payload.read_bytes()) != man['payload_sha256']: raise ValueError('설치 묶음 해시가 다릅니다.')
            print('@hps progress 10 설치 자료 확인', flush=True)
            got = install(game, payload, print)
            files = [{'path': r, 'before': None, 'after': h, 'on_change': 'keep'} for r, h in got['files'].items()]
            print('@hps progress 100 설치 완료', flush=True)
            result = {'ok': True, 'version': got['version'], 'launch_line': LAUNCH[got['platform']],
                      'notes': ['처음 켤 때부터 한국어로 나옵니다. 다른 언어는 게임의 설정 → 접근성 → 언어에서 고릅니다.',
                                '처음 켤 때 한글 글꼴을 준비하느라 화면이 뜨기까지 몇 초 더 걸립니다.'],
                      'warnings': [], 'receipt': {'markers': [RECORD], 'files': files, 'cleanup': [RECORD]}}
        else:
            if not a.yes: raise ValueError('--yes is required')
            removed = uninstall(game, print) if own.exists() else {'preserved_modified': []}
            if removed['preserved_modified']:
                # 사용자가 고친 우리 파일이 있으면 기록을 남기고 실패로 알린다(플러그인이 영수증을 남겨 다시 시도할 수 있게)
                raise ValueError('수정된 패치 파일을 보존했습니다: ' + ', '.join(removed['preserved_modified']))
            result = {'ok': True, 'notes': []}
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')), flush=True)
        return 0
    except Exception as e:
        print(json.dumps({'ok': False, 'error': str(e), 'code': 'install_failed'}, ensure_ascii=False), flush=True)
        return 1

if __name__ == '__main__':
    import sys
    sys.exit(deck_main())
