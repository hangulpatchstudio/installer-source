"""Kathy Rain 한글패치 설치·제거 (2026-10-22, Claude Opus 5.5) — 설치 마법사(installer.py)와 검사(verify_installer.py)가 함께 쓴다.

게임 원본은 덮어쓰지 않는다. 하는 일은 셋뿐이다.
  1. 원래 KathyRain.exe(엔진 + 게임 데이터)를 KathyRain.ags 로 **이름만** 바꾼다.
  2. AGS 3.6.2 엔진을 KathyRain.exe 로 넣고, 한글 파일(번역·글꼴·플러그인·그림 묶음·SDL2)을 더한다(원래 없는 파일만).
  3. acsetup.cfg 에 translation=Korean · [log] file=all:info 를 적는다(원본은 기록 폴더에 보관).
     이 파일은 스팀 클라우드로 기기끼리 맞춰진다. 예전에 적던 datafile=KathyRain.ags 가 한글패치 없는 게임에 가면
     게임이 켜지지 않아서 이제 적지 않는다(엔진이 KathyRain.ags 를 스스로 찾는다). 남아 있는 것은 clean_cfg 가 걷어 낸다.
제거는 거꾸로: 더한 파일을 해시가 같을 때만 지우고, .ags 를 exe 로 되돌리고, acsetup.cfg 를 원본으로 돌린다.
스팀이 파일 검사·업데이트로 원래 exe 를 되돌려 놓은 경우(.ags 가 남음)도 다시 설치·제거할 수 있다.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile

EXE = 'KathyRain.exe'
AGS = 'KathyRain.ags'
CFG = 'acsetup.cfg'
RECORD_DIR = '_hangulpatch_backup'
RECORD = RECORD_DIR + '/installed_manifest.json'
ORIG_SIZE = 197487159          # 확인한 스팀판 1.0.4 의 KathyRain.exe. 다르면 안내만 한다
CLIB_TAIL = b'CLIB\x01\x02\x03\x04SIGE'
VERSION = '20261026_02'


def sha(data): return hashlib.sha256(data).hexdigest()


def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def running():
    if os.name != 'nt':
        return False
    # 읽기만 한다 — 게임을 켜거나 끄지 않는다.
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE, '/FO', 'CSV', '/NH'], capture_output=True, creationflags=0x08000000)
    return ('"' + EXE + '"').encode() in r.stdout


def is_original_exe(p):
    """원래 KathyRain.exe(끝에 게임 데이터 묶음이 붙은 것)인가. 게임 버전이 달라도 설치를 막지 않으므로 크기는 보지 않는다."""
    if not p.is_file() or p.stat().st_size < len(CLIB_TAIL):
        return False
    with open(p, 'rb') as f:
        f.seek(-12, 2)
        return f.read(12) == CLIB_TAIL


def safe(game, rel):
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or '..' in p.parts or ':' in rel or '\\' in rel:
        raise ValueError('배포물 경로 검사에 실패했습니다.')
    dest = (game / Path(*p.parts)).resolve()
    if not dest.is_relative_to(game) or dest == game:
        raise ValueError('게임 폴더 밖의 경로입니다.')
    return dest


def allowed(rel):
    """설치기가 만들 수 있는 파일 — 이 밖의 경로는 배포물에 있어도 거부한다."""
    if rel in (EXE, 'SDL2.dll', 'agsspritefont.dll', 'agsteam.dll', 'agsspritefont_kr.cfg', 'Korean.tra', 'kathyrain_images.krim'):
        return True
    if rel.startswith('agsfnt') and rel.endswith('.ttf') and rel[6:-4].isdigit():
        return True
    return rel.startswith('hangulpatch_licenses/') and rel.count('/') == 1


def load_record(game):
    p = safe(game, RECORD)
    if not p.exists():
        return None
    data = json.loads(p.read_text('utf-8'))
    for rel, h in data.get('files', {}).items():
        safe(game, rel)
        if not allowed(rel) or not isinstance(h, str) or len(h) != 64:
            raise ValueError('설치 기록이 손상되었습니다.')
    return data


def validate_game(game):
    game = Path(game).resolve()
    if not (game / EXE).is_file() or not (game / 'speech.vox').is_file():
        raise ValueError('KathyRain.exe 가 있는 Kathy Rain 설치 폴더를 선택해 주세요.')
    if running():
        raise ValueError('게임을 완전히 종료한 뒤 다시 실행해 주세요.')
    return game


def set_cfg(text, section, key, value):
    """acsetup.cfg 의 [section] key=value 를 쓴다(없으면 만든다). 줄 끝은 CRLF."""
    lines = text.splitlines()
    out, cur, done, has_sec = [], None, False, False
    for ln in lines:
        s = ln.strip()
        if s.startswith('[') and s.endswith(']'):
            if cur == section and not done:
                out.append('%s=%s' % (key, value)); done = True
            cur = s[1:-1]; has_sec |= cur == section
        elif cur == section and s.split('=', 1)[0].strip() == key:
            if not done:
                out.append('%s=%s' % (key, value)); done = True
            continue
        out.append(ln)
    if not done:
        if not has_sec:
            out.append('[%s]' % section)
        out.append('%s=%s' % (key, value))
    return '\r\n'.join(out) + '\r\n'


def clean_cfg(raw):
    """지난 설치가 적은 값이 원래 설정에 섞여 있으면(스팀 클라우드가 되돌려 놓은 것) 그 줄만 걷어 낸다. 없으면 그대로 돌려준다.
    공식 한국어가 없는 게임이라 translation=Korean 도 우리만 적는 값이다."""
    lines, ours = raw.decode('latin-1').splitlines(), ('datafile=' + AGS, 'translation=Korean')
    if not any(ln.strip() in ours for ln in lines):
        return raw
    out = []
    for ln in [x for x in lines if x.strip() not in (*ours, 'file=all:info')] + ['[']:
        if out and out[-1].strip() == '[log]' and ln.startswith('['):
            out.pop()                           # 우리 값만 있던 [log]
        out.append(ln)
    return ''.join(ln + '\r\n' for ln in out[:-1]).encode('latin-1')


def atomic(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.kathyrain-', dir=p.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp, p)
    finally:
        if Path(tmp).exists():
            Path(tmp).unlink()


def _restore_after_steam(game, rec, log):
    """스팀이 원래 exe 를 되돌려 놓았다 — 남은 .ags 는 같은 원본이면 지운다."""
    ags = game / AGS
    if ags.exists():
        ours = sha_file(ags) == rec['ags_sha256'] if rec and rec.get('ags_sha256') else ags.stat().st_size in (ORIG_SIZE, (game / EXE).stat().st_size)
        if not ours:
            raise ValueError('KathyRain.ags 가 원래 게임 데이터와 다릅니다. 손으로 확인해 주세요.')
        ags.unlink()
        log('스팀이 되돌린 원래 실행 파일을 확인했습니다. 남은 KathyRain.ags 를 정리했습니다.')


def install(game, payload, log=lambda s: None, fail_after=None):
    game = validate_game(game)
    rec = load_record(game)
    exe, ags, cfg = game / EXE, game / AGS, game / CFG
    with zipfile.ZipFile(payload) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError('중복된 배포 경로입니다.')
        man = json.loads(z.read('manifest.json'))
        if set(names) != {'manifest.json', *man['files']}:
            raise ValueError('배포물 목록이 다릅니다.')
        data = {}
        for rel, h in man['files'].items():
            if not allowed(rel) or rel.startswith(RECORD_DIR):
                raise ValueError('허용하지 않는 배포 경로: ' + rel)
            safe(game, rel)
            b = z.read(rel)
            if sha(b) != h:
                raise ValueError('설치 자료가 손상되었습니다: ' + rel)
            data[rel] = b
    engine_sha = man['files'][EXE]

    # 지금 상태 가리기
    if is_original_exe(exe):
        if ags.exists():
            _restore_after_steam(game, rec, log)
        rec = None if rec is None else rec      # 기록이 남아 있으면 아래 파일 비교에 쓴다(우리 것만 덮는다)
        fresh = True
    elif exe.is_file() and sha_file(exe) in ({engine_sha} | ({rec['files'].get(EXE)} if rec else set())):
        if not rec or not ags.exists() or not is_original_exe(ags):
            raise ValueError('설치 기록 또는 KathyRain.ags 가 없습니다. 게임 파일 검사로 원래대로 돌린 뒤 다시 설치해 주세요.')
        fresh = False
    else:
        raise ValueError('KathyRain.exe 가 게임 데이터가 든 원래 실행 파일도, 이 한글패치의 엔진도 아닙니다. 게임 파일 검사 뒤 다시 실행해 주세요.')
    if (exe if fresh else ags).stat().st_size != ORIG_SIZE:
        log('확인한 게임 버전(1.0.4)과 다릅니다. 설치는 계속합니다. 그대로인 문장은 한국어로, 바뀐 문장은 원문으로 나옵니다.')

    previous = rec['files'] if rec else {}
    staged = {}
    for rel, b in data.items():
        if rel == EXE:
            continue
        dest = game / Path(*PurePosixPath(rel).parts)
        cur = sha_file(dest) if dest.exists() else None
        if cur is not None and cur not in (sha(b), previous.get(rel)):
            raise ValueError('다른 패치 또는 수정된 파일과 충돌합니다: ' + rel)
        if cur != sha(b):
            staged[rel] = b
    obsolete = [r for r, h in previous.items() if r not in data and r != EXE and (game / r).is_file() and sha_file(game / r) == h]

    # acsetup.cfg — 처음 설치면 원본을 보관한다(없던 파일이면 없음을 기록)
    record_dir = safe(game, RECORD_DIR)
    cfg_backup = record_dir / 'acsetup.cfg.orig'
    cfg_existed = rec['cfg_existed'] if rec and 'cfg_existed' in rec else cfg.exists()
    base_cfg = clean_cfg(cfg_backup.read_bytes() if cfg_backup.exists() else (cfg.read_bytes() if cfg.exists() else b''))
    text = base_cfg.decode('latin-1')
    text = set_cfg(text, 'language', 'translation', 'Korean')
    # 버그 제보용 엔진 기록 — %USERPROFILE%/Saved Games/Adventure Game Studio/ags.log (실행마다 덮어씀, 3~4KB. 2026-10-22 확인)
    text = set_cfg(text, 'log', 'file', 'all:info')
    new_cfg = text.encode('latin-1')

    # 되돌리기용 사본(덮을 파일·지울 파일·cfg)을 먼저 만든다
    temp = Path(tempfile.mkdtemp(prefix='kathyrain-rollback-'))
    undo = {}
    renamed = False
    done = 0
    try:
        for rel in list(staged) + obsolete + [CFG, RECORD_DIR + '/acsetup.cfg.orig']:
            p = game / rel
            if p.exists():
                bk = temp / ('%d.bin' % len(undo)); shutil.copy2(p, bk); undo[rel] = bk
            else:
                undo[rel] = None
        if fresh:
            record_dir.mkdir(exist_ok=True)
            if cfg.exists() and not cfg_backup.exists():
                shutil.copy2(cfg, cfg_backup)
            ags_sha = sha_file(exe)
            os.replace(exe, ags)
            renamed = True
            log('원래 KathyRain.exe 를 KathyRain.ags 로 이름만 바꿨습니다.')
            atomic(exe, data[EXE])
        else:
            ags_sha = rec.get('ags_sha256') or sha_file(ags)
            if sha_file(exe) != engine_sha:
                undo[EXE] = temp / 'exe.bin'; shutil.copy2(exe, undo[EXE]); atomic(exe, data[EXE])
        if cfg_backup.exists() and cfg_backup.read_bytes() != base_cfg:
            atomic(cfg_backup, base_cfg)
        for rel, b in staged.items():
            atomic(safe(game, rel), b); done += 1
            if fail_after is not None and done >= fail_after:
                raise RuntimeError('시험용 실패')
        for rel in obsolete:
            safe(game, rel).unlink()
        atomic(cfg, new_cfg)
        files = {r: sha(b) for r, b in data.items()}
        record = {'version': man['version'], 'tr_round': man['tr_round'], 'files': files, 'ags_sha256': ags_sha,
                  'cfg_existed': cfg_existed, 'renamed': {EXE: AGS}}
        atomic(safe(game, RECORD), json.dumps(record, ensure_ascii=False, indent=1).encode('utf-8'))
        log('한글 파일 %d개를 넣었습니다(배포 %s).' % (len(staged) + (1 if fresh else 0), man['version']))
        if any(game.glob('agssave.*')):      # 원래 엔진은 게임 폴더에 저장한다. 새 엔진은 그 형식을 읽지 못하고 '저장된 게임/Kathy Rain' 을 쓴다
            log('한글패치 없이 하던 저장은 이어서 할 수 없습니다. 파일은 그대로 두었고, 한글패치를 제거하면 다시 보입니다.')
        return record
    except Exception:
        for rel, bk in undo.items():
            p = game / rel
            if bk is None:
                if p.exists() and rel != EXE:
                    p.unlink()
            else:
                shutil.copy2(bk, p)
        if renamed:
            if exe.exists():
                exe.unlink()
            os.replace(ags, exe)
            if cfg_backup.exists() and not rec:
                cfg_backup.unlink()
            if record_dir.exists() and not any(record_dir.iterdir()):
                record_dir.rmdir()
        raise
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def uninstall(game, log=lambda s: None):
    game = validate_game(game)
    rec = load_record(game)
    if not rec:
        raise ValueError('이 폴더에는 한글패치 설치 기록이 없습니다.')
    exe, ags, cfg = game / EXE, game / AGS, game / CFG
    preserved = []
    for rel, h in rec['files'].items():
        if rel == EXE:
            continue
        p = safe(game, rel)
        if p.is_file():
            if sha_file(p) == h:
                p.unlink()
            else:
                preserved.append(rel)
    lic = game / 'hangulpatch_licenses'
    if lic.is_dir() and not any(lic.iterdir()):
        lic.rmdir()
    # 실행 파일 되돌리기
    if is_original_exe(exe):
        if ags.exists():
            _restore_after_steam(game, rec, log)
    else:
        if exe.is_file() and sha_file(exe) == rec['files'].get(EXE):
            if not ags.exists():
                raise ValueError('KathyRain.ags 가 없어 원래 실행 파일을 되돌릴 수 없습니다. 스팀의 게임 파일 검사를 써 주세요.')
            exe.unlink()
            os.replace(ags, exe)
        elif exe.exists():
            preserved.append(EXE)
    # acsetup.cfg
    record_dir = safe(game, RECORD_DIR)
    bk = record_dir / 'acsetup.cfg.orig'
    if bk.exists():
        shutil.copy2(bk, cfg)
        original = clean_cfg(bk.read_bytes())
        if original != bk.read_bytes():
            atomic(cfg, original)
    elif not rec.get('cfg_existed', True) and cfg.exists():
        cfg.unlink()
    shutil.rmtree(record_dir, ignore_errors=True)
    log('한글패치를 제거했습니다.' + (' 바뀐 파일은 남겨 두었습니다: ' + ', '.join(preserved) if preserved else ''))
    return {'preserved_modified': preserved}

# Decky contract entry point. The engine above is shared with the Windows installer.
def deck_running():
    if os.name == 'nt':
        result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE, '/FO', 'CSV', '/NH'], capture_output=True, creationflags=0x08000000)
        return ('"' + EXE + '"').encode() in result.stdout
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            if any(a.replace(b'\\', b'/').rsplit(b'/', 1)[-1].lower() == b'kathyrain.exe' for a in path.read_bytes().split(b'\0')):
                return True
        except OSError:
            pass
    return False
running = deck_running


def deck_receipt(game, installed):
    files = []
    for rel, after in installed['files'].items():
        row = {'path': rel, 'before': None, 'after': after, 'on_change': 'keep'}
        if rel == EXE:
            row.update(before=installed['ags_sha256'], backup=AGS)
        files.append(row)
    backup = safe(game, RECORD_DIR + '/acsetup.cfg.orig')
    cfg = {'path': CFG, 'before': None, 'after': sha_file(game / CFG), 'on_change': 'keep'}
    cleanup = [RECORD, AGS]
    if installed['cfg_existed']:
        cfg.update(before=sha_file(backup), backup=RECORD_DIR + '/acsetup.cfg.orig', on_change='restore')
        cleanup.append(RECORD_DIR + '/acsetup.cfg.orig')
    files.append(cfg)
    return {'markers': [RECORD], 'files': files, 'cleanup': cleanup}


def deck_remove(game):
    rec = load_record(game)
    if not rec:
        return {'preserved_modified': []}
    # Refuse before changing any file. A failed removal must retain its receipt.
    for rel, expected in rec['files'].items():
        path = safe(game, rel)
        if path.exists() and sha_file(path) != expected and not (rel == EXE and is_original_exe(path)):
            raise ValueError('수정된 패치 파일을 보존했습니다. 원래 파일을 확인한 뒤 다시 제거해 주세요: ' + rel)
    if not is_original_exe(game / EXE):
        if not is_original_exe(game / AGS) or sha_file(game / AGS) != rec['ags_sha256']:
            raise ValueError('원본 게임 데이터가 달라 제거를 중지했습니다.')
    if rec['cfg_existed'] and not safe(game, RECORD_DIR + '/acsetup.cfg.orig').is_file():
        raise ValueError('게임 설정 원본 백업이 없어 제거를 중지했습니다.')
    result = uninstall(game)
    if result['preserved_modified']:
        raise ValueError('수정된 파일이 남아 있습니다: ' + ', '.join(result['preserved_modified']))
    return result


def deck_main():
    import argparse, sys
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ('status', 'install', 'uninstall'):
        modes.add_argument('--' + mode, action='store_true')
    parser.add_argument('--game', required=True)
    parser.add_argument('--steam-root')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--yes', action='store_true')
    args, _unknown = parser.parse_known_args()
    try:
        game = Path(args.game).resolve()
        if args.status:
            rec = load_record(game)
            blocked, code = '', ''
            if not (game / EXE).is_file():
                blocked, code = 'Windows판 캐시 레인이 필요합니다. Steam 호환성에서 Proton으로 전환해 주세요.', 'needs_proton'
            elif running():
                blocked = '게임을 종료한 뒤 설치·제거해 주세요.'
            result = {'ok': True, 'installed': bool(rec), 'version': rec.get('version', '') if rec else '', 'blocked': blocked, 'code': code, 'notes': []}
        elif args.install:
            if not args.yes:
                raise ValueError('--yes가 필요합니다.')
            here = Path(__file__).resolve().parent
            manifest = json.loads((here / 'manifest.json').read_text('utf8'))
            payload = here / 'payload.zip'
            if sha_file(payload) != manifest['payload_sha256']:
                raise ValueError('설치 묶음 해시가 다릅니다.')
            with zipfile.ZipFile(payload) as archive:
                inner = json.loads(archive.read('manifest.json'))
                if inner['version'] != manifest['version'] or inner['files'] != manifest['files']:
                    raise ValueError('설치 묶음의 버전 또는 파일 목록이 다릅니다.')
            print('@hps progress 10 설치 자료 확인', flush=True)
            rec = install(game, payload)
            result = {'ok': True, 'version': rec['version'], 'launch_line': '', 'notes': [], 'warnings': [], 'receipt': deck_receipt(game, rec)}
            print('@hps progress 100 설치 완료', flush=True)
        else:
            if not args.yes:
                raise ValueError('--yes가 필요합니다.')
            game = validate_game(game)
            deck_remove(game)
            result = {'ok': True, 'notes': [], 'warnings': []}
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')), flush=True)
        return 0
    except Exception as error:
        print(json.dumps({'ok': False, 'error': str(error), 'code': 'install_failed'}, ensure_ascii=False), flush=True)
        return 1


if __name__ == '__main__':
    import sys
    sys.exit(deck_main())
