"""Pale Beyond Decky adapter. Standard library only; game folder writes only.

Installs the same frozen payload as the Windows installer without executing Wine.
Decky owns launch options and copies this script plus manifest.json for removal.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
RECORD = 'BepInEx/plugins/PaleBeyond.Korean/installed_manifest.json'
EXE = 'The Pale Beyond.exe'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def target(game, rel):
    parts = PurePosixPath(rel).parts
    if not parts or '..' in parts or rel.startswith('/') or ':' in rel or '\\' in rel:
        raise ValueError('게임 폴더 밖의 경로를 사용할 수 없습니다: ' + rel)
    dest = game.joinpath(*parts)
    if not dest.resolve().is_relative_to(game) or any(p.is_symlink() for p in [dest, *dest.parents] if p != game and p.is_relative_to(game)):
        raise ValueError('심볼릭 링크 또는 게임 폴더 밖의 경로입니다: ' + rel)
    return dest


def atomic(dest, data):
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.palebeyond-', dir=dest.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
        os.replace(name, dest)
    finally:
        Path(name).unlink(missing_ok=True)


def validate(game):
    if not target(game, EXE).is_file() or not target(game, 'The Pale Beyond_Data/Managed/Ink-Libraries.dll').is_file():
        raise ValueError('The Pale Beyond Windows판 설치 폴더가 아닙니다. Steam에서 Proton 호환성을 선택해 주세요.')


def record(game, manifest):
    path = target(game, RECORD)
    if not path.exists():
        return {'files': {}}
    old = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(old.get('files'), dict):
        raise ValueError('기존 설치 기록이 올바르지 않습니다.')
    for rel, digest in old['files'].items():
        target(game, rel)
        if rel not in manifest['payload_files'] or not isinstance(digest, str) or len(digest) != 64:
            raise ValueError('기존 설치 기록에 이 배포물이 관리하지 않는 파일이 있습니다: ' + rel)
    return old


def check_running(game):
    # Decky also checks Steam running state before invoking this adapter.
    for proc in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args = proc.read_bytes().split(b'\0')
            if any(arg.replace(b'\\', b'/').split(b'/')[-1].decode(errors='replace') == EXE for arg in args):
                raise ValueError('게임을 완전히 종료한 뒤 설치·제거해 주세요.')
        except (OSError, PermissionError):
            continue


def install(game, manifest):
    check_running(game)
    old = record(game, manifest)
    oldfiles = old['files']
    payload = (HERE / 'payload.zip').read_bytes()
    if sha(payload) != manifest['payload_sha256']:
        raise ValueError('배포물 payload.zip 해시가 일치하지 않습니다.')
    staged = {}
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = [i.filename for i in archive.infolist() if not i.is_dir()]
        if len(names) != len(set(names)) or set(names) != set(manifest['payload_files']):
            raise ValueError('배포물 파일 목록이 일치하지 않습니다.')
        for rel in names:
            dest = target(game, rel)
            data = archive.read(rel)
            digest = sha(data)
            if digest != manifest['payload_files'][rel]:
                raise ValueError('배포물 파일 해시가 일치하지 않습니다: ' + rel)
            if dest.exists():
                current = sha(dest.read_bytes())
                if rel not in oldfiles:
                    if current == digest:
                        continue  # Identical pre-existing loader remains unowned.
                    raise ValueError('기존 모드 파일과 충돌합니다: ' + rel)
                if current not in (oldfiles[rel], digest):
                    raise ValueError('설치 후 수정된 파일을 보존했습니다: ' + rel)
            staged[rel] = data
    owned = {**oldfiles, **{rel: sha(data) for rel, data in staged.items()}}
    installed = {'version': manifest['version'], 'files': owned, 'original_assets_modified': False}
    staged[RECORD] = (json.dumps(installed, ensure_ascii=False, indent=1) + '\n').encode('utf-8')
    before = {rel: target(game, rel).read_bytes() if target(game, rel).exists() else None for rel in staged}
    written = []
    try:
        for n, (rel, data) in enumerate(staged.items(), 1):
            atomic(target(game, rel), data)
            written.append(rel)
            print('@hps progress %d 한글패치 파일 적용 중' % (n * 100 // len(staged)), flush=True)
    except BaseException:
        for rel in reversed(written):
            if before[rel] is None:
                target(game, rel).unlink(missing_ok=True)
            else:
                atomic(target(game, rel), before[rel])
        raise
    files = [{'path': rel, 'before': None, 'after': digest, 'on_change': 'stop'} for rel, digest in owned.items()]
    files.append({'path': RECORD, 'before': None, 'after': sha(staged[RECORD]), 'on_change': 'stop'})
    return {'ok': True, 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
            'notes': ['2차 검수 번역과 한국어 이미지 12장을 설치했습니다.'], 'warnings': [],
            'receipt': {'markers': [RECORD], 'files': files, 'cleanup': []}}


def uninstall(game, manifest):
    check_running(game)
    old = record(game, manifest)
    contents = {}
    for rel, digest in old['files'].items():
        p = target(game, rel)
        if p.exists():
            data = p.read_bytes()
            if sha(data) != digest:
                raise ValueError('설치 후 수정된 파일이 있어 제거하지 않았습니다: ' + rel)
            contents[rel] = data
    rec = target(game, RECORD)
    if rec.exists():
        contents[RECORD] = rec.read_bytes()
    removed = []
    try:
        for rel in contents:
            target(game, rel).unlink()
            removed.append(rel)
    except BaseException:
        for rel in removed:
            atomic(target(game, rel), contents[rel])
        raise
    return {'ok': True, 'removed': len(removed), 'notes': ['한글패치를 제거했습니다. 저장 데이터와 이후 생성된 설정·로그는 보존했습니다.'], 'warnings': []}


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    for action in ('status', 'install', 'uninstall'):
        actions.add_argument('--' + action, action='store_true')
    parser.add_argument('--game', required=True)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--yes', action='store_true')
    args, _ = parser.parse_known_args()
    try:
        game = Path(args.game).resolve()
        manifest = json.loads((HERE / 'manifest.json').read_text(encoding='utf-8'))
        validate(game)
        if args.status:
            old = record(game, manifest)
            # A receipt remains installed even when a file changes: keep removal visible.
            changed = [rel for rel, digest in old['files'].items() if not target(game, rel).is_file() or sha(target(game, rel).read_bytes()) != digest]
            out = {'ok': True, 'installed': target(game, RECORD).exists(), 'version': old.get('version', ''),
                   'blocked': '', 'code': '', 'notes': ['설치 후 변경되거나 누락된 파일: ' + str(len(changed))] if changed else []}
        elif not args.yes:
            raise ValueError('설치·제거에는 --yes가 필요합니다.')
        else:
            out = install(game, manifest) if args.install else uninstall(game, manifest)
    except Exception as exc:
        out = {'ok': False, 'error': str(exc), 'code': 'needs_proton' if 'Windows판' in str(exc) else 'install_failed'}
        if args.status:
            # Unknown state is not "already removed": Decky must retain its receipt.
            out.update(blocked=str(exc))
    print(json.dumps(out, ensure_ascii=False), flush=True)
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
