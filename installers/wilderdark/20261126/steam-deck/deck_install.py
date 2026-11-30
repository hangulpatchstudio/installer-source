"""Wilderdark 한글패치 설치 엔진 — 표준 라이브러리만. 윈도우 설치 마법사와 스팀덱 스크립트가 같이 쓴다.
(Claude Opus 5.5, 2026-11-12)

- replace : 원본을 .hps-wilderdark/original/<경로 해시> 에 백업하고 바꾼다(경로 길이 한도를 피하려고 짧은 이름). 원본 해시가 맞을 때만(optional 이면 안 맞으면 건너뜀).
            내용은 전체(full) 또는 원본 위 바이트 고침(delta, HPSDELTA1).
- add     : 새 파일. 같은 자리에 남의 파일이 있으면 멈춘다.
- locmeta : 지금 있는 Game.locmeta 의 언어 목록에 'ko' 만 더한다(게임 업데이트로 목록이 바뀌어도 맞게).
- ini     : 지금 있는 DefaultEngine.ini 끝에 [Internationalization] Culture=ko 를 붙인다.
- 사용자 설정: GameUserSettings.ini 에 사용자가 고른 언어(Culture=)가 있으면 ko 로 바꾸고 원래 값을 기록 → 제거 때 되돌림.
설치는 트랜잭션(중간에 실패하면 원본으로 되돌림), 제거는 원본 복원 + 우리 파일만 해시로 확인해 지움. 저장 데이터는 건드리지 않는다.
"""
import hashlib, json, os, shutil, struct, subprocess, tempfile, zipfile
from pathlib import Path, PurePosixPath

GAME = 'Wilderdark'
STATE = '.hps-wilderdark'
RECORD = STATE + '/installed.json'
EXES = ('prehistoricpress-win64-shipping.exe', 'prehistoricpress.exe')
LOCMETA = 'PrehistoricPress/Content/Localization/Game/Game.locmeta'
INI = 'PrehistoricPress/Config/DefaultEngine.ini'
INI_BLOCK = '\r\n; HangulPatchStudio Korean patch\r\n[Internationalization]\r\nCulture=ko\r\n'
DWM = 'PrehistoricPress/Binaries/Win64/dwmapi.dll'
UE4SS = 'PrehistoricPress/Binaries/Win64/ue4ss/'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def bk(rel):
    """원본 백업 자리 — 경로 길이 한도(윈도 260자)를 넘지 않게 원래 경로 대신 짧은 이름을 쓴다."""
    return STATE + '/original/' + hashlib.sha256(rel.encode('utf-8')).hexdigest()[:24]


def stg(rel):
    return STATE + '/stage/' + hashlib.sha256(rel.encode('utf-8')).hexdigest()[:24]


def filehash(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for d in iter(lambda: f.read(4 << 20), b''):
            h.update(d)
    return h.hexdigest()


def safe(root, rel):
    pp = PurePosixPath(rel)
    if pp.is_absolute() or not pp.parts or '..' in pp.parts or any(c in rel for c in '\\:') or any(ord(c) < 32 for c in rel):
        raise ValueError('잘못된 파일 경로: ' + rel)
    p = root.joinpath(*pp.parts).resolve()
    if p == root or not p.is_relative_to(root):
        raise ValueError('게임 폴더 밖 경로: ' + rel)
    return p


def allowed(rel):
    return (rel.startswith('PrehistoricPress/Content/') or rel == INI or rel == DWM or rel.startswith(UE4SS)
            or rel.startswith('_HPS_Wilderdark/'))


def running():
    if os.name == 'nt':
        r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, creationflags=0x08000000)
        return any(x.lower().split(b',')[0].strip(b'"').decode('latin1') in EXES for x in r.stdout.splitlines() if x)
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            c = p.read_bytes().lower()
        except OSError:
            continue
        if b'prehistoricpress-win64-shipping.exe' in c:
            return True
    return False


def game_root(value, check_running=True):
    root = Path(value).resolve()
    if not (root / 'PrehistoricPress.exe').is_file() or not (root / LOCMETA).is_file():
        raise ValueError('Wilderdark 설치 폴더(PrehistoricPress.exe 가 있는 폴더)를 선택해 주세요.')
    if check_running and running():
        raise ValueError('Wilderdark 를 완전히 종료한 뒤 다시 시도해 주세요.')
    return root


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.hps-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def copy_atomic(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.hps-', dir=dst.parent)
    os.close(fd)
    try:
        shutil.copyfile(src, name)
        os.replace(name, dst)
    finally:
        Path(name).unlink(missing_ok=True)


def writejson(path, data):
    atomic(path, json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8'))


def clean_tree(root, rel):
    if not rel.startswith(STATE + '/'):
        raise ValueError('정리 범위 오류')
    p = safe(root, rel)
    if p.exists():
        shutil.rmtree(p)


# ---------- 변환 ----------
def apply_delta(src, patch):
    if patch[:9] != b'HPSDELTA1':
        raise ValueError('변경 데이터 형식 오류')
    size, count = struct.unpack_from('<QI', patch, 9)
    p = 21
    out = bytearray(src)
    if len(out) != size:
        raise ValueError('변경 데이터 크기 오류')
    last = 0
    for _ in range(count):
        off, n = struct.unpack_from('<QI', patch, p)
        p += 12
        if off < last or off + n > size or p + n > len(patch):
            raise ValueError('변경 데이터 범위 오류')
        out[off:off + n] = patch[p:p + n]
        p += n
        last = off + n
    if p != len(patch):
        raise ValueError('변경 데이터 여분 오류')
    return bytes(out)


def locmeta_add_ko(b):
    def rd(p):
        n = struct.unpack_from('<i', b, p)[0]
        if not 0 < n < 64:
            raise ValueError('언어 목록 파일 형식 오류')
        return b[p + 4:p + 4 + n - 1].decode('ascii'), p + 4 + n
    p = 17
    _, p = rd(p)
    _, p = rd(p)
    cnt = struct.unpack_from('<i', b, p)[0]
    q = p + 4
    cultures = []
    for _ in range(cnt):
        c, q = rd(q)
        cultures.append(c)
    if q != len(b):
        raise ValueError('언어 목록 파일 끝 오류')
    if 'ko' in cultures:
        return b
    new = cultures + ['ko']
    return b[:p] + struct.pack('<i', len(new)) + b''.join(struct.pack('<i', len(c) + 1) + c.encode() + b'\0' for c in new)


def ini_add(b):
    t = b.decode('utf-8-sig' if b[:3] == b'\xef\xbb\xbf' else 'utf-8')
    low = t.lower()
    if '[internationalization]' in low:
        # 이미 그 절이 있으면(게임이 넣은 경우) Culture 줄만 맞춘다
        lines = t.split('\n')
        out, sec, done = [], False, False
        for ln in lines:
            s = ln.strip()
            if s.startswith('['):
                if sec and not done:
                    out.append('Culture=ko\r')
                    done = True
                sec = s.lower() == '[internationalization]'
            elif sec and s.lower().startswith('culture='):
                ln = 'Culture=ko' + ('\r' if ln.endswith('\r') else '')
                done = True
            out.append(ln)
        if sec and not done:
            out.append('Culture=ko\r')
        t = '\n'.join(out)
    else:
        t = t.rstrip('\r\n') + INI_BLOCK
    return (b'\xef\xbb\xbf' if b[:3] == b'\xef\xbb\xbf' else b'') + t.encode('utf-8')


# ---------- 사용자 설정(언어) ----------
STEAM_ROOT = None  # 덱 스크립트가 --steam-root 를 받으면 채운다
PFX_GUS = 'compatdata/2735850/pfx/drive_c/users/steamuser/AppData/Local/PrehistoricPress/Saved/Config/Windows/GameUserSettings.ini'


def user_config_paths(root):
    out = []
    la = os.environ.get('LOCALAPPDATA')
    if os.name == 'nt' and la:
        out.append(Path(la) / 'PrehistoricPress/Saved/Config/Windows/GameUserSettings.ini')
    else:
        # 스팀덱/리눅스: Proton 프리픽스(compatdata). 보통 게임과 같은 라이브러리에 있고,
        # 아니면 스팀 기본 라이브러리(--steam-root)에 있다. 있는 것을 쓰고, 둘 다 없으면 같은 라이브러리 자리(아직 게임을 안 켰음).
        cands = [root.parent.parent / PFX_GUS]  # .../steamapps/common/Wilderdark → .../steamapps
        for s in (STEAM_ROOT, os.environ.get('HOME') and Path(os.environ['HOME']) / '.local/share/Steam'):
            if s:
                cands.append(Path(s) / 'steamapps' / PFX_GUS)
        seen, found = set(), []
        for c in cands:
            k = str(c)
            if k in seen:
                continue
            seen.add(k)
            if c.parent.parent.parent.parent.exists():  # .../AppData/Local/PrehistoricPress 가 있으면(게임을 켠 적 있는) 그 프리픽스
                found.append(c)
        out.extend(found or cands[:1])
    return out


LANG_KEY = b'\x0a\x00\x00\x00Languages\x00'


def save_paths(root):
    """게임 옵션 저장(Accessibility.sav)의 언어 번호. 설정 화면이 열릴 때 이 번호로 언어를 다시 고른다."""
    return [p.parent.parent.parent / 'SaveGames/Accessibility.sav' for p in user_config_paths(root)]


def read_lang_index(p):
    try:
        b = p.read_bytes()
    except OSError:
        return None, None
    if b.count(LANG_KEY) != 1 or b'IntFields' not in b:
        return None, None
    i = b.find(LANG_KEY) + len(LANG_KEY)
    v = struct.unpack_from('<i', b, i)[0]
    return (v, (b, i)) if 0 <= v < 64 else (None, None)


def set_lang_index(p, ctx, value):
    b, i = ctx
    atomic(p, b[:i] + struct.pack('<i', value) + b[i + 4:])


def read_culture(p):
    try:
        raw = p.read_bytes()
        t = raw.decode('utf-8')  # 줄바꿈(\r\n)·BOM 을 그대로 둔다 — 되돌릴 때 바이트가 같아야 한다
    except (OSError, UnicodeDecodeError):
        return None, None
    sec = False
    for ln in t.split('\n'):
        s = ln.strip().lstrip('﻿')
        if s.startswith('['):
            sec = s.lower() == '[internationalization]'
        elif sec and s.lower().startswith('culture='):
            return s.split('=', 1)[1].strip(), t
    return None, t


def set_culture(p, t, value):
    out, sec = [], False
    for ln in t.split('\n'):
        s = ln.strip().lstrip('﻿')
        if s.startswith('['):
            sec = s.lower() == '[internationalization]'
        elif sec and s.lower().startswith('culture='):
            k = ln.index('=') + 1
            end = len(ln.rstrip('\r'))
            ln = ln[:k] + value + ln[end:]  # 값만 바꾸고 줄 끝 문자는 그대로
        out.append(ln)
    atomic(p, '\n'.join(out).encode('utf-8'))  # BOM 은 문자열 안(﻿)에 그대로 있다


# ---------- 기록 ----------
def read_record(root):
    p = safe(root, RECORD)
    if not p.exists():
        return None
    r = json.loads(p.read_text('utf-8'))
    if r.get('game') != GAME or not isinstance(r.get('files'), list):
        raise ValueError('설치 기록 오류')
    for row in r['files']:
        safe(root, row['path'])
        if not allowed(row['path']):
            raise ValueError('설치 기록 경로 오류')
        if row.get('backup') and row['backup'] != bk(row['path']):
            raise ValueError('백업 기록 오류')
    return r


def status(value):
    root = game_root(value, False)
    r = read_record(root)
    return dict(ok=True, installed=bool(r), version=r['version'] if r else '', tr_round=r.get('tr_round') if r else None,
                blocked='', code='', notes=[])


def recover(root, log):
    tp = safe(root, STATE + '/transaction.json')
    if not tp.exists():
        return
    tx = json.loads(tp.read_text('utf-8'))
    if safe(root, RECORD).exists():
        tp.unlink()
        clean_tree(root, STATE + '/stage')
        return
    for row in reversed(tx['files']):
        dest = safe(root, row['path'])
        now = filehash(dest) if dest.exists() else None
        if row['before'] is None:
            if now == row['after']:
                dest.unlink()
            continue
        back = safe(root, bk(row['path']))
        if filehash(back) != row['before']:
            raise ValueError('복구 백업 손상: ' + row['path'])
        if now != row['before']:
            copy_atomic(back, dest)
    tp.unlink()
    clean_tree(root, STATE + '/stage')
    clean_tree(root, STATE + '/original')
    st = safe(root, STATE)
    if st.is_dir() and not any(st.iterdir()):
        st.rmdir()
    log('중단된 설치를 원본으로 되돌렸습니다.')


def install(value, payload, log=lambda s: None, fail_after=None):
    root = game_root(value)
    recover(root, log)
    old = read_record(root)
    with zipfile.ZipFile(payload) as z:
        man_raw = z.read('manifest.json')
        man = json.loads(man_raw)
    man_sha = digest(man_raw)
    if old:
        if old.get('manifest_sha256') == man_sha and all(safe(root, x['path']).is_file() and filehash(safe(root, x['path'])) == x['after'] for x in old['files']):
            log('같은 버전이 이미 정상 설치되어 있습니다.')
            return old
        log('이전에 설치한 한글패치(%s)를 먼저 제거합니다.' % old['version'])
        uninstall(value, log)
    state = safe(root, STATE)
    state.mkdir(exist_ok=True)
    rows, skipped, journal, committed = [], [], [], False
    try:
        with zipfile.ZipFile(payload) as z:
            names = z.namelist()
            if man.get('game') != GAME or len(names) != len(set(names)):
                raise ValueError('배포물 정보 오류')
            if set(names) != {'manifest.json', *(x['data'] for x in man['files'] if x.get('data')),
                              *(x['fallback']['data'] for x in man['files'] if x.get('fallback'))}:
                raise ValueError('배포물 목록 오류')
            if safe(root, DWM).exists() or safe(root, UE4SS + 'UE4SS.dll').exists():
                raise ValueError('이미 다른 UE4SS(dwmapi.dll)가 설치되어 있어 멈췄습니다. 다른 모드를 먼저 정리해 주세요.')
            need = 256 << 20
            seen = set()
            for row in man['files']:
                rel = row['path']
                if not allowed(rel) or rel in seen:
                    raise ValueError('배포 경로 오류: ' + rel)
                seen.add(rel)
                dest = safe(root, rel)
                cur = filehash(dest) if dest.is_file() else None
                mode = row['mode']
                if mode == 'add':
                    if cur is not None and cur != row['sha256']:
                        raise ValueError('같은 자리에 다른 파일이 있어 멈췄습니다: ' + rel)
                    data = z.read(row['data'])
                    if digest(data) != row['sha256']:
                        raise ValueError('설치 자료 손상: ' + rel)
                    rows.append(dict(path=rel, before=None, after=row['sha256'], data=data, fallback=row.get('fallback')))
                elif mode == 'replace':
                    if cur != row['source_sha256']:
                        if row.get('optional'):
                            skipped.append(rel)
                            for dep in row.get('group', []):
                                skipped.append(dep)
                            continue
                        raise ValueError('지원하는 원본과 다른 파일입니다(게임이 업데이트되었을 수 있습니다): ' + rel)
                    raw = z.read(row['data'])
                    if digest(raw) != row['data_sha256']:
                        raise ValueError('설치 자료 손상: ' + rel)
                    data = apply_delta(dest.read_bytes(), raw) if row['kind'] == 'delta' else raw
                    if digest(data) != row['sha256']:
                        raise ValueError('설치 결과 해시 오류: ' + rel)
                    rows.append(dict(path=rel, before=cur, after=row['sha256'], data=data))
                    need += dest.stat().st_size + len(data)
                elif mode in ('locmeta', 'ini'):
                    if cur is None:
                        raise ValueError('원본 파일이 없습니다: ' + rel)
                    src = dest.read_bytes()
                    data = locmeta_add_ko(src) if mode == 'locmeta' else ini_add(src)
                    rows.append(dict(path=rel, before=cur, after=digest(data), data=data))
                else:
                    raise ValueError('알 수 없는 방식: ' + mode)
            # 묶음(그룹) 중 하나라도 건너뛰면 묶음 전체를 뺀다(예: MI_Battery ↔ battery_dirt_HgtKor)
            if skipped:
                rows = [r for r in rows if r['path'] not in skipped]
            # 짝 파일을 건너뛰면 대신 까는 판(예: 화자 색 스타일 표를 건너뛰면 화자 태그 없는 한국어 표 — 태그 글자가 드러나지 않게)
            for r in rows:
                fb = r.pop('fallback', None)
                if fb and any(p in skipped for p in fb['when_skipped']):
                    data = z.read(fb['data'])
                    if digest(data) != fb['sha256']:
                        raise ValueError('설치 자료 손상: ' + fb['data'])
                    r['data'], r['after'] = data, fb['sha256']
                    log('짝 파일이 게임 업데이트로 달라져 %s 은(는) 대신 판으로 설치합니다.' % PurePosixPath(r['path']).name)
            if shutil.disk_usage(root).free < need:
                raise ValueError('백업과 설치에 필요한 여유 공간이 부족합니다.')
        for i, row in enumerate(rows):
            if row['before'] is not None:
                back = safe(root, bk(row['path']))
                if not back.exists() or filehash(back) != row['before']:
                    copy_atomic(safe(root, row['path']), back)
                if filehash(back) != row['before']:
                    raise ValueError('백업 확인 실패: ' + row['path'])
            atomic(safe(root, stg(row['path'])), row['data'])
            row['data'] = None
            log('준비 %d/%d: %s' % (i + 1, len(rows), PurePosixPath(row['path']).name))
        for i, row in enumerate(rows):
            journal.append(dict(path=row['path'], before=row['before'], after=row['after']))
            writejson(safe(root, STATE + '/transaction.json'), dict(files=journal))
            dest = safe(root, row['path'])
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(safe(root, stg(row['path'])), dest)
            if fail_after is not None and i + 1 >= fail_after:
                raise OSError('시험용 강제 실패')
        for row in rows:
            if filehash(safe(root, row['path'])) != row['after']:
                raise ValueError('설치 후 확인 실패: ' + row['path'])
        uc = []
        for p in user_config_paths(root):
            cul, text = read_culture(p)
            if cul is not None and cul.lower() != 'ko':
                set_culture(p, text, 'ko')
                uc.append(dict(path=str(p), before=cul))
                log('게임 언어 설정을 한국어로 바꿨습니다(제거하면 %s 로 되돌립니다).' % cul)
        for p in save_paths(root):
            v, ctx = read_lang_index(p)
            if v is not None and v != 0:
                set_lang_index(p, ctx, 0)
                uc.append(dict(path=str(p), kind='lang_index', before=v))
                log('설정의 언어 선택을 한국어 칸으로 바꿨습니다(제거하면 원래 칸으로 되돌립니다).')
        receipt = dict(game=GAME, version=man['version'], tr_round=man['tr_round'], manifest_sha256=man_sha, files=[
            dict(path=r['path'], before=r['before'], after=r['after'],
                 backup=bk(r['path']) if r['before'] is not None else None, on_change='keep') for r in rows],
            skipped=skipped, user_config=uc)
        writejson(safe(root, RECORD), receipt)
        committed = True
        safe(root, STATE + '/transaction.json').unlink(missing_ok=True)
        clean_tree(root, STATE + '/stage')
        if skipped:
            log('게임이 업데이트되어 맞지 않는 파일 %d개는 원본을 그대로 두었습니다.' % len(skipped))
        log('설치 완료 — %s · %s' % (man['version'], man.get('summary', '')))
        return receipt
    except BaseException:
        if not committed:
            recover(root, log)
        raise
    finally:
        if not safe(root, STATE + '/transaction.json').exists():
            clean_tree(root, STATE + '/stage')


def uninstall(value, log=lambda s: None):
    root = game_root(value)
    recover(root, log)
    r = read_record(root)
    if not r:
        raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    warnings = []
    for row in r['files']:
        if row['before'] is not None:
            back = safe(root, row['backup'])
            if not back.is_file() or filehash(back) != row['before']:
                raise ValueError('원본 백업이 손상되었습니다: ' + row['path'])
    for row in r['files']:
        dest = safe(root, row['path'])
        cur = filehash(dest) if dest.is_file() else None
        if row['before'] is None:
            if cur == row['after']:
                dest.unlink()
            elif cur is not None:
                warnings.append('바뀐 파일이라 남겨 두었습니다: ' + row['path'])
            continue
        if cur == row['after']:
            copy_atomic(safe(root, row['backup']), dest)
            if filehash(dest) != row['before']:
                raise ValueError('원본 복원 확인 실패: ' + row['path'])
        elif cur != row['before']:
            warnings.append('게임 업데이트로 바뀐 파일이라 그대로 두었습니다: ' + row['path'])
    for u in r.get('user_config', []):
        p = Path(u['path'])
        if u.get('kind') == 'lang_index':
            v, ctx = read_lang_index(p)
            if v == 0:
                set_lang_index(p, ctx, u['before'])
                log('설정의 언어 선택을 원래 칸으로 되돌렸습니다.')
            continue
        cul, text = read_culture(p)
        if cul is not None and cul.lower() == 'ko':
            set_culture(p, text, u['before'])
            log('게임 언어 설정을 %s 로 되돌렸습니다.' % u['before'])
    # UE4SS 가 실행 중에 만든 기록 파일(우리 로더가 만든 것)
    for rel in (UE4SS + 'UE4SS.log',):
        p = safe(root, rel)
        if p.is_file() and not safe(root, DWM).exists():
            p.unlink()
    # 빈 폴더 정리(우리가 만든 곳만)
    for rel in ('PrehistoricPress/Binaries/Win64/ue4ss/Mods/HPSKorean/Scripts', 'PrehistoricPress/Binaries/Win64/ue4ss/Mods/HPSKorean',
                'PrehistoricPress/Binaries/Win64/ue4ss/Mods', 'PrehistoricPress/Binaries/Win64/ue4ss',
                'PrehistoricPress/Content/Localization/Game/ko', '_HPS_Wilderdark/licenses', '_HPS_Wilderdark'):
        d = safe(root, rel)
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    safe(root, RECORD).unlink()
    clean_tree(root, STATE + '/original')
    st = safe(root, STATE)
    if st.is_dir() and not any(st.iterdir()):
        st.rmdir()
    for w in warnings:
        log(w)
    log('제거 완료 — 게임 원본을 되돌렸습니다. 저장 데이터는 건드리지 않았습니다.')
    return dict(ok=True, removed=len(r['files']), warnings=warnings)



# ---------- 스팀덱 설치 규약(deck/CONTRACT_DECK_SCRIPT.md) 진입점 ----------
import argparse as _argparse
import sys as _sys

_HERE = Path(__file__).resolve().parent
LAUNCH_LINE = 'WINEDLLOVERRIDES="dwmapi=n,b" %command%'


def _main():
    p = _argparse.ArgumentParser()
    p.add_argument('--game', required=True)
    p.add_argument('--steam-root')
    p.add_argument('--status', action='store_true')
    p.add_argument('--install', action='store_true')
    p.add_argument('--uninstall', action='store_true')
    p.add_argument('--yes', action='store_true')
    p.add_argument('--json', action='store_true')
    a, _ = p.parse_known_args()
    global STEAM_ROOT
    if a.steam_root:
        STEAM_ROOT = a.steam_root
    logs = []
    log = lambda s: (logs.append(s), print(s, flush=True))
    try:
        if a.status:
            ans = status(a.game)
        elif a.install:
            if not a.yes:
                raise ValueError('--yes required')
            r = install(a.game, _HERE / 'payload.zip', log)
            ans = dict(ok=True, launch_line=LAUNCH_LINE, version=r['version'],
                       notes=['게임을 처음 켜면 바로 한국어로 나옵니다.'] + (['게임 업데이트로 맞지 않는 그림 %d개는 원본을 두었습니다.' % len(r['skipped'])] if r.get('skipped') else []),
                       receipt=dict(markers=[RECORD], files=[dict(path=x['path'], after=x['after'], on_change='keep') for x in r['files']], cleanup=[RECORD]))
        elif a.uninstall:
            if not a.yes:
                raise ValueError('--yes required')
            r = uninstall(a.game, log)
            ans = dict(ok=True, warnings=r['warnings'])
        else:
            raise ValueError('status/install/uninstall required')
    except Exception as ex:
        ans = dict(ok=False, code='install_error', error=str(ex), blocked=str(ex))
    print(json.dumps(ans, ensure_ascii=False))
    return 0 if ans['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(_main())
