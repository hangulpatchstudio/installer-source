"""Tales from the Borderlands 한글패치 적용기 — 표준 라이브러리만 쓴다(윈도우 설치 마법사·스팀덱 deck_install.py 공용).

하는 일 (program/build_patch.py 가 만든 파일을 그대로 넣는다 — 원본 게임 파일은 하나도 고치지 않는다)
- 게임의 archives 폴더에 한글 묶음 9개(Borderlands_pc_HPSKorean_*.ttarch2)와 등록 파일 1개(_resdesc_50_HPSKorean.lua)를 더한다.
  게임은 _resdesc_50_*.lua 를 모두 읽어 세트를 등록하고, 우리 세트가 원래 세트 안에 더 높은 우선순위로 붙어 같은 이름의
  대사·글꼴 파일을 한글판으로 덮는다.
- 덮는 원작 묶음(Borderlands_pc_*_data.ttarch2 9개)이 이 패치를 만든 판과 같은지 먼저 해시로 확인한다.
- 설치 기록: 게임 폴더의 talesborderlands-ko-install.json — 제거할 때 이것으로 우리 파일만 지운다.
제거하면 우리가 넣은 파일과 설치 기록만 지운다. 세이브·설정 파일은 건드리지 않는다.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile

STATE = 'talesborderlands-ko-install.json'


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


def archives_dir(game):
    """게임의 archives 폴더(이름은 대소문자를 가리지 않고 찾는다 — 스팀덱은 대소문자를 가린다)."""
    game = Path(game).resolve()
    for name in ('archives', 'Archives'):
        if (game / name).is_dir():
            return name
    try:
        for p in game.iterdir():
            if p.is_dir() and p.name.lower() == 'archives':
                return p.name
    except OSError:
        pass
    return None


def check_game(game):
    """테일즈 프롬 더 보더랜드 게임 폴더인지. 아니면 ValueError. archives 폴더 이름을 돌려준다."""
    game = Path(game).resolve()
    arch = archives_dir(game)
    if not (game / 'Borderlands.exe').is_file() or not arch or not (game / arch / '_resdesc_50_Project.lua').is_file():
        raise ValueError('Borderlands.exe 와 archives 폴더가 있는 Tales from the Borderlands 게임 폴더를 골라 주세요.')
    return arch


def state_path(game):
    return bounded(game, STATE)


def read_state(game):
    p = state_path(game)
    try:
        return json.loads(p.read_text('utf-8')) if p.is_file() else None
    except (OSError, ValueError):
        return None


def originals_ok(game, arch, manifest):
    """덮는 원작 묶음이 이 패치를 만든 판과 같은가. (맞음, 다른 파일 목록)"""
    bad = []
    for o in manifest['originals']:
        p = bounded(game, arch + '/' + o['name'])
        if not p.is_file() or p.stat().st_size != o['size'] or sha(p) != o['sha256']:
            bad.append(o['name'])
    return not bad, bad


def status(game, manifest):
    """{'installed', 'original', 'version', 'why'} — 파일을 바꾸지 않는다."""
    arch = check_game(game)
    ours = [(bounded(game, arch + '/' + f['name']), f['sha256']) for f in manifest['files']]
    present = [p for p, _ in ours if p.is_file()]
    installed = len(present) == len(ours) and all(sha(p) == d for p, d in ours)
    ok, bad = originals_ok(game, arch, manifest)
    st = read_state(game)
    if installed:
        why = '같은 한글패치가 설치되어 있습니다.'
    elif present:
        why = '다른 버전의 한글패치 파일이 있습니다. 설치하면 이번 버전으로 바꿉니다.'
    elif ok:
        why = '원본 게임 확인 완료'
    else:
        why = ('게임 파일이 이 한글패치가 아는 버전과 다릅니다(' + ', '.join(bad[:3]) + (' 외' if len(bad) > 3 else '') +
               '). Steam 에서 게임을 최신으로 업데이트하고 파일 무결성 검사를 한 뒤 다시 시도해 주세요.')
    return {'installed': installed, 'original': ok, 'version': (st or {}).get('version', '') if installed else '', 'why': why}


def atomic_write(dst, data, prefix='tftb-ko-'):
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


def atomic_copy(src, dst, prefix='tftb-ko-'):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=prefix, suffix='.tmp', delete=False) as out, Path(src).open('rb') as inp:
            temporary = Path(out.name)
            for chunk in iter(lambda: inp.read(1 << 20), b''):
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, dst)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def apply_patch(game, here, manifest):
    """설치. 성공 0, 실패는 ValueError(설치 전 상태로 남는다 — 새 파일만 쓰므로 원본은 그대로)."""
    game, here = Path(game).resolve(), Path(here).resolve()
    arch = check_game(game)
    ok, bad = originals_ok(game, arch, manifest)
    if not ok:
        raise ValueError(status(game, manifest)['why'])
    print('원본 게임 버전 확인 완료', flush=True)
    sources = []
    for f in manifest['files']:
        src = bounded(here, f['src'])
        if not src.is_file() or sha(src) != f['sha256']:
            raise ValueError('내려받은 한글 파일이 손상되었습니다: ' + f['name'])
        sources.append((src, bounded(game, arch + '/' + f['name']), f['sha256']))
    # 지난 버전이 넣은 파일 중 이번 버전에 없는 것은 지운다(이름이 바뀐 묶음이 남아 두 번 덮지 않게)
    st = read_state(game)
    keep = {f['name'] for f in manifest['files']}
    for name in (st or {}).get('files', {}):
        if name not in keep:
            p = bounded(game, arch + '/' + name)
            if p.is_file():
                p.unlink()
    for i, (src, out, digest) in enumerate(sources, 1):
        atomic_copy(src, out)
        if sha(out) != digest:
            raise ValueError('한글 파일 쓰기 검증 실패: ' + out.name)
        print('한글 파일 넣기 %d/%d: %s' % (i, len(sources), out.name), flush=True)
    record = {'version': manifest['version'], 'tr_round': manifest['tr_round'], 'archives': arch,
              'files': {f['name']: f['sha256'] for f in manifest['files']}}
    atomic_write(state_path(game), json.dumps(record, ensure_ascii=False, indent=2).encode('utf-8'))
    print('설치 완료. 평소처럼 Steam 에서 게임을 실행하세요.', flush=True)
    return 0


def restore(game, manifest):
    """제거. 돌려준 값 = 지운 파일 수. 우리가 넣은 이름의 파일만 지운다(원본 파일은 건드리지 않는다)."""
    game = Path(game).resolve()
    arch = check_game(game)
    st = read_state(game)
    names = set((st or {}).get('files', {})) | {f['name'] for f in manifest['files']}
    removed = 0
    for name in sorted(names):
        if not (name.startswith('Borderlands_pc_HPSKorean_') or name.startswith('_resdesc_50_HPSKorean')):
            continue                                  # 기록이 깨졌어도 우리 이름이 아닌 파일은 지우지 않는다
        p = bounded(game, arch + '/' + name)
        if p.is_file():
            p.unlink()
            removed += 1
    sp = state_path(game)
    if sp.is_file():
        sp.unlink()
        removed += 1
    print('한글패치 제거 완료. 원본 게임 상태로 돌아갔습니다.' if removed else '이미 원본 상태입니다.', flush=True)
    return removed


# ── 덱 설치 규약 명령줄 ──
"""Tales from the Borderlands 한글패치 — 스팀덱 설치 규약(deck/CONTRACT_DECK_SCRIPT.md) 스크립트. 표준 라이브러리만 쓴다.

    python3 deck_install.py --status|--install|--uninstall [--yes] --json --game <게임 폴더> [--steam-root <스팀>]

- 인터넷을 쓰지 않는다. 배포물 안의 files/ 만 게임 archives 폴더에 더한다(원본 파일은 고치지 않는다).
- 게임 폴더 밖을 건드리지 않는다. 실행 옵션은 필요 없다(launch_line 빈 문자열).
- 실제 적용·제거는 applier.py(윈도우 설치 마법사와 같은 코드)가 한다.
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
    spec = importlib.util.spec_from_file_location('tftb_ko_applier', HERE / 'applier.py')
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
            say({'ok': True, 'installed': False, 'version': '', 'blocked': str(exc), 'code': '', 'notes': []})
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
            say({'ok': False, 'error': str(exc), 'code': ''}, 1)
        arch = ap.check_game(game)
        files = [{'path': arch + '/' + f['name'], 'before': None, 'after': f['sha256']} for f in manifest['files']]
        say({'ok': True, 'launch_line': '',
             'notes': ['게임을 켜면 바로 한국어로 나옵니다(자막도 처음부터 켜집니다).'],
             'warnings': [],
             'receipt': {'markers': [ap.STATE], 'files': files, 'cleanup': [ap.STATE]}})
    try:
        removed = ap.restore(game, manifest)
    except (OSError, ValueError) as exc:
        say({'ok': False, 'error': str(exc), 'code': ''}, 1)
    say({'ok': True, 'removed': removed, 'notes': [], 'warnings': []})


if __name__ == '__main__':
    main()
