"""DIVE or DIE 한글패치 — 확인하며 더하는 설치, 실패 시 되돌리기, 해시로 지키는 제거.

본보기: tools/probablystolen/installer/engine.py. 다이브 오어 다이에 맞춘 것:
- 예전 설치기(apply_gui, 2026-07~10)가 남긴 기록 `installed_files.txt` 를 알아본다.
  그 목록의 파일은 우리 것이므로 새 버전으로 덮어쓰고, 새 기록으로 바꾼다.
- BepInEx 로더(winhttp.dll · doorstop · BepInEx/core)가 다른 판으로 이미 있으면
  덮어쓰지 않고 그대로 쓴다(다른 모드와 함께 쓰는 경우). 우리 것으로 세지도 않는다.
- 게임 원본 파일은 하나도 바꾸지 않는다. 더하는 곳은 게임 폴더의 BepInEx 와 로더 파일뿐이다.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile

EXE = 'Dive or Die.exe'
CHECK = 'Dive or Die_Data/Managed/Assembly-CSharp.dll'
PLUGIN = 'BepInEx/plugins/DIVE-or-DIE-HangulPatch/'
RECORD = PLUGIN + 'installed_manifest.json'
LEGACY = PLUGIN + 'installed_files.txt'
LOADER = ('winhttp.dll', 'doorstop_config.ini', '.doorstop_version', 'BepInEx/LICENSE_BepInEx.txt')

def sha(data): return hashlib.sha256(data).hexdigest()

def running():
    if os.name != 'nt':
        return False
    # 읽기만 한다. 설치기는 게임을 켜거나 끄지 않는다.
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE, '/FO', 'CSV', '/NH'],
                       capture_output=True, creationflags=0x08000000)
    return ('"' + EXE + '"').encode() in r.stdout

def safe(game, rel):
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or '..' in p.parts or ':' in rel or '\\' in rel:
        raise ValueError('배포물 경로 검사에 실패했습니다.')
    dest = (game / Path(*p.parts)).resolve()
    if not dest.is_relative_to(game) or dest == game:
        raise ValueError('게임 폴더 밖의 경로입니다.')
    return dest

def is_loader(rel):
    return rel in LOADER or rel.startswith('BepInEx/core/')

def allowed(rel):
    return is_loader(rel) or rel.startswith(PLUGIN)

def validate_game(game):
    game = Path(game).resolve()
    if not (game / EXE).is_file() or not (game / CHECK).is_file():
        raise ValueError('Dive or Die.exe 가 있는 게임 설치 폴더를 선택해 주세요.')
    if running():
        raise ValueError('게임을 완전히 종료한 뒤 다시 실행해 주세요.')
    return game

def legacy_files(game):
    """예전 설치기의 installed_files.txt — 해시 없이 경로만 적혀 있다."""
    p = safe(game, LEGACY)
    if not p.is_file():
        return []
    out = []
    for line in p.read_text('utf-8', errors='replace').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        rel = line.replace('\\', '/')
        try:
            safe(game, rel)
        except ValueError:
            continue
        if allowed(rel) and rel not in (RECORD, LEGACY):
            out.append(rel)
    return out

def record(game):
    p = safe(game, RECORD)
    data = json.loads(p.read_text('utf-8')) if p.exists() else {'files': {}}
    for rel, h in data['files'].items():
        safe(game, rel)
        if not allowed(rel) or rel == RECORD or not isinstance(h, str) or len(h) != 64:
            raise ValueError('설치 기록이 손상되었습니다.')
    return data

def atomic(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.dod-', dir=p.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp, p)
    finally:
        if Path(tmp).exists():
            Path(tmp).unlink()

def install(game, payload, log=lambda s: None, fail_after=None):
    game = validate_game(game)
    old = record(game)
    legacy = set(legacy_files(game)) if not old['files'] else set()
    if legacy:
        log('예전 설치기로 넣은 한글패치를 찾았습니다 — 새 버전으로 바꿉니다.')
    staged, owned, shared = {}, {}, []
    with zipfile.ZipFile(payload) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError('중복된 배포 경로입니다.')
        man = json.loads(z.read('manifest.json'))
        if set(names) != {'manifest.json', *man['files']}:
            raise ValueError('배포물 목록이 다릅니다.')
        for rel, h in man['files'].items():
            if not allowed(rel) or rel in (RECORD, LEGACY):
                raise ValueError('허용하지 않는 배포 경로입니다.')
            dest = safe(game, rel)
            data = z.read(rel)
            if sha(data) != h:
                raise ValueError('설치 자료가 손상되었습니다: ' + rel)
            current = sha(dest.read_bytes()) if dest.is_file() else None
            previous = old['files'].get(rel)
            # 전용 플러그인 폴더(DIVE-or-DIE-HangulPatch) 안은 우리 것뿐이다 — 기록이 없어도(덱의 옛 설치 등) 덮어쓴다.
            ours = previous is not None or rel in legacy or rel.startswith(PLUGIN)
            if current is not None and current != h and current != previous and not ours:
                if is_loader(rel):
                    shared.append(rel)  # 다른 판 BepInEx — 그대로 쓴다
                    continue
                raise ValueError('다른 패치 또는 수정된 파일과 충돌합니다: ' + rel)
            # 같은 내용의 남의 로더 파일은 함께 쓸 뿐, 우리 것으로 세거나 지우지 않는다.
            if current is None or ours:
                owned[rel] = h
            if current != h:
                staged[rel] = data
    if shared:
        log('이미 있는 BepInEx 를 그대로 씁니다(파일 %d개).' % len(shared))
    # 새 판에 없는 옛 우리 파일은 지운다 — 기록의 해시가 맞을 때만(예전 기록은 해시가 없어 경로로).
    obsolete = set()
    for r, h in old['files'].items():
        if r not in man['files'] and safe(game, r).is_file() and sha(safe(game, r).read_bytes()) == h:
            obsolete.add(r)
    for r in legacy:
        if r not in man['files'] and safe(game, r).is_file():
            obsolete.add(r)
    if safe(game, LEGACY).is_file():
        obsolete.add(LEGACY)
    changes = {**staged, **{r: None for r in obsolete}}
    receipt = {'version': man['version'], 'tr_round': man['tr_round'], 'game_build': man.get('game_build', ''),
               'files': owned, 'shared_loader': shared, 'original_assets_modified': False}
    changes[RECORD] = json.dumps(receipt, ensure_ascii=False, indent=1).encode('utf-8')
    backups, written = {}, []
    try:
        for rel, data in changes.items():
            dest = safe(game, rel)
            backups[rel] = dest.read_bytes() if dest.is_file() else None
            written.append(rel)
            if data is None:
                dest.unlink()
            else:
                atomic(dest, data)
            if fail_after is not None and len(written) >= fail_after:
                raise OSError('Injected write failure')
        for rel, h in man['files'].items():
            if rel in shared:
                continue
            if sha(safe(game, rel).read_bytes()) != h:
                raise ValueError('설치 후 해시가 다릅니다: ' + rel)
    except BaseException:
        for rel in reversed(written):
            dest = safe(game, rel)
            if backups[rel] is None:
                dest.unlink(missing_ok=True)
            else:
                atomic(dest, backups[rel])
        raise
    log('설치 완료 — %s · %s · 파일 %d개' % (man.get('stage', ''), man['version'], len(man['files'])))
    return receipt

def _cleanup_generated(game, log):
    """우리가 넣은 BepInEx 를 다 지웠고 다른 플러그인도 없으면, BepInEx 가 실행 중에 만든 것도 치운다."""
    bep = game / 'BepInEx'
    plugins = bep / 'plugins'
    if (bep / 'core').exists() and any((bep / 'core').iterdir()):
        return
    if plugins.exists() and any(plugins.iterdir()):
        return
    # BepInEx 본체가 없으면 로더(winhttp.dll · doorstop)는 쓸모가 없다 — 남기면 doorstop 이
    # 없는 BepInEx.Preloader.dll 을 찾는다. 본체가 사라졌을 때만 함께 치운다.
    for rel in ('BepInEx/LogOutput.log', 'BepInEx/LogOutput.log.1', 'BepInEx/config/BepInEx.cfg',
                'winhttp.dll', 'doorstop_config.ini', '.doorstop_version'):
        p = safe(game, rel)
        if p.is_file():
            p.unlink()
    cache = bep / 'cache'
    if cache.is_dir():
        shutil.rmtree(cache, ignore_errors=True)
    for d in ('BepInEx/plugins', 'BepInEx/patchers', 'BepInEx/config', 'BepInEx/core', 'BepInEx'):
        p = game / d
        try:
            p.rmdir()
        except OSError:
            pass
    log('BepInEx 가 만든 설정·로그도 정리했습니다.')

def uninstall(game, log=lambda s: None):
    game = validate_game(game)
    p = safe(game, RECORD)
    kept = {}
    if p.exists():
        data = record(game)
        for rel, h in data['files'].items():
            dest = safe(game, rel)
            if dest.is_file():
                if sha(dest.read_bytes()) == h:
                    dest.unlink()
                else:
                    kept[rel] = h
                    log('수정된 파일 보존: ' + rel)
        if kept:
            data['files'] = kept
            atomic(p, json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8'))
        else:
            p.unlink()
    else:
        legacy = legacy_files(game)
        if not legacy:
            raise ValueError('이 설치기나 예전 설치기로 설치한 기록이 없습니다.')
        log('예전 설치기로 넣은 한글패치를 지웁니다.')
        for rel in legacy:
            dest = safe(game, rel)
            if dest.is_file():
                dest.unlink()
        safe(game, LEGACY).unlink(missing_ok=True)
    plug = safe(game, PLUGIN.rstrip('/'))
    if plug.is_dir() and not any(plug.iterdir()):
        plug.rmdir()
    if not kept:
        _cleanup_generated(game, log)
    log('한글패치 제거 완료. 게임 원본·저장 데이터·다른 모드는 건드리지 않았습니다.')
    return {'preserved_modified': list(kept)}

# ---- 덱 진입점 (deck/CONTRACT_DECK_SCRIPT.md) — engine.py 뒤에 붙여 deck_install.py 가 된다 ----
# 표준 라이브러리만 쓴다. 창·Proton 실행·pip·게임 원본 쓰기 없음.
def deck_running():
    if os.name == 'nt':
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE, '/FO', 'CSV', '/NH'],
                           capture_output=True, creationflags=0x08000000)
        return ('"' + EXE + '"').encode() in r.stdout
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args = p.read_bytes().split(b'\0')
            if any(a.replace(b'\\', b'/').rsplit(b'/', 1)[-1].lower() == EXE.lower().encode('utf8') for a in args):
                return True
        except OSError:
            pass
    return False


running = deck_running


def deck_main():
    import argparse, sys
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    for mode in ('status', 'install', 'uninstall'):
        g.add_argument('--' + mode, action='store_true')
    ap.add_argument('--game', required=True)
    ap.add_argument('--steam-root')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--yes', action='store_true')
    a, _ = ap.parse_known_args()
    game = Path(a.game).resolve()
    try:
        own = safe(game, RECORD)
        if a.status:
            installed = own.is_file() or bool(legacy_files(game))
            old = record(game) if own.is_file() else {'version': '', 'files': {}}
            blocked, code = '', ''
            if not (game / EXE).is_file():
                blocked, code = 'Windows판 DIVE or DIE 가 필요합니다. Proton 으로 바꿔 주세요.', 'needs_proton'
            elif running():
                blocked = '게임을 종료한 뒤 설치해 주세요.'
            result = {'ok': True, 'installed': installed, 'version': old.get('version', ''), 'blocked': blocked,
                      'code': code, 'notes': []}
        elif a.install:
            if not a.yes:
                raise ValueError('--yes is required')
            here = Path(__file__).resolve().parent
            man = json.loads((here / 'manifest.json').read_text('utf-8'))
            payload = here / 'payload.zip'
            if sha(payload.read_bytes()) != man['payload_sha256']:
                raise ValueError('설치 묶음 해시가 다릅니다.')
            print('@hps progress 10 설치 자료 확인', flush=True)
            installed = install(game, payload, lambda s: print(s, flush=True))
            files = [{'path': r, 'before': None, 'after': h, 'on_change': 'keep'} for r, h in installed['files'].items()]
            print('@hps progress 100 설치 완료', flush=True)
            result = {'ok': True, 'version': installed['version'], 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
                      'notes': [], 'warnings': [],
                      'receipt': {'markers': [RECORD], 'files': files, 'cleanup': [RECORD]}}
        else:
            if not a.yes:
                raise ValueError('--yes is required')
            if own.exists() or legacy_files(game):
                removed = uninstall(game, lambda s: print(s, flush=True))
            else:
                removed = {'preserved_modified': []}
            if removed['preserved_modified']:
                # 사용자가 고친 파일이 남아 있으면 기록을 지우지 않게 실패로 돌려준다(규약 3.3).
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
