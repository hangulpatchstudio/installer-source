"""FAITH: The Unholy Trinity 한글패치 적용기 — 표준 라이브러리만 쓴다(윈도우 설치 마법사·스팀덱 deck_install.py 공용).

하는 일
- data.win: 원본(sha256 확인)에 bsdiff 차분을 적용해 한글판으로 바꾼다. 원본은 patch_backup/data.win 에 둔다.
- KO_*.csv 8개: 게임 폴더에 새로 넣는다(원본 게임에는 없는 파일).
- 설치 기록: faith-ko-install.json — 제거할 때 이것으로 되돌린다.
제거하면 data.win 을 백업으로 되돌리고 KO_*.csv·백업·설치 기록을 지운다. 세이브 파일은 건드리지 않는다.
"""
import bz2
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

STATE = 'faith-ko-install.json'
BACKUP_DIR = 'patch_backup'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def bounded(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if path == root or root not in path.parents:
        raise ValueError('게임 폴더 밖의 경로입니다.')
    return path


def target(game, manifest):
    """게임 폴더의 data.win 과 manifest 항목. FAITH 폴더가 아니면 ValueError."""
    game = Path(game).resolve()
    item = manifest['targets'][0]
    path = bounded(game, item['path'])
    if not path.is_file() or not (game / 'FAITH.exe').is_file():
        if (game / 'game.unx').is_file() or (game / 'assets' / 'game.unx').is_file():
            raise ValueError('리눅스판 게임 파일입니다. 윈도우판(Proton)으로 설치해 주세요.')
        raise ValueError('FAITH.exe 와 data.win 이 있는 FAITH 게임 폴더를 골라 주세요.')
    return path, item


def state_path(game):
    return bounded(game, STATE)


def read_state(game):
    p = state_path(game)
    try:
        return json.loads(p.read_text('utf-8')) if p.is_file() else None
    except (OSError, ValueError):
        return None


def status(game, manifest):
    """{'installed', 'original', 'version', 'data', 'why'} — 파일을 바꾸지 않는다."""
    dst, item = target(game, manifest)
    digest = sha(dst)
    st = read_state(game)
    files_ok = all(bounded(game, f['path']).is_file() and sha(bounded(game, f['path'])) == f['sha256']
                   for f in manifest['files'])
    installed = digest == item['after'] and files_ok
    return {'installed': installed, 'original': digest == item['before'],
            'version': (st or {}).get('version', '') if installed else '', 'data': digest,
            'why': '같은 한글패치가 설치되어 있습니다.' if installed else
                   '원본 게임 확인 완료' if digest == item['before'] else
                   '이 한글패치가 아는 data.win 이 아닙니다(다른 게임 버전이거나 다른 패치). 기존 패치를 제거하고 Steam 파일 무결성 검사를 먼저 진행하세요.'}


def signed(data):
    value = int.from_bytes(data, 'little')
    return -(value & ((1 << 63) - 1)) if value & (1 << 63) else value


def bspatch(old, patch):
    if patch[:8] != b'BSDIFF40':
        raise ValueError('패치 형식 오류')
    nc, nd, size = [signed(patch[i:i + 8]) for i in (8, 16, 24)]
    if min(nc, nd, size) < 0 or size > 512 * 1024 * 1024 or 32 + nc + nd > len(patch):
        raise ValueError('패치 크기 오류')
    control = bz2.decompress(patch[32:32 + nc])
    diff = bz2.decompress(patch[32 + nc:32 + nc + nd])
    extra = bz2.decompress(patch[32 + nc + nd:])
    output = bytearray(size)
    op = np = dp = ep = 0
    if len(control) % 24:
        raise ValueError('패치 제어 데이터 오류')
    for pos in range(0, len(control), 24):
        x, y, z = [signed(control[i:i + 8]) for i in (pos, pos + 8, pos + 16)]
        if min(x, y) < 0 or np + x + y > size or dp + x > len(diff) or ep + y > len(extra):
            raise ValueError('패치 범위 오류')
        block = diff[dp:dp + x]
        if 0 <= op and op + x <= len(old):
            source = old[op:op + x]
            output[np:np + x] = bytes((a + b) & 255 for a, b in zip(source, block)) if any(block) else source
        else:
            output[np:np + x] = block
            lo, hi = max(0, -op), min(x, len(old) - op)
            for i in range(lo, hi):
                output[np + i] = (output[np + i] + old[op + i]) & 255
        np += x
        op += x
        dp += x
        output[np:np + y] = extra[ep:ep + y]
        np += y
        ep += y
        op += z
    if np != size:
        raise ValueError('패치 결과 길이 오류')
    return output


def atomic_write(dst, data, prefix='faith-ko-'):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=prefix, suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, dst)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def apply_patch(game, here, manifest):
    """설치. 성공 0, 실패는 ValueError(게임 파일은 그대로)."""
    game, here = Path(game).resolve(), Path(here).resolve()
    dst, item = target(game, manifest)
    current = sha(dst)
    backup = bounded(game, BACKUP_DIR + '/' + item['path'])
    if current not in (item['before'], item['after']):
        raise ValueError(status(game, manifest)['why'])
    if current == item['after'] and not (backup.is_file() and sha(backup) == item['before']):
        raise ValueError('한글 data.win 이 있지만 원본 백업이 없습니다. Steam 파일 무결성 검사로 원본을 되돌린 뒤 다시 설치하세요.')
    sources = []
    for f in manifest['files']:
        src = bounded(here, f['src'])
        if sha(src) != f['sha256']:
            raise ValueError('내려받은 한글 파일이 손상되었습니다: ' + f['path'])
        sources.append((src, bounded(game, f['path']), f['sha256']))
    print('원본 게임 버전 확인 완료', flush=True)
    if current == item['before']:
        delta = bounded(here, item['delta'])
        if sha(delta) != item['delta_sha256']:
            raise ValueError('내려받은 패치 파일이 손상되었습니다.')
        if backup.exists() and sha(backup) != item['before']:
            raise ValueError('다른 원본 백업(patch_backup/data.win)이 남아 있습니다. 백업 파일을 확인하세요.')
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(dst, backup)
        if sha(backup) != item['before']:
            raise ValueError('원본 백업 검증에 실패했습니다.')
        print('원본 data.win 백업 완료 (patch_backup)', flush=True)
        output = bspatch(dst.read_bytes(), delta.read_bytes())
        if hashlib.sha256(output).hexdigest() != item['after']:
            raise ValueError('패치 결과 검증 실패. 원본 게임은 바뀌지 않았습니다.')
        atomic_write(dst, bytes(output))
        print('한글 data.win 적용·검증 완료 (글꼴·그림·메뉴)', flush=True)
    for src, out, digest in sources:
        atomic_write(out, src.read_bytes())
        if sha(out) != digest:
            raise ValueError('한글 파일 쓰기 검증 실패: ' + out.name)
    print('한글 번역 파일 %d개 넣기 완료' % len(sources), flush=True)
    st = {'version': manifest['version'], 'tr_round': manifest['tr_round'], 'path': item['path'],
          'before': item['before'], 'after': item['after'],
          'files': {f['path']: f['sha256'] for f in manifest['files']}}
    atomic_write(state_path(game), json.dumps(st, ensure_ascii=False, indent=2).encode('utf-8'))
    print('설치 완료. 평소처럼 Steam 에서 게임을 실행하세요.', flush=True)
    return 0


def restore(game, manifest):
    """제거. 돌려준 값 = 지운·되돌린 파일 수. 실패는 ValueError."""
    game = Path(game).resolve()
    dst, item = target(game, manifest)
    backup = bounded(game, BACKUP_DIR + '/' + item['path'])
    ours = [bounded(game, f['path']) for f in manifest['files']]
    st_path = state_path(game)
    current = sha(dst)
    changed = 0
    if current == item['after']:
        if not (backup.is_file() and sha(backup) == item['before']):
            raise ValueError('원본 백업(patch_backup/data.win)이 없거나 달라 되돌리지 못했습니다. Steam 파일 무결성 검사로 복원하세요.')
        temporary = bounded(game, item['path'] + '.hps-restore')
        if temporary.exists():
            temporary.unlink()
        try:
            shutil.copy2(backup, temporary)
            os.replace(temporary, dst)
        finally:
            if temporary.exists():
                temporary.unlink()
        if sha(dst) != item['before']:
            raise ValueError('원본 복원 검증에 실패했습니다.')
        changed += 1
        print('원본 data.win 복원 완료', flush=True)
    elif current != item['before']:
        raise ValueError('data.win 이 설치 뒤 바뀌어 있어 제거를 멈췄습니다(게임 업데이트일 수 있습니다). Steam 파일 무결성 검사로 확인하세요.')
    for p in ours:
        if p.is_file():
            p.unlink()
            changed += 1
    if backup.is_file() and sha(backup) == item['before']:
        backup.unlink()
        changed += 1
        try:
            backup.parent.rmdir()
        except OSError:
            pass
    if st_path.is_file():
        st_path.unlink()
        changed += 1
    print('한글패치 제거 완료. 원본 게임 파일로 복원했습니다.' if changed else '이미 원본 상태입니다.', flush=True)
    return changed


# ── 덱 설치 규약 명령줄 ──
"""FAITH 한글패치 — 스팀덱 설치 규약(deck/CONTRACT_DECK_SCRIPT.md) 스크립트. 표준 라이브러리만 쓴다.

    python3 deck_install.py --status|--install|--uninstall [--yes] --json --game <게임 폴더> [--steam-root <스팀>]

- 인터넷을 쓰지 않는다. 배포물 안의 차분(patches/data.win.bsdiff)과 KO_*.csv 만 쓴다.
- 게임 폴더 밖을 건드리지 않는다. 실행 옵션은 필요 없다(launch_line 빈 문자열).
- 실제 적용·제거는 같은 폴더의 applier.py(윈도우 설치 마법사와 같은 코드)가 한다.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def load():
    # 배포물의 deck_install.py 는 make_package.py 가 applier.py 를 앞에 붙여 만든 한 파일이다 — 플러그인은 제거 때
    # <게임>/.hangulpatchstudio/ 에 남긴 이 스크립트와 manifest.json 사본만으로 돌린다(applier.py 는 사본에 없다).
    if 'apply_patch' in globals():
        return sys.modules[__name__]
    spec = importlib.util.spec_from_file_location('faith_ko_applier', HERE / 'applier.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def say(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False), flush=True)
    sys.exit(code)


def main():
    try:  # 플러그인은 표준출력을 UTF-8 로 읽는다 — 로케일이 C·cp949 여도 한글 로그·JSON 이 깨지지 않게
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass
    a = argparse.ArgumentParser()
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument('--status', action='store_true')
    g.add_argument('--install', action='store_true')
    g.add_argument('--uninstall', action='store_true')
    a.add_argument('--yes', action='store_true')
    a.add_argument('--json', action='store_true')
    a.add_argument('--game', required=True)
    a.add_argument('--steam-root', default='')
    args, _unknown = a.parse_known_args()  # 모르는 인자는 무시한다(규약 2.2)
    game = Path(args.game)
    manifest = json.loads((HERE / 'manifest.json').read_text('utf-8'))
    ap = load()
    if args.status:
        try:
            st = ap.status(game, manifest)
        except (OSError, ValueError) as exc:
            say({'ok': True, 'installed': False, 'version': '', 'blocked': str(exc),
                 'code': 'needs_proton' if '리눅스판' in str(exc) else '', 'notes': []})
        blocked = '' if st['installed'] or st['original'] else st['why']
        say({'ok': True, 'installed': st['installed'], 'version': st['version'], 'blocked': blocked, 'code': '', 'notes': []})
    if args.install:
        try:
            print('@hps progress 10 원본 확인 중', flush=True)
            ap.apply_patch(game, HERE, manifest)
            print('@hps progress 95 설치 확인 중', flush=True)
            st = ap.status(game, manifest)
            if not st['installed']:
                raise ValueError('설치 뒤 확인에 실패했습니다.')
        except (OSError, ValueError) as exc:
            say({'ok': False, 'error': str(exc), 'code': 'needs_proton' if '리눅스판' in str(exc) else ''}, 1)
        item = manifest['targets'][0]
        files = [{'path': item['path'], 'before': item['before'], 'after': item['after'],
                  'backup': ap.BACKUP_DIR + '/' + item['path'], 'on_change': 'stop'}]
        files += [{'path': f['path'], 'before': None, 'after': f['sha256']} for f in manifest['files']]
        say({'ok': True, 'launch_line': '',
             'notes': ['게임 설정 → 언어의 글자 항목이 한국어로 표시됩니다.'],
             'warnings': [],
             'receipt': {'markers': [ap.STATE], 'files': files, 'cleanup': [ap.STATE]}})
    try:
        removed = ap.restore(game, manifest)
    except (OSError, ValueError) as exc:
        say({'ok': False, 'error': str(exc), 'code': ''}, 1)
    say({'ok': True, 'removed': removed, 'notes': [], 'warnings': []})


if __name__ == '__main__':
    main()
