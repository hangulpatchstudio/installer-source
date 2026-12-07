"""Welcome to Elderfield 한글패치 설치 엔진 (Claude Opus 5.5, 2026-11-19)
PC 설치 마법사(installer.py 가 import)와 스팀덱 스크립트(이 파일을 그대로 deck_install.py 로 복사)가 함께 쓴다. 표준 라이브러리만 쓴다.

방식 — 게임에 들어 있는 모드 로더(Virtual Mod Loader)를 그대로 쓴다. 게임 원본 파일은 하나도 바꾸지 않는다.
- 설치: 배포물 hps_payload.zip 의 모드 폴더를 <게임>/mods/HangulPatchStudio_Korean/ 에 넣는다(파일마다 SHA-256 대조).
  게임을 처음 켤 때 모드 로더가 js/plugins/ModLoader_Injector.js 에 모드 플러그인을 적어 넣고 스스로 한 번 다시 시작한다(게임 자체 동작).
  플러그인은 첫 실행에 설정 언어를 한국어로 맞추고, 원래 언어를 save/config.rmmzsave 에 hpsPrevLanguage 로 기억해 둔다.
- 제거: 주입 파일에서 우리 모드 블록만 걷어내고(다른 모드 블록은 그대로), 모드 폴더를 지우고, 설정 언어가 한국어면
  설치 전 언어로 되돌린다(직접 다른 언어로 바꿨으면 그대로 둔다). 세이브 파일은 건드리지 않는다.
- 설치 기록: <게임>/mods/.hps_korean_install.json (점으로 시작해 모드 로더가 읽지 않는다).

스팀덱 규약(deck/CONTRACT_DECK_SCRIPT.md):
    python3 deck_install.py --status|--install|--uninstall [--yes] --json --game <게임 폴더> [--steam-root <스팀>]
게임은 윈도우판뿐이라 덱에서는 Proton 으로 돈다. 모드는 자바스크립트라 실행 옵션이 필요 없다(launch_line 빈 문자열).
인터넷을 쓰지 않는다 — 같은 폴더의 hps_payload.zip 만 쓴다.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, subprocess, sys, uuid, zipfile, zlib

APPID = '3195440'
GAME_NAME = 'Welcome to Elderfield'
EXE = 'Game.exe'
MOD_DIR = 'HangulPatchStudio_Korean'
RECORD = 'mods/.hps_korean_install.json'
PAYLOAD = 'hps_payload.zip'
INJECTOR = 'js/plugins/ModLoader_Injector.js'
LOADER = 'js/plugins/VirtualModLoader.js'
CONFIG = 'save/config.rmmzsave'
HPS_KEYS = ('hpsKoApplied', 'hpsPrevLanguage', 'hpsPrevSteamChecked')
BLOCK = re.compile(r'\n// =+\n// MOD PLUGIN: ')          # 모드 로더가 플러그인마다 붙이는 머리줄


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_json(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def atomic_write(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_name(p.name + '.hps-tmp')
    with t.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(t, p)


def safe(root, rel):
    """root 안의 경로만 돌려준다(.. · 절대경로 · 드라이브 문자 거절)."""
    rel = str(rel).replace('\\', '/')
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or any(x in ('..', '', '.') or ':' in x for x in p.parts):
        raise ValueError('게임 폴더 밖의 경로입니다: ' + rel)
    base = Path(root).resolve()
    out = (base / Path(*p.parts)).resolve()
    if out == base or base not in out.parents:
        raise ValueError('게임 폴더 밖의 경로입니다: ' + rel)
    return out


def game_dir(path):
    g = Path(path).resolve() if str(path) else Path('')
    if not str(path) or not (g / EXE).is_file() or not (g / LOADER).is_file():
        raise LookupError(f'{EXE} 와 모드 로더(js/plugins/VirtualModLoader.js)가 있는 {GAME_NAME} 게임 폴더를 골라 주세요.')
    return g


def running(g=None):
    """게임(Game.exe)이 켜져 있나. 윈도우는 실행 파일 경로로 이 게임인지 가리고, 덱(리눅스)은 Proton 명령줄에서 찾는다."""
    if os.name == 'nt':
        try:
            r = subprocess.run(['powershell', '-NoProfile', '-Command',
                                "Get-CimInstance Win32_Process -Filter \"Name='Game.exe'\" | ForEach-Object { $_.ExecutablePath }"],
                               capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=0x08000000, timeout=60)
            paths = [l.strip() for l in r.stdout.splitlines() if l.strip()]
            if r.returncode == 0:
                if g is None:
                    return bool(paths)
                want = str((Path(g) / EXE).resolve()).lower()
                return any(p.lower() == want for p in paths)
        except Exception:
            pass
        try:   # PowerShell 이 안 되면 이름만으로(다른 RPG 쯔꾸르 게임이어도 '켜져 있음'으로 본다 — 안전한 쪽)
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Game.exe', '/FO', 'CSV', '/NH'], capture_output=True,
                                 creationflags=0x08000000, timeout=30).stdout
            return b'"Game.exe"' in out
        except Exception:
            return False
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            c = p.read_bytes()
        except OSError:
            continue
        if b'Welcome to Elderfield' in c and b'Game.exe' in c:
            return True
    return False


def read_record(g):
    p = Path(g) / RECORD
    try:
        return read_json(p) if p.is_file() else None
    except (OSError, ValueError):
        return None


def status(path):
    """{'installed', 'version', 'channel', 'why'} — 파일을 바꾸지 않는다."""
    g = game_dir(path)
    rec = read_record(g)
    mod = g / 'mods' / MOD_DIR
    if not rec:
        if (mod / 'mod.json').is_file():
            return {'installed': False, 'version': '', 'channel': '', 'why': '설치 기록 없이 한글패치 모드 폴더가 있습니다. 다시 설치하면 정리됩니다.'}
        return {'installed': False, 'version': '', 'channel': '', 'why': ''}
    bad = [rel for rel, h in rec['files'].items() if not (mod / rel).is_file() or sha(mod / rel) != h]
    return {'installed': not bad, 'version': rec.get('version', '') if not bad else '', 'channel': rec.get('channel', ''),
            'why': '' if not bad else f'한글패치 파일 {len(bad)}개가 없거나 바뀌었습니다. 다시 설치해 주세요.'}


def _rmtree(p):
    """지울 폴더를 먼저 점(.)으로 시작하는 이름으로 옮겨(모드 로더가 안 읽음) 지운다 — 도중에 끊겨도 반쯤 지운 모드가 켜지지 않는다."""
    p = Path(p)
    if not p.exists():
        return
    trash = p.with_name('.hps_trash_' + uuid.uuid4().hex[:8])
    os.replace(p, trash)
    shutil.rmtree(trash, ignore_errors=True)


def install(path, payload, log=print, progress=lambda a, b: None):
    g = game_dir(path)
    if running(g):
        raise RuntimeError('게임이 켜져 있습니다. 게임을 완전히 끄고 다시 해 주세요.')
    payload = Path(payload)
    if not payload.is_file():
        raise ValueError(f'{PAYLOAD} 가 없습니다. 내려받은 ZIP 을 모두 풀고, 설치 프로그램과 같은 폴더에 두세요.')
    mods = g / 'mods'
    mods.mkdir(exist_ok=True)
    tmp = mods / ('.hps_new_' + uuid.uuid4().hex[:8])
    try:
        with zipfile.ZipFile(payload) as z:
            m = json.loads(z.read('manifest.json'))
            files = m['files']
            log(f'한글패치 {m["version"]} ({m.get("stage", "")}) · 파일 {len(files)}개 확인 중')
            for i, (rel, h) in enumerate(files.items()):
                data = z.read(MOD_DIR + '/' + rel)
                if hashlib.sha256(data).hexdigest() != h:
                    raise ValueError('내려받은 한글패치 파일이 손상되었습니다: ' + rel + ' — 다시 내려받아 주세요.')
                atomic_write(safe(tmp, rel), data)
                progress(i + 1, len(files) + 3)
        n_img = sum(1 for r in files if r.startswith('img/') and not r.startswith('img/hps/') and r.endswith('_ko.png'))
        log(f'한글 번역 표·그림 {n_img}장·글꼴 4종 확인 완료')
        final = mods / MOD_DIR
        old = read_record(g)
        if final.exists():
            _rmtree(final)
            log('이전 한글패치 모드 폴더를 정리했습니다' + (f' ({old.get("version")})' if old else ''))
        os.replace(tmp, final)
        progress(len(files) + 1, len(files) + 3)
        bad = [rel for rel, h in files.items() if sha(final / rel) != h]
        if bad:
            raise ValueError(f'설치한 파일 검증에 실패했습니다({len(bad)}개). 다시 설치해 주세요.')
        rec = {'game': 'Welcome to Elderfield', 'appid': APPID, 'version': m['version'], 'channel': m.get('channel', ''),
               'tr_round': m.get('tr_round'), 'mod_dir': 'mods/' + MOD_DIR, 'files': files,
               'note': '한글패치스튜디오 설치 기록 — 제거할 때 이 기록으로 우리 모드만 지우고 설정 언어를 되돌립니다.'}
        atomic_write(g / RECORD, json.dumps(rec, ensure_ascii=False, indent=1).encode('utf-8'))
        progress(len(files) + 3, len(files) + 3)
        log('설치 완료. Steam 에서 평소처럼 게임을 실행하면 처음부터 한국어로 나옵니다.')
        log('(처음 켤 때 게임의 모드 로더가 한글패치를 등록하느라 화면이 한 번 다시 열립니다.)')
        return {'version': m['version'], 'files': len(files)}
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)


def strip_injector(g, log=print):
    """주입 파일에서 우리 모드 블록만 뺀다. 남은 모드가 없으면 원본(빈 주입 파일)과 같은 글이 된다. 돌려준 값 = 바꿨나."""
    p = Path(g) / INJECTOR
    if not p.is_file():
        return False
    text = p.read_text('utf-8').replace('\r\n', '\n')
    if ('MOD PLUGIN: ' + MOD_DIR + ' / ') not in text:
        return False
    tail = text.rfind('} else {\n')
    if tail < 0:
        raise ValueError('ModLoader_Injector.js 모양이 예상과 달라 손대지 않았습니다. Steam 파일 무결성 검사로 복원해 주세요.')
    body, rest = text[:tail], text[tail:]
    marks = [mt.start() for mt in BLOCK.finditer(body)]
    pre = body[:marks[0]]
    blocks = [body[a:b] for a, b in zip(marks, marks[1:] + [len(body)])]
    kept = [b for b in blocks if not BLOCK.sub('', b, count=1).startswith(MOD_DIR + ' / ')]
    atomic_write(p, (pre + ''.join(kept) + rest).encode('utf-8'))
    log('게임 모드 로더의 주입 파일에서 한글패치 플러그인을 뺐습니다' + (f' (다른 모드 {len(kept)}개는 그대로)' if kept else ''))
    return True


def _decode_config(raw_text):
    return json.loads(zlib.decompress(bytes(ord(c) for c in raw_text)).decode('utf-8'))


def _encode_config(cfg):
    js = json.dumps(cfg, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return zlib.compress(js, 1).decode('latin-1').encode('utf-8')   # 게임과 같은 꼴: pako(level 1) 이진 문자열을 UTF-8 로 쓴 것


def restore_language(g, log=print):
    """설정 파일(save/config.rmmzsave)의 언어를 설치 전으로. {'changed', 'restored', 'reason', 'language'}"""
    p = Path(g) / CONFIG
    if not p.is_file():
        return {'changed': False, 'restored': False, 'reason': '설정 파일 없음(게임을 켜지 않음)'}
    try:
        cfg = _decode_config(p.read_bytes().decode('utf-8'))   # read_text 는 압축 데이터 속 줄바꿈 바이트를 바꿔 깨뜨린다
    except Exception as e:
        return {'changed': False, 'restored': False, 'reason': '설정 파일을 읽지 못함', 'error': str(e)}
    if not any(k in cfg for k in HPS_KEYS):
        return {'changed': False, 'restored': False, 'reason': '한글패치가 언어를 바꾼 기록 없음'}
    out = {'changed': True, 'restored': False}
    if cfg.get('language') == 'ko':
        prev = cfg.get('hpsPrevLanguage') or 'en'
        cfg['language'] = prev if prev != 'ko' else 'en'
        if cfg.get('hpsPrevSteamChecked') is not None:
            cfg['steamLanguageChecked'] = bool(cfg['hpsPrevSteamChecked'])
        out.update(restored=True, language=cfg['language'])
        log(f'게임 언어 설정을 설치 전({cfg["language"]})으로 되돌렸습니다')
    else:
        out.update(reason='설치 뒤 언어를 직접 바꿔 그대로 둠', language=cfg.get('language'))
    for k in HPS_KEYS:
        cfg.pop(k, None)
    data = _encode_config(cfg)
    if _decode_config(data.decode('utf-8')) != cfg:
        raise ValueError('설정 파일을 다시 쓰기 전 검증에 실패했습니다.')
    atomic_write(p, data)
    return out


def uninstall(path, log=print, progress=lambda a, b: None):
    g = game_dir(path)
    if running(g):
        raise RuntimeError('게임이 켜져 있습니다. 게임을 완전히 끄고 다시 해 주세요.')
    rec = read_record(g)
    mod = g / 'mods' / MOD_DIR
    removed = 0
    progress(1, 4)
    if strip_injector(g, log):
        removed += 1
    progress(2, 4)
    if mod.exists():
        n = sum(1 for x in mod.rglob('*') if x.is_file())
        _rmtree(mod)
        if mod.exists():
            raise ValueError('한글패치 모드 폴더를 지우지 못했습니다: mods/' + MOD_DIR)
        removed += n
        log(f'한글패치 모드 폴더를 지웠습니다 (파일 {n}개)')
    progress(3, 4)
    lang = restore_language(g, log)
    if (g / RECORD).is_file():
        (g / RECORD).unlink()
        removed += 1
    for t in (g / 'mods').glob('.hps_*'):        # 끊긴 설치·제거가 남긴 임시 폴더(설치 기록 파일은 위에서 지웠다)
        if t.is_dir():
            shutil.rmtree(t, ignore_errors=True)
    progress(4, 4)
    log('한글패치를 지웠습니다. 게임 원본 파일은 그대로입니다.' if (removed or rec) else '이미 한글패치가 없는 상태입니다.')
    return {'removed': removed, 'language': lang}


# ---------------- 스팀덱 규약 (deck/CONTRACT_DECK_SCRIPT.md) ----------------
def deck_main(argv):
    try:   # 플러그인은 표준출력을 UTF-8 로 읽는다
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass

    def opt(n):
        return argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else ''

    def emit(v, code=0):
        print(json.dumps(v, ensure_ascii=False), flush=True)
        return code or (0 if v.get('ok') else 1)

    here = Path(__file__).resolve().parent
    gpath = opt('--game')
    try:
        if '--install' in argv:
            g = game_dir(gpath)
            install(g, here / PAYLOAD, log=lambda s: print(s, flush=True),
                    progress=lambda a, b: print('@hps progress %d 한글 번역·그림·글꼴 넣는 중' % min(99, 100 * a // max(1, b)), flush=True))
            rec = read_record(g)
            files = [{'path': f'mods/{MOD_DIR}/{rel}', 'before': None, 'after': h, 'on_change': 'stop'} for rel, h in rec['files'].items()]
            return emit({'ok': True, 'launch_line': '',
                         'notes': ['Steam 에서 평소처럼 실행하면 처음부터 한국어로 나옵니다.',
                                   '처음 켤 때 게임의 모드 로더가 한글패치를 등록하느라 화면이 한 번 다시 열립니다.',
                                   '한글패치를 지우면 게임 언어가 설치 전으로 돌아갑니다.'],
                         'warnings': [],
                         'receipt': {'markers': [f'mods/{MOD_DIR}/mod.json'], 'files': files, 'cleanup': [RECORD]}})
        if '--uninstall' in argv:
            g = game_dir(gpath)
            r = uninstall(g, log=lambda s: print(s, flush=True))
            lang = r['language']
            notes = ['게임 언어 설정을 한글패치 설치 전으로 되돌렸습니다.'] if lang.get('restored') else []
            return emit({'ok': True, 'removed': r['removed'], 'notes': notes, 'warnings': []})
        # --status
        try:
            g = game_dir(gpath)
        except LookupError as e:
            return emit({'ok': True, 'installed': False, 'version': '', 'blocked': str(e), 'code': '', 'notes': []})
        st = status(g)
        blocked = '게임을 완전히 종료해 주세요.' if running(g) else ''
        return emit({'ok': True, 'installed': st['installed'], 'version': st['version'], 'blocked': blocked, 'code': '',
                     'notes': [st['why']] if st['why'] else []})
    except LookupError as e:
        return emit({'ok': False, 'error': str(e), 'code': ''}, 3)
    except RuntimeError as e:
        return emit({'ok': False, 'error': str(e), 'code': ''}, 2)
    except Exception as e:
        return emit({'ok': False, 'error': str(e), 'code': ''}, 1)


if __name__ == '__main__':
    sys.exit(deck_main(sys.argv[1:]))
