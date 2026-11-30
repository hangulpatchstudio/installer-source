"""Escape Academy 2 한글패치 설치 엔진 (Claude Opus 5.5, 2026-11-10) — PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다.

게임 원본 파일은 하나도 바꾸지 않는다. BepInEx 6 IL2CPP 외부 런타임 + 우리 플러그인 폴더만 넣고, 넣은 파일을 해시로 기록해
제거 때 우리 것만 지운다. 본보기: tools/resthaven/runtime/runtime_engine.py(트랜잭션 설치·되돌리기·BepInEx 생성 파일 처리).
20261111_02 부터 게임 업데이트 자동 대응 구성이다(주인 지시 2026-11-11, 한글패치스튜디오 README 작업 규칙 23):
BepInEx 가 직접 만든 interop(assembly-hash.txt 포함)과 unity-libs 를 함께 싣고 UpdateInteropAssemblies=true 로 둔다.
평소에는 해시가 맞아 바로 켜지고, 게임이 업데이트돼 GameAssembly 가 바뀌면 BepInEx 가 첫 실행 때 interop 을 저절로 다시 만든다
(그동안 게임 창이 늦게 뜬다). 20261111 까지는 미리 만든 interop + UpdateInteropAssemblies=false 라 게임 업데이트 뒤 시작 중 멈췄다
(update/20261111_b26574302/REPORT.md).
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, subprocess, uuid, zipfile
VERSION = '20261120'  # 게임 업데이트 Live Patch #1(빌드 26709571) 대응 — 새 화면 글 10줄·바뀐 힌트 22줄, 4차 검수(2026-11-20). 20261117: 음성 자막 영어 잔류 수정(연극 내레이터·같은 줄 다른 번역)·긴 자막 두 줄(2026-11-16·17). 20261113_02: 게임패스판 첫 실행 언어 선택 창에서 한국어를 저절로 고름(주인 지시 2026-11-13) — 라이브 #137. 20261113: 게임패스 지원
EXE = 'EscapeAcademy2Back2School.exe'  # 스팀(PC·스팀덱 Proton)
# Xbox 게임패스(PC)판 — 주인 지시 2026-11-13 "설치기에 스팀/스팀덱/게임패스 3가지 다 적용 가능하게". 같은 IL2CPP 게임의 다른 빌드
# (Unity 6000.0.70, 실행 파일 ProjectFLEA.exe · 데이터 ProjectFLEA_Data). 실행 파일은 보호돼 읽을 수 없어 '있는지'만 본다.
# 우리 interop 지문은 스팀 빌드 것이라 게임패스판 첫 실행 때 BepInEx 가 interop 을 다시 만든다(unity-libs/6000.0.70.zip 동봉 — 내려받기 없음).
EXE_GAMEPASS = 'ProjectFLEA.exe'
EXES = (EXE, EXE_GAMEPASS)
GAME_NAME = 'Escape Academy 2: Back 2 School'
PLUGIN = 'BepInEx/plugins/SummerSpring.EscapeAcademy2/'
PLUGIN_DLL = PLUGIN + 'SummerSpring.EscapeAcademy2.Korean.dll'
STATE = '.escapeacademy2-korean'
RECORD = 'installed.json'
LOG_NAME = 'EscapeAcademy2_HangulPatch_log.txt'
# BepInEx 가 설정에 따라 다시 만들거나 내려받는 자리 — 기록과 해시가 달라져도 우리 것으로 본다.
GENERATED = ('BepInEx/interop/', 'BepInEx/unity-libs/')
# 우리가 넣은 BepInEx 가 실행 중에 쓰는 것(다른 모드가 BepInEx 를 같이 쓰지 않을 때 제거와 함께 지운다).
RUNTIME_LEFTOVERS = ('BepInEx/cache/', 'BepInEx/LogOutput.log', 'BepInEx/ErrorLog.log', 'BepInEx/config/BepInEx.cfg.')
CFG = 'BepInEx/config/BepInEx.cfg'
FIRST_RUN_NOTE = '게임이 업데이트된 뒤 처음 실행할 때는 한글패치가 새 게임 버전에 맞춰 준비하느라 게임 창이 늦게 뜹니다. 끄지 말고 기다려 주세요.'
GAMEPASS_FIRST_RUN_NOTE = ('Xbox 게임패스판은 설치한 뒤 처음 실행할 때와 게임이 업데이트된 뒤 처음 실행할 때 한글패치가 게임 버전에 맞춰 준비하느라 '
                           '게임 창이 늦게 뜹니다. 끄지 말고 기다려 주세요.')


def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def write(p, v):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(p.suffix + '.tmp')
    t.write_text(json.dumps(v, ensure_ascii=False, indent=1), 'utf8'); os.replace(t, p)


def edition(path):
    g = Path(path)
    return 'gamepass' if not (g / EXE).is_file() and (g / EXE_GAMEPASS).is_file() else 'steam'


def launcher(path):
    return 'Xbox 앱' if edition(path) == 'gamepass' else 'Steam'


def running():
    if os.name == 'nt':
        for exe in EXES:
            try:
                out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + exe, '/FO', 'CSV', '/NH'], capture_output=True,
                                     creationflags=0x08000000, timeout=30).stdout or b''
            except Exception:
                continue
            if ('"' + exe + '"').encode() in out:
                return True
        return False
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            cmd = p.read_bytes()
            if any(exe.encode() in cmd for exe in EXES):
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
    if not any((g / e).is_file() for e in EXES) or not (g / 'GameAssembly.dll').is_file():
        raise ValueError(f'{GAME_NAME} 게임 폴더를 골라 주세요 — 스팀판은 {EXE}, Xbox 게임패스판은 {EXE_GAMEPASS} 가 있는 폴더(XboxGames\\…\\Content)입니다.')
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
        log('한글 대사·메뉴·그림·글꼴 설치 자료 확인 완료')
        oldfiles = prior.get('files', {}); newfiles = {}; owned_plugin = (g / PLUGIN_DLL).is_file()
        last = state / 'last_uninstalled.json'
        evidence = dict(read(last).get('files', {})) if last.exists() and not oldfiles else {}
        evidence.update(oldfiles)
        gen_owned = {p for p in GENERATED if any(r.startswith(p) and v.get('owned') for r, v in evidence.items())}
        for rel, h in files.items():
            dst = safe(g, rel); current = sha(dst) if dst.is_file() else None; old = oldfiles.get(rel); gen = rel.startswith(GENERATED)
            source = safe(txn / 'stage', rel)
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
                raise ValueError('다른 모드의 파일과 충돌해 설치를 멈췄습니다: ' + rel)
            if current and rel.startswith(PLUGIN) and not old and not owned_plugin and current != h:
                raise ValueError('Unknown plugin files')
            owned = old.get('owned', False) if old else current is None or rel.startswith(PLUGIN) or (gen and any(rel.startswith(p) for p in gen_owned))
            ent = {'sha256': h, 'owned': owned}
            if old and old.get('restore'):
                ent['restore'] = old['restore']
            if rel == CFG and current and current != h and not ent.get('restore') and not ours_cfg:
                b = state / 'original' / hashlib.sha256(rel.encode()).hexdigest(); b.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, b); ent['restore'] = str(b.relative_to(state).as_posix()); ent['restore_sha256'] = current
            if old and old.get('restore_sha256'):
                ent['restore_sha256'] = old['restore_sha256']
            newfiles[rel] = ent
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
        log('한글 대사·메뉴·그림·글꼴을 설치합니다.')
        for i, (dst, src, oldhash, newhash) in enumerate(operations):
            now = sha(dst) if dst.is_file() else None
            if now != oldhash:
                raise ValueError('설치 중 파일이 변경되었습니다. Steam·Xbox 앱 작업이 끝난 뒤 다시 시도해 주세요.')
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
            write(g / LOG_NAME, result); progress(1, 1); log(f'설치 완료. {launcher(g)}에서 평소처럼 게임을 실행해 주세요.')
            log(FIRST_RUN_NOTE if edition(g) == 'steam' else GAMEPASS_FIRST_RUN_NOTE)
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
    for i, (rel, v) in enumerate(files.items()):
        p = safe(g, rel)
        if not p.exists():
            continue
        # BepInEx 는 첫 실행 때 우리가 새로 만든 설정 파일에 기본값을 채워 넣는다 — 그 설정도 우리 것이라 해시가 달라도 지운다.
        if sha(p) != v['sha256'] and not ((rel.startswith(GENERATED) or rel == CFG) and v.get('owned') and not v.get('restore')):
            kept.append(rel); continue
        if v.get('restore'):
            original = safe(state, v['restore'])
            if sha(original) != v['restore_sha256']:
                raise ValueError('Original config backup differs')
            shutil.copy2(original, p); removed.append(rel)
        elif v.get('owned') and (rel.startswith(PLUGIN) or not foreign):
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
    write(state / 'last_uninstalled.json', record); rp.unlink()
    log('한글패치를 제거했습니다. 게임 원본 파일과 저장 데이터는 그대로입니다.')
    return {'removed': len(removed), 'changed_files_preserved': kept, 'other_mods_preserved': bool(foreign)}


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
                    progress=lambda a, b: print('@hps progress %d 한글 대사·메뉴·그림 설치 중' % min(99, 100 * a / max(1, b)), flush=True))
            rec = read(rp); files = []
            for rel, v in rec['files'].items():
                if v.get('restore'):
                    files.append({'path': rel, 'before': v['restore_sha256'], 'after': v['sha256'], 'backup': STATE + '/' + v['restore'], 'on_change': 'keep'})
                elif v.get('owned'):
                    files.append({'path': rel, 'before': None, 'after': v['sha256'], 'on_change': 'keep'})
            return emit({'ok': True, 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
                         'notes': ['설치 후 Steam 에서 실행하면 처음부터 한국어로 나옵니다.'], 'warnings': [],
                         'receipt': {'markers': [STATE + '/' + RECORD], 'files': files, 'cleanup': [STATE + '/' + RECORD, LOG_NAME]}})
        if '--uninstall' in argv:
            result = uninstall(g) if rp.exists() else {'removed': 0}
            return emit({'ok': True, **result, 'notes': [], 'warnings': []})
        rec = read(rp) if rp.exists() else {}
        blocked = '게임을 완전히 종료해 주세요.' if running() else ''
        if not (g / EXE).exists():
            blocked = f'Proton 으로 실행하는 {GAME_NAME} 폴더를 골라 주세요.'
        return emit({'ok': True, 'installed': bool(rec), 'version': rec.get('version', ''), 'blocked': blocked, 'notes': []})
    except Exception as e:
        return emit({'ok': False, 'error': str(e)})


if __name__ == '__main__':
    sys.exit(deck_main(sys.argv[1:]))
