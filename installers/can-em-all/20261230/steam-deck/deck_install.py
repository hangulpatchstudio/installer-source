"""Can 'Em All(몽땅 캔으로) 한글패치 설치 엔진 (Claude Opus 5.5, 2026-11-11) — PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다.
본보기: tools/escapeacademy2/release_build/engine.py(20261111_02, 작업 규칙 23 게임 업데이트 자동 대응 구성).

게임 원본 파일은 하나도 바꾸지 않는다. BepInEx 6 IL2CPP 외부 런타임 + 우리 플러그인 폴더만 넣고, 넣은 파일을 해시로 기록해
제거 때 우리 것만 지운다. BepInEx 가 직접 만든 interop(assembly-hash.txt 포함)과 unity-libs 를 함께 싣고 UpdateInteropAssemblies=true 로 둔다
— 평소에는 해시가 맞아 바로 켜지고, 게임이 업데이트돼 GameAssembly 가 바뀌면 BepInEx 가 첫 실행 때 interop 을 저절로 다시 만든다.
⚠ 게임 실행 파일 이름에 ' 가 있어 tasklist /FI "IMAGENAME eq …" 는 '잘못된 쿼리'를 낸다 → 거르개 없이 받아 찾는다.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, subprocess, uuid, zipfile
VERSION = '20261230'  # 2차 개선판(게임 0.1.2 · 빌드 27771751). 명판 그림 문구 '2차 개선판 · 20261230' 과 맞아야 한다
APPID = '5133900'
EXE = "Can 'Em All.exe"
GAME_NAME = "Can 'Em All"
PLUGIN = 'BepInEx/plugins/SummerSpring.CanEmAll.Korean/'
PLUGIN_DLL = PLUGIN + 'SummerSpring.CanEmAll.Korean.dll'
STATE = '.canemall-korean'
RECORD = 'installed.json'
# 플러그인이 설치 뒤 첫 실행에 게임 언어를 한국어로 맞추며 남기는 기록 {prev, set, changed, settings} — 제거 때 설정 언어를 되돌린다(작업 규칙 17).
LANG_RECORD = 'language.json'
LOG_NAME = 'CanEmAll_HangulPatch_log.txt'
# BepInEx 가 설정에 따라 다시 만들거나 내려받는 자리 — 기록과 해시가 달라져도 우리 것으로 본다.
GENERATED = ('BepInEx/interop/', 'BepInEx/unity-libs/')
# 우리가 넣은 BepInEx 가 실행 중에 쓰는 것(다른 모드가 BepInEx 를 같이 쓰지 않을 때 제거와 함께 지운다).
RUNTIME_LEFTOVERS = ('BepInEx/cache/', 'BepInEx/LogOutput.log', 'BepInEx/ErrorLog.log', 'BepInEx/config/BepInEx.cfg.')
CFG = 'BepInEx/config/BepInEx.cfg'
FIRST_RUN_NOTE = '게임이 업데이트된 뒤 처음 실행할 때는 한글패치가 새 게임 버전에 맞춰 준비하느라 게임 창이 늦게 뜹니다. 끄지 말고 기다려 주세요.'


def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def write(p, v):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(p.suffix + '.tmp')
    t.write_text(json.dumps(v, ensure_ascii=False, indent=1), 'utf8'); os.replace(t, p)


def running():
    if os.name == 'nt':
        try:
            out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True,
                                 creationflags=0x08000000, timeout=30).stdout
        except Exception:
            return False
        return ('"' + EXE + '"').encode() in out
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            if EXE.encode() in p.read_bytes():
                return True
        except OSError:
            pass
    return False


def safe(root, rel):
    rel = str(rel).replace('\\', '/'); p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or any(x in ('..', '') or ':' in x for x in p.parts):
        raise ValueError('Unsafe relative path')
    out = (Path(root) / Path(*p.parts)).resolve(); base = Path(root).resolve()
    if not out.is_relative_to(base) or out == base:
        raise ValueError('Path escapes destination')
    return out


def allowed(rel):
    r = rel.replace('\\', '/')
    return r in ('winhttp.dll', 'doorstop_config.ini', '.doorstop_version', CFG) or r.startswith(
        ('BepInEx/core/', 'BepInEx/interop/', 'BepInEx/unity-libs/', 'dotnet/', PLUGIN))


def game(path):
    g = Path(path).resolve()
    if not (g / EXE).is_file() or not (g / 'GameAssembly.dll').is_file():
        raise ValueError(f'{EXE} 가 있는 {GAME_NAME} 게임 폴더를 골라 주세요.')
    if running():
        raise ValueError('게임을 완전히 종료한 뒤 설치해 주세요.')
    return g


def install(path, payload, log=print, progress=lambda a, b: None, fail_after=None):
    g = game(path); state = g / STATE; record = state / RECORD
    prior = read(record) if record.exists() else {'files': {}}
    txn = state / ('txn-' + uuid.uuid4().hex); txn.mkdir(parents=True)
    operations = []; done = []; committed = False
    try:
        with zipfile.ZipFile(payload) as z:
            manifest = json.loads(z.read('manifest.json')); files = manifest['files']
            if len(z.namelist()) != len(files) + 1 or set(z.namelist()) != {'manifest.json', *files}:
                raise ValueError('Payload inventory differs')
            for i, (rel, h) in enumerate(files.items()):
                if not allowed(rel):
                    raise ValueError('Unexpected package path: ' + rel)
                p = safe(txn / 'stage', rel); p.parent.mkdir(parents=True, exist_ok=True)
                with z.open(rel) as src, p.open('wb') as out:
                    shutil.copyfileobj(src, out)
                if sha(p) != h:
                    raise ValueError('설치 자료가 손상되었습니다: ' + rel)
                progress(i + 1, len(files) * 3)
        log('한글 메뉴·편지·스킬·그림·글꼴 설치 자료 확인 완료')
        oldfiles = prior.get('files', {}); newfiles = {}; owned_plugin = (g / PLUGIN_DLL).is_file()
        last = state / 'last_uninstalled.json'
        evidence = dict(read(last).get('files', {})) if last.exists() and not oldfiles else {}
        evidence.update(oldfiles)
        gen_owned = {p for p in GENERATED if any(r.startswith(p) and v.get('owned') for r, v in evidence.items())}
        replaced = 0
        for rel, h in files.items():
            dst = safe(g, rel); current = sha(dst) if dst.is_file() else None; old = oldfiles.get(rel); gen = rel.startswith(GENERATED)
            source = safe(txn / 'stage', rel); foreign_file = False
            ours_cfg = rel == CFG and bool(old and old.get('owned') and not old.get('restore'))
            if rel == CFG and current and ours_cfg:
                pass  # 우리가 만든 설정(BepInEx 가 기본값을 채웠을 수 있다) — 새 설정으로 통째로 바꾼다. 20261111 까지의 UpdateInteropAssemblies=false 를 여기서 걷어 낸다.
            elif rel == CFG and current:
                # 다른 모드와 같이 쓰는 BepInEx 설정은 통째로 덮지 않는다 — 게임 업데이트 때 interop 을 다시 만들도록 그 값 하나만 맞추고 원본은 보관해 제거 때 되돌린다.
                # (PreloadIL2CPPInteropAssemblies 는 다른 모드에 맡긴다 — 20261111 까지는 true 로 강제했다.)
                raw = dst.read_bytes(); s = raw.decode('utf-8-sig')
                changed = re.sub(r'(?m)^UpdateInteropAssemblies[ \t]*=[ \t]*false[ \t]*(?=\r?$)', 'UpdateInteropAssemblies = true', s)
                source.write_bytes(raw if changed == s else changed.encode('utf8')); h = sha(source)
            elif current and current != h and not rel.startswith(PLUGIN) and not gen and not (old and current == old['sha256']):
                # 한글패치가 모드보다 먼저다(주인 2026-12-12): 다른 모드가 넣거나 바꾼 로더 파일은 보관해 두고 한글패치 것으로 바꾼다. 제거하면 되돌린다.
                foreign_file = True
            owned = False if foreign_file else old.get('owned', False) if old else current is None or rel.startswith(PLUGIN) or (gen and any(rel.startswith(p) for p in gen_owned))
            ent = {'sha256': h, 'owned': owned}
            if old and old.get('restore') and not foreign_file:
                ent['restore'] = old['restore']
            if foreign_file or (rel == CFG and current and current != h and not ent.get('restore') and not ours_cfg):
                b = state / 'original' / hashlib.sha256(rel.encode()).hexdigest(); b.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, b); ent['restore'] = str(b.relative_to(state).as_posix()); ent['restore_sha256'] = current
            if old and old.get('restore_sha256') and not foreign_file:
                ent['restore_sha256'] = old['restore_sha256']
            newfiles[rel] = ent; replaced += foreign_file
            if current != h:
                operations.append((dst, source, current, h))
        # 이번 묶음에 없는 옛 파일은 우리 것이고 기록과 같을 때만 지운다(생성 자리는 BepInEx 가 바꿔도 우리 것).
        for rel, v in oldfiles.items():
            gen = rel.startswith(GENERATED)
            if rel in files or not v.get('owned') or not (rel.startswith(PLUGIN) or gen):
                continue
            dst = safe(g, rel); now = sha(dst) if dst.is_file() else None
            if now and (gen or now == v['sha256']):
                operations.append((dst, None, now, None))
        if replaced:
            log(f'다른 모드가 쓰던 파일 {replaced}개를 보관하고 한글패치 파일로 바꿉니다. 한글패치를 제거하면 되돌립니다.')
        log('한글 메뉴·편지·스킬·그림·글꼴을 설치합니다.')
        for i, (dst, src, oldhash, newhash) in enumerate(operations):
            now = sha(dst) if dst.is_file() else None
            if now != oldhash:
                raise ValueError('설치 중 파일이 변경되었습니다. Steam 작업이 끝난 뒤 다시 시도해 주세요.')
            backup = txn / 'rollback' / str(i); backup.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                shutil.copy2(dst, backup)
            dst.parent.mkdir(parents=True, exist_ok=True); done.append((dst, backup if oldhash else None))
            if src is None:
                dst.unlink()
            else:
                temp = dst.with_name(dst.name + '.hps-' + uuid.uuid4().hex); shutil.copy2(src, temp)
                if sha(temp) != newhash:
                    temp.unlink(); raise ValueError('Copy checksum failure')
                os.replace(temp, dst)
            progress(len(files) + i + 1, len(files) + len(operations) + 1)
            if fail_after is not None and len(done) >= fail_after:
                raise OSError('Injected transactional failure')
        for rel, v in newfiles.items():
            if sha(safe(g, rel)) != v['sha256']:
                raise ValueError('Installed hash differs: ' + rel)
        write(record, {'version': manifest['version'], 'channel': manifest.get('channel'), 'files': newfiles,
                       'images': manifest['images'], 'table_rows': manifest['table_rows'], 'method': 'BepInEx 6 IL2CPP external runtime'})
        committed = True
        result = {'version': manifest['version'], 'images': manifest['images'], 'files': len(newfiles), 'changed': len(operations), 'method': 'BepInEx 6 IL2CPP'}
        try:
            write(g / LOG_NAME, result); progress(1, 1); log('설치 완료. Steam 에서 평소처럼 게임을 실행해 주세요.'); log(FIRST_RUN_NOTE)
        except OSError:
            pass
        return result
    except BaseException:
        if not committed:
            for dst, bk in reversed(done):
                if bk:
                    os.replace(bk, dst)
                else:
                    dst.unlink(missing_ok=True)
        raise
    finally:
        if txn.resolve().is_relative_to(state.resolve()):
            shutil.rmtree(txn, ignore_errors=True)


def settings_path(g, recorded, posix=None):
    """플러그인이 게임 안에서 본 설정 파일 경로를 이 컴퓨터의 경로로. 스팀덱(Proton)은 C:/… 를 <steamapps>/compatdata/<appid>/pfx/drive_c/… 로."""
    posix = os.name != 'nt' if posix is None else posix
    p = str(recorded).replace('\\', '/')
    if not posix:
        return Path(p)
    P = Path if os.name != 'nt' else PurePosixPath   # 윈도우에서 덱 경로 시험할 때는 순수 경로로
    m = re.match(r'^([A-Za-z]):/(.*)$', p)
    if not m:
        return P(p)
    drive, rest = m.group(1).lower(), m.group(2)
    if drive == 'z':
        return P('/' + rest)
    base = P(g).resolve() if P is Path else P(g)
    return base.parent.parent / 'compatdata' / APPID / 'pfx' / ('drive_' + drive) / rest


def restore_language(g, state, log=print):
    """설치 뒤 첫 실행에 플러그인이 바꾼 게임 언어를 되돌린다 — 설정 파일의 언어가 아직 그때 맞춘 값(한국어)일 때만, 숫자 한 칸만 바꾼다."""
    lp = state / LANG_RECORD
    if not lp.exists():
        return {'record': False}
    res = {'record': True}
    try:
        rec = read(lp); res.update(prev=rec.get('prev'), set=rec.get('set'), changed=rec.get('changed'))
        if rec.get('changed'):
            sp = settings_path(g, rec.get('settings', '')); res['settings'] = str(sp)
            if sp.is_file():
                raw = sp.read_bytes(); m = re.search(rb'("languageIndex"\s*:\s*)(-?\d+)', raw)
                if m and int(m.group(2)) == int(rec['set']):
                    tmp = sp.with_name(sp.name + '.hps-' + uuid.uuid4().hex)
                    tmp.write_bytes(raw[:m.start(2)] + str(int(rec['prev'])).encode() + raw[m.end(2):]); os.replace(tmp, sp)
                    res['restored'] = True; log('게임 언어 설정을 한글패치 설치 전으로 되돌렸습니다.')
                else:
                    res['restored'] = False; res['reason'] = '설치 뒤 언어를 직접 바꿔 그대로 둠' if m else '설정 파일에 언어 칸이 없음'
            else:
                res['restored'] = False; res['reason'] = '설정 파일 없음'
        lp.unlink()
    except Exception as e:
        res['restored'] = False; res['error'] = str(e)
    return res


def uninstall(path, log=print, progress=lambda a, b: None):
    g = game(path); state = g / STATE; rp = state / RECORD
    if not rp.exists():
        raise ValueError('이 설치기로 설치한 한글패치 기록이 없습니다.')
    record = read(rp); files = record['files']; kept = []; removed = []
    for rel, v in files.items():
        safe(g, rel)
        if not allowed(rel):
            raise ValueError('Unsafe installation record')
        if v.get('restore') and sha(safe(state, v['restore'])) != v['restore_sha256']:
            raise ValueError('Original config backup differs')
    plugins = g / 'BepInEx/plugins'
    foreign = [p for p in plugins.rglob('*.dll') if not p.resolve().is_relative_to((g / PLUGIN).resolve())] if plugins.is_dir() else []
    # 설치 때 이미 다른 모드의 BepInEx 가 있었으면(핵심 파일을 보관해 두었다) 그 로더로 통째로 되돌린다 — 우리 로더 파일을 남기면 두 버전이 섞인다.
    # 우리 로더에 얹혀 도는 모드(보관한 것이 없음)는 로더를 남겨야 계속 돈다.
    own_loader = bool(files.get('BepInEx/core/BepInEx.Core.dll', {}).get('restore'))
    for i, (rel, v) in enumerate(files.items()):
        p = safe(g, rel)
        if not p.exists() or (own_loader and rel.startswith('BepInEx/interop/')):
            continue
        # BepInEx 는 첫 실행 때 우리가 새로 만든 설정 파일에 기본값을 채워 넣는다 — 그 설정도 우리 것이라 해시가 달라도 지운다.
        if sha(p) != v['sha256'] and not ((rel.startswith(GENERATED) or rel == CFG) and v.get('owned') and not v.get('restore')):
            kept.append(rel); continue
        if v.get('restore'):
            original = safe(state, v['restore'])
            if sha(original) != v['restore_sha256']:
                raise ValueError('Original config backup differs')
            shutil.copy2(original, p); removed.append(rel)
        elif v.get('owned') and (rel.startswith(PLUGIN) or not foreign or (own_loader and not rel.startswith(GENERATED))):
            p.unlink(); removed.append(rel)
        progress(i + 1, len(files))
    if (g / PLUGIN).is_dir():
        for d in sorted([p for p in (g / PLUGIN).rglob('*') if p.is_dir() and not p.is_symlink()] + [g / PLUGIN], key=lambda p: len(p.parts), reverse=True):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
    if files.get('BepInEx/core/BepInEx.Core.dll', {}).get('owned') and not foreign and (g / 'BepInEx').is_dir():
        for p in sorted((g / 'BepInEx').rglob('*')):
            rel = p.relative_to(g).as_posix()
            if p.is_file() and not p.is_symlink() and rel not in files and rel.startswith(GENERATED + RUNTIME_LEFTOVERS):
                p.unlink(); removed.append(rel)
        for d in sorted([p for p in (g / 'BepInEx').rglob('*') if p.is_dir() and not p.is_symlink()] + [g / 'BepInEx', g / 'dotnet'], key=lambda p: len(p.parts), reverse=True):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
    if own_loader:
        # 우리 로더가 만든 interop 은 그 모드의 로더 버전과 다를 수 있다 — 폴더가 없으면 모드의 BepInEx 가 다음 실행 때 스스로 만든다.
        for p in sorted((g / 'BepInEx/interop').rglob('*')):
            if p.is_file() and not p.is_symlink():
                p.unlink(); removed.append(p.relative_to(g).as_posix())
        for d in sorted([p for top in (g / 'BepInEx/interop', g / 'dotnet') if top.is_dir() for p in [top, *top.rglob('*')] if p.is_dir() and not p.is_symlink()], key=lambda p: len(p.parts), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()
    write(state / 'last_uninstalled.json', record); rp.unlink()
    language = restore_language(g, state, log)
    log('한글패치를 제거했습니다. 게임 원본 파일과 저장 데이터는 그대로입니다.')
    return {'removed': len(removed), 'changed_files_preserved': kept, 'other_mods_preserved': bool(foreign), 'language': language}


# ---- 스팀덱 규약 어댑터 (deck/CONTRACT_DECK_SCRIPT.md) — 위 엔진과 한 파일로 묶여 deck_install.py 가 된다.
# 표준 라이브러리만 쓴다. 플러그인이 --status / --install --yes / --uninstall --yes 를 --json --game <폴더> 와 함께 부른다.
import sys


def deck_main(argv):
    def opt(n):
        return argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else None
    g = Path(opt('--game') or '').resolve(); rp = g / STATE / RECORD

    def emit(v):
        print(json.dumps(v, ensure_ascii=False), flush=True)
        return 0 if v.get('ok') else 1
    try:
        if '--install' in argv:
            install(g, Path(__file__).resolve().parent / 'runtime_payload.zip',
                    progress=lambda a, b: print('@hps progress %d 한글 메뉴·편지·스킬·그림 설치 중' % min(99, 100 * a / max(1, b)), flush=True))
            rec = read(rp); files = []
            for rel, v in rec['files'].items():
                if v.get('restore'):
                    files.append({'path': rel, 'before': v['restore_sha256'], 'after': v['sha256'], 'backup': STATE + '/' + v['restore'], 'on_change': 'keep'})
                elif v.get('owned'):
                    files.append({'path': rel, 'before': None, 'after': v['sha256'], 'on_change': 'keep'})
            return emit({'ok': True, 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
                         'notes': ['설치 후 Steam 에서 실행하면 처음부터 한국어로 나옵니다.',
                                   '처음 실행할 때 게임 언어가 한국어로 맞춰지고, 패치를 제거하면 원래 언어로 돌아갑니다.'], 'warnings': [],
                         'receipt': {'markers': [STATE + '/' + RECORD], 'files': files, 'cleanup': [STATE + '/' + RECORD, LOG_NAME]}})
        if '--uninstall' in argv:
            result = uninstall(g) if rp.exists() else {'removed': 0}
            lang = result.get('language') or {}
            notes = ['게임 언어 설정을 한글패치 설치 전으로 되돌렸습니다.'] if lang.get('restored') else []
            warnings = ['게임 언어 설정을 되돌리지 못했습니다: ' + (lang.get('error') or lang.get('reason') or '')] if lang.get('changed') and not lang.get('restored') and lang.get('reason') != '설치 뒤 언어를 직접 바꿔 그대로 둠' else []
            return emit({'ok': True, **result, 'notes': notes, 'warnings': warnings})
        rec = read(rp) if rp.exists() else {}
        blocked = '게임을 완전히 종료해 주세요.' if running() else ''
        if not (g / EXE).exists():
            blocked = f'Proton 으로 실행하는 {GAME_NAME} 폴더를 골라 주세요.'
        return emit({'ok': True, 'installed': bool(rec), 'version': rec.get('version', ''), 'blocked': blocked, 'notes': []})
    except Exception as e:
        return emit({'ok': False, 'error': str(e)})


if __name__ == '__main__':
    sys.exit(deck_main(sys.argv[1:]))
