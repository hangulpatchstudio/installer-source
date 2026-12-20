"""Tiny Rogues 한글패치 설치 엔진 (Codex (GPT-6.3 Astra), 2026-12-20) — PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다.

본보기: tools/escapeacademy2/release_build/engine.py (트랜잭션 설치·되돌리기·BepInEx 생성 파일 처리).
게임 원본 파일은 하나도 바꾸지 않는다. BepInEx 6 IL2CPP 외부 런타임 + 우리 플러그인 폴더만 넣고, 넣은 파일을 해시로 기록해
제거 때 우리 것만 지운다.
20261220 부터 게임 업데이트 자동 대응 구성이다(작업 규칙 23): BepInEx 가 게임 빌드 27540427 로 직접 만든 interop(assembly-hash.txt 포함)과
unity-libs(2022.3.62.zip 포함)를 함께 싣고 UpdateInteropAssemblies=true · PreloadIL2CPPInteropAssemblies=false 로 둔다.
평소에는 지문이 맞아 바로 켜지고, 게임이 업데이트되면 BepInEx 가 첫 실행 때 interop 을 저절로 다시 만든다.

정식판 까지는 스튜디오 공용 설치 마법사(apply_gui.py install_bepinex)가 깔았다 — 같은 플러그인 폴더의 installed_files.txt 에
'넣은 파일 목록'이 있다. 이 엔진은 그 목록을 우리 것의 증거로 이어받아 그 위에 업데이트한다(PC). 덱은 플러그인이 자기 영수증으로
옛 것을 먼저 되돌리게 상태 확인에서 other_mod 로 알린다(deck_adapter.py).
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, subprocess, uuid, zipfile
VERSION = '20261220_02'
EXE = 'Tiny Rogues.exe'
EXES = (EXE,)
GAME_NAME = 'Tiny Rogues'
PLUGIN = 'BepInEx/plugins/TR.Ko/'   # 정식판 과 같은 폴더 — 옛 파일을 같은 자리에서 갈아 끼운다
PLUGIN_DLL = PLUGIN + 'TR.Ko.dll'
STATE = '.tinyrogues-alpha-korean'
RECORD = 'installed.json'
LOG_NAME = 'TinyRoguesAlpha_HangulPatch_log.txt'
LEGACY_LIST = PLUGIN + 'installed_files.txt'
LEGACY_HEADER = '# 한글패치 설치기가 게임 폴더에 추가한 파일 목록입니다.'
# BepInEx 가 설정에 따라 다시 만들거나 내려받는 자리 — 기록과 해시가 달라져도 우리 것으로 본다.
GENERATED = ('BepInEx/interop/', 'BepInEx/unity-libs/')
# 우리가 넣은 BepInEx 가 실행 중에 쓰는 것(다른 모드가 BepInEx 를 같이 쓰지 않을 때 제거와 함께 지운다).
RUNTIME_LEFTOVERS = ('BepInEx/cache/', 'BepInEx/LogOutput.log', 'BepInEx/ErrorLog.log', 'BepInEx/config/BepInEx.cfg.')
CFG = 'BepInEx/config/BepInEx.cfg'
CORE_MARK = 'BepInEx/core/BepInEx.Core.dll'
FIRST_RUN_NOTE = '게임이 업데이트된 뒤 처음 실행할 때는 한글패치가 새 게임 버전에 맞춰 준비하느라 게임 창이 늦게 뜹니다. 끄지 말고 기다려 주세요.'


def sha(p):
    with Path(p).open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
        return h.hexdigest()


def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def write(p, v):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix(p.suffix + '.tmp')
    t.write_text(json.dumps(v, ensure_ascii=False, indent=1), 'utf8'); os.replace(t, p)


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
    return r in ('winhttp.dll', 'doorstop_config.ini', '.doorstop_version', 'changelog.txt', 'BepInEx/LICENSE_BepInEx.txt', CFG) or r.startswith(
        ('BepInEx/core/', 'BepInEx/interop/', 'BepInEx/unity-libs/', 'dotnet/', PLUGIN))


def game(path):
    g = Path(path).resolve()
    if not any((g / e).is_file() for e in EXES) or not (g / 'GameAssembly.dll').is_file():
        raise ValueError(f'{GAME_NAME} 게임 폴더를 골라 주세요 — {EXE} 가 있는 폴더입니다.')
    if running():
        raise ValueError('게임을 완전히 종료한 뒤 설치해 주세요.')
    return g


def legacy_list(g):
    """정식판 스튜디오 설치 마법사가 남긴 목록(우리 머리말이 있을 때만). 없으면 None."""
    p = Path(g) / LEGACY_LIST
    try:
        lines = p.read_text('utf-8-sig').splitlines()
    except OSError:
        return None
    if not lines or lines[0].strip() != LEGACY_HEADER:
        return None
    out = []
    for ln in lines:
        s = ln.strip().replace('\\', '/')
        if s and not s.startswith('#'):
            out.append(s)
    return out


def install(path, payload, log=print, progress=lambda a, b: None, fail_after=None):
    g = game(path); state = g / STATE; record = state / RECORD
    require_alpha(g)
    if sha(payload) != PAYLOAD_HASH:
        raise ValueError("알파판 설치 자료가 일치하지 않습니다. 같은 ZIP의 파일을 함께 풀어 주세요.")
    legacy = None
    if record.exists():
        prior = read(record)
    else:
        prior = {'files': {}}
        rels = legacy_list(g)
        if rels is not None:
            # 예전(정식판) 설치를 이어받는다 — 그 목록에 있는 파일은 우리가 넣은 것이다. 지금 해시를 기록 해시로 삼는다.
            legacy = {}
            for rel in rels:
                try:
                    p = safe(g, rel)
                except ValueError:
                    continue
                if allowed(rel) and p.is_file() and (not rel.startswith(PLUGIN) or rel == PLUGIN_DLL):
                    legacy[rel] = {'sha256': sha(p), 'owned': True}
            prior = {'files': legacy}
            log(f'예전 한글패치 설치를 찾았어요(파일 {len(legacy)}개) — 그 위에 새 버전으로 바꿔 넣어요.')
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
        log('한글 번역·글꼴 설치 자료 확인 완료')
        oldfiles = prior.get('files', {}); newfiles = {}; owned_plugin = (g / PLUGIN_DLL).is_file()
        last = state / 'last_uninstalled.json'
        evidence = dict(read(last).get('files', {})) if last.exists() and not oldfiles else {}
        evidence.update(oldfiles)
        gen_owned = {p for p in GENERATED if any(r.startswith(p) and v.get('owned') for r, v in evidence.items())}
        # BepInEx 를 우리가 새로 넣거나(core 없음) 우리가 넣은 BepInEx 위라면 BepInEx 가 만드는 자리도 우리 것이다.
        if not (g / CORE_MARK).is_file() or evidence.get(CORE_MARK, {}).get('owned'):
            gen_owned = set(GENERATED)
        for rel, h in files.items():
            dst = safe(g, rel); current = sha(dst) if dst.is_file() else None; old = oldfiles.get(rel); gen = rel.startswith(GENERATED)
            source = safe(txn / 'stage', rel)
            ours_cfg = rel == CFG and bool(old and old.get('owned') and not old.get('restore'))
            if rel == CFG and current and ours_cfg and not any(q for q in (g/'BepInEx/plugins').rglob('*.dll') if q != g / PLUGIN_DLL):
                pass  # 우리가 만든 설정 — 새 설정으로 통째로 바꾼다(정식판 의 콘솔 끄기 한 줄짜리 설정도 여기서 표준으로 바뀐다).
            elif rel == CFG and current:
                # 다른 모드와 같이 쓰는 BepInEx 설정은 통째로 덮지 않는다 — 게임 업데이트 때 interop 을 다시 만들도록 그 값 하나만 맞추고 원본은 보관해 제거 때 되돌린다.
                ours_cfg = False; raw = dst.read_bytes(); s = raw.decode('utf-8-sig')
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
            if (rel == CFG or gen and not owned) and current and current != h and not ent.get('restore') and not ours_cfg:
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
        # 예전 설치 목록 파일은 이제 쓰지 않는다(기록은 STATE/installed.json). 남겨 두면 덱 플러그인이 옛 설치로 본다.
        if legacy is not None:
            lst = safe(g, LEGACY_LIST)
            if lst.is_file():
                operations.append((lst, None, sha(lst), None))
        log('한글 번역·글꼴을 설치합니다.')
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
                       'table_rows': manifest['table_rows'], 'legacy_takeover': legacy is not None,
                       'method': 'BepInEx 6 IL2CPP external runtime'})
        committed = True
        result = {'version': manifest['version'], 'files': len(newfiles), 'changed': len(operations), 'method': 'BepInEx 6 IL2CPP',
                  'legacy_takeover': legacy is not None}
        try:
            write(g / LOG_NAME, result); progress(1, 1); log('설치 완료. Steam 에서 평소처럼 게임을 실행해 주세요.')
            log(FIRST_RUN_NOTE)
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
        if legacy_list(g) is not None:
            raise ValueError('예전 버전(정식판) 설치기로 넣은 한글패치입니다. 이 설치기로 [한글패치 설치]를 한 번 누르면 새 버전으로 바뀌고, 그다음부터 [한글패치 제거]로 지울 수 있어요.')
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
    if files.get(CORE_MARK, {}).get('owned') and not foreign and (g / 'BepInEx').is_dir():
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

PAYLOAD_HASH = '81bda37db19c1117172424fd6b3dd783fe9b7c65faf11611eb395b5bfbc1b7e9'
ALPHA_BUILD = '27540427'
ENGLISH_SHA = '0d300440537b5186fa987e1e511dca8f032c89a1e042948c88eb81e9dae4d6b5'


def require_alpha(g):
    table = g / 'Tiny Rogues_Data/Content/Base/Languages/English.json'
    acf = g.parent.parent / 'appmanifest_2088570.acf'
    if acf.is_file():
        # Use installed AppState fields. Nested branch listings may mention builds not installed.
        text = acf.read_text('utf-8-sig')
        def field(key, block):
            m = re.search(r'(?im)^\s*"' + key + r'"\s+"([^"]*)"', block)
            return m.group(1) if m else ''
        def beta(name):
            m = re.search(r'(?is)"'+name+r'"\s*\{([^{}]*)\}',text)
            return field('BetaKey',m.group(1)).lower() if m else None
        selected, mounted = beta('UserConfig'), beta('MountedConfig')
        if (selected if selected is not None else mounted) != 'alpha':
            raise ValueError('기본판에는 기본 한글패치를 사용하세요. 알파판은 Steam 속성 → 게임 버전 및 베타에서 alpha를 선택하세요. 목록에 없으면 코드 SIMSALASALAMI를 입력하세요.')
        # The first child block starts after AppState's scalar fields.
        header = text.split('{',2)[1]
        installed, target = field('buildid',header), field('TargetBuildID',header)
        if (mounted is not None and mounted != 'alpha') or (target not in ('','0',installed)):
            raise ValueError('Steam에서 알파판을 선택했지만 전환이 끝나지 않았습니다. 다운로드가 끝난 뒤 다시 설치하세요.')
        if installed != ALPHA_BUILD:
            raise ValueError(f'현재 알파 빌드 {installed or "미확인"}와 이 패치의 지원 빌드 {ALPHA_BUILD}(v5)가 다릅니다. Steam과 알파 한글패치의 업데이트를 확인하세요. 참여 코드를 다시 입력할 필요는 없습니다.')
    if not table.is_file() or sha(table) != ENGLISH_SHA:
        raise ValueError('알파 v5 영문 파일이 일치하지 않습니다. 게임 폴더와 Steam 파일 무결성을 확인하세요. 기본판에는 기본 한글패치를 사용하세요.')

# ---- 스팀덱 규약 어댑터 (deck/CONTRACT_DECK_SCRIPT.md) — 위 엔진과 한 파일로 묶여 deck_install.py 가 된다.
# 표준 라이브러리만 쓴다. 플러그인이 --status / --install --yes / --uninstall --yes 를 --json --game <폴더> 와 함께 부른다.
# 본보기: tools/escapeacademy2/release_build/deck_adapter.py. 타이니 로그만의 것 — 정식판(덱 플러그인이 apply_gui.py 의
# install_bepinex 로 깐 옛 방식)가 남아 있으면 상태 확인에서 other_mod 로 막는다. 플러그인이 자기 설치 기록대로 옛 것을 먼저
# 되돌리고 다시 묻는다(규약 3.4, 플러그인 0.2.2~).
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
            if not rp.exists() and legacy_list(g) is not None:
                return emit({'ok': False, 'code': 'other_mod', 'error': '예전 방식으로 설치한 한글패치(정식판)가 남아 있어요. 플러그인에서 먼저 제거한 뒤 다시 설치해 주세요.'})
            install(g, Path(__file__).resolve().parent / 'runtime_payload.zip',
                    progress=lambda a, b: print('@hps progress %d 한글 번역 설치 중' % min(99, 100 * a / max(1, b)), flush=True))
            rec = read(rp); files = []
            for rel, v in rec['files'].items():
                if v.get('restore'):
                    files.append({'path': rel, 'before': v['restore_sha256'], 'after': v['sha256'], 'backup': STATE + '/' + v['restore'], 'on_change': 'keep'})
                elif v.get('owned'):
                    files.append({'path': rel, 'before': None, 'after': v['sha256'], 'on_change': 'keep'})
            return emit({'ok': True, 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
                         'notes': ['설치 후 Steam 에서 실행하면 처음부터 한국어로 나옵니다.',
                                   '게임이 업데이트된 뒤 처음 실행할 때는 한글패치가 준비하느라 게임 화면이 늦게 뜹니다. 끄지 말고 기다려 주세요.'],
                         'warnings': [],
                         'receipt': {'markers': [STATE + '/' + RECORD], 'files': files, 'cleanup': [STATE + '/' + RECORD, LOG_NAME]}})
        if '--uninstall' in argv:
            result = uninstall(g) if rp.exists() else {'removed': 0}
            return emit({'ok': True, **result, 'notes': [], 'warnings': []})
        rec = read(rp) if rp.exists() else {}
        blocked = '게임을 완전히 종료해 주세요.' if running() else ''
        code = ''
        if not (g / EXE).exists():
            blocked = f'Proton 으로 실행하는 {GAME_NAME} 폴더를 골라 주세요.'
            code = 'needs_proton'
        elif not rec and legacy_list(g) is not None:
            blocked = '예전 방식으로 설치한 한글패치(정식판)가 남아 있어요. 먼저 제거한 뒤 다시 설치해 주세요.'
            code = 'other_mod'
        elif not rec and not blocked:
            try:
                require_alpha(g)
            except ValueError as e:
                blocked = str(e)
        return emit({'ok': True, 'installed': bool(rec), 'version': rec.get('version', ''), 'blocked': blocked, 'code': code, 'notes': []})
    except Exception as e:
        return emit({'ok': False, 'error': str(e)})


if __name__ == '__main__':
    sys.exit(deck_main(sys.argv[1:]))
