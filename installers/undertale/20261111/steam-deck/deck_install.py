"""UNDERTALE binary-delta installer; standard library only, including on Decky."""
import bz2
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

STATE = 'undertale-ko-install.json'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def bounded(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if path == root or not path.is_relative_to(root):
        raise ValueError('게임 폴더 밖의 경로입니다.')
    return path

def target(game, manifest):
    game = Path(game).resolve()
    for item in manifest['targets']:
        path = bounded(game, item['path'])
        if path.is_file():
            return path, item
    raise ValueError('지원되는 UNDERTALE 게임 데이터가 없습니다. 게임 설치 폴더를 확인하세요.')

def signed(data):
    value = int.from_bytes(data, 'little')
    return -(value & ((1 << 63)-1)) if value & (1 << 63) else value

def bspatch(old, patch):
    if patch[:8] != b'BSDIFF40':
        raise ValueError('패치 형식 오류')
    nc, nd, size = [signed(patch[i:i+8]) for i in (8, 16, 24)]
    if min(nc, nd, size) < 0 or size > 512*1024*1024 or 32+nc+nd > len(patch):
        raise ValueError('패치 크기 오류')
    control = bz2.decompress(patch[32:32+nc])
    diff = bz2.decompress(patch[32+nc:32+nc+nd])
    extra = bz2.decompress(patch[32+nc+nd:])
    output = bytearray(size)
    op = np = dp = ep = 0
    if len(control) % 24:
        raise ValueError('패치 제어 데이터 오류')
    for pos in range(0, len(control), 24):
        x, y, z = [signed(control[i:i+8]) for i in (pos, pos+8, pos+16)]
        if min(x,y) < 0 or np+x+y > size or dp+x > len(diff) or ep+y > len(extra):
            raise ValueError('패치 범위 오류')
        block = diff[dp:dp+x]
        if 0 <= op and op+x <= len(old):
            source = old[op:op+x]
            output[np:np+x] = bytes((a+b)&255 for a,b in zip(source, block)) if any(block) else source
        else:
            output[np:np+x] = block
            lo, hi = max(0,-op), min(x,len(old)-op)
            for i in range(lo,hi):
                output[np+i] = (output[np+i]+old[op+i])&255
        np += x; op += x; dp += x
        output[np:np+y] = extra[ep:ep+y]
        np += y; ep += y; op += z
    if np != size:
        raise ValueError('패치 결과 길이 오류')
    return output

def apply_patch(game, here, manifest):
    game, here = Path(game).resolve(), Path(here).resolve()
    dst, item = target(game, manifest)
    current = sha(dst)
    if current == item['after']:
        print('이미 같은 한글패치가 설치되어 있습니다.')
        return 0
    if current != item['before']:
        raise ValueError('기존 한글패치 또는 다른 게임 버전입니다. 기존 패치를 제거하고 Steam 파일 무결성 검사 후 설치하세요.')
    patch_path = bounded(here, item['delta'])
    if sha(patch_path) != item['delta_sha256']:
        raise ValueError('내려받은 패치 파일이 손상되었습니다.')
    print('원본 게임 버전 확인 완료', flush=True)
    backup = bounded(game, 'patch_backup/'+item['path'])
    if backup.exists() and sha(backup) != item['before']:
        raise ValueError('다른 원본 백업이 남아 있습니다. 백업 파일을 확인하세요.')
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        shutil.copy2(dst, backup)
    if sha(backup) != item['before']:
        raise ValueError('원본 백업 검증에 실패했습니다.')
    print('원본 게임 파일 백업 완료', flush=True)
    output = bspatch(dst.read_bytes(), patch_path.read_bytes())
    if hashlib.sha256(output).hexdigest() != item['after']:
        raise ValueError('패치 결과 검증 실패. 원본 게임은 바뀌지 않았습니다.')
    print('한글 번역과 Neo둥근모 적용·검증 완료', flush=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=dst.parent, prefix='undertale-ko-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(output)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, dst)
        state = {'version':manifest['version'], 'path':item['path'], 'before':item['before'], 'after':item['after']}
        bounded(game, STATE).write_text(json.dumps(state, indent=2), encoding='utf-8')
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    print('설치 완료. 평소처럼 게임을 실행하세요.', flush=True)
    return 0

def restore(game, manifest):
    game = Path(game).resolve()
    dst, item = target(game, manifest)
    if sha(dst) == item['before']:
        print('이미 원본 상태입니다.')
        return 0
    state_path = bounded(game, STATE)
    if not state_path.is_file():
        raise ValueError('이 설치 마법사의 설치 기록이 없습니다. Steam 파일 무결성 검사로 복원하세요.')
    state = json.loads(state_path.read_text('utf-8'))
    backup = bounded(game, 'patch_backup/'+item['path'])
    if state['path'] != item['path'] or sha(dst) != state['after'] or sha(backup) != state['before']:
        raise ValueError('설치 후 변경된 파일이 있어 복원을 멈췄습니다.')
    temporary = bounded(game, item['path']+'.hps-restore')
    if temporary.exists():
        raise ValueError('이전 복원 임시 파일이 남아 있습니다.')
    try:
        shutil.copy2(backup, temporary)
        os.replace(temporary, dst)
    finally:
        if temporary.exists(): temporary.unlink()
    state_path.unlink()
    print('기존 한글패치 제거 완료. 원본 게임 파일로 복원했습니다.')
    return 0

# Appended after the existing standard-library applier when packaging.
# 20261110_02·20261111 라이브 (Claude Opus 5.5): 우리 한글패치의 옛 버전이 깔린 덱에서 플러그인 [업데이트]가
# "기존 패치를 먼저 제거하세요."로 막히던 것을 고쳤다. 플러그인은 업데이트 때 옛 패치를 먼저 지우지 않고
# 새 배포물의 이 스크립트를 바로 부른다. 그래서 옛 버전이 깔려 있으면 이 스크립트가 먼저 원본으로 되돌린 뒤 넣는다.
# 옛 버전으로 보는 조건(셋 다): 설치 기록(undertale-ko-install.json)의 원본 해시가 이 배포의 원본과 같고,
# 지금 data.win 이 그 기록의 '설치 후' 해시이고, 원본 백업(patch_backup/data.win)이 원본 해시다.
# 하나라도 어긋나면 예전처럼 막는다(다른 모드·게임 버전은 건드리지 않는다).
def previous_install(game, item):
 statepath=bounded(game,STATE);backup=bounded(game,'patch_backup/'+item['path'])
 if not statepath.is_file() or not backup.is_file():return None
 try:state=json.loads(statepath.read_text('utf-8'))
 except (ValueError,OSError):return None
 dst=bounded(game,item['path'])
 if state.get('path')!=item['path'] or state.get('before')!=item['before'] or state.get('after') in (None,item['before'],item['after']):return None
 if sha(dst)!=state['after'] or sha(backup)!=item['before']:return None
 return state

if __name__ == '__main__':
 import argparse,sys
 parser=argparse.ArgumentParser()
 actions=parser.add_mutually_exclusive_group(required=True)
 for action in ['status','install','uninstall']:actions.add_argument('--'+action,action='store_true')
 parser.add_argument('--game',required=True);parser.add_argument('--json',action='store_true');parser.add_argument('--yes',action='store_true');parser.add_argument('--steam-root')
 args,_=parser.parse_known_args();game=Path(args.game).resolve();here=Path(__file__).resolve().parent
 try:
  manifest=json.loads((here/'manifest.json').read_text('utf-8'))
  if not (game/'data.win').is_file():
   result={'ok':False,'code':'needs_proton','error':'Steam 호환성에서 Proton을 선택해 Windows판을 설치한 뒤 다시 시도하세요.'}
  else:
   dst,item=target(game,manifest);current=sha(dst);statepath=bounded(game,STATE)
   old=None if current in (item['before'],item['after']) else previous_install(game,item)
   ok_state=current in (item['before'],item['after']) or old is not None
   if args.status:
    notes=['이전 한글패치 %s 이(가) 설치되어 있습니다. 설치하면 원본으로 되돌린 뒤 새 버전을 넣습니다.'%old.get('version','')] if old else []
    result={'ok':True,'installed':statepath.exists() and current==item['after'],'version':manifest['version'],'blocked':'' if ok_state else '기존 패치를 먼저 제거하세요.','code':'' if ok_state else 'other_mod','notes':notes}
   elif not args.yes:raise ValueError('--yes가 필요합니다.')
   elif args.install:
    upgraded_from=None
    if old is not None:
     # 옛 버전의 원본 백업은 우리가 만든 것이다 — 제거 때 함께 지우도록 '미리 있던 백업'으로 치지 않는다.
     restore(game,manifest);upgraded_from=old.get('version')
     if sha(dst)!=item['before']:raise ValueError('이전 한글패치를 원본으로 되돌리지 못했습니다.')
     had_backup=False
    else:
     had_backup=bounded(game,'patch_backup/data.win').exists()
    apply_patch(game,here,manifest)
    state=json.loads(statepath.read_text('utf-8'))
    state.setdefault('preexisting_backup',had_backup)
    if upgraded_from:state['upgraded_from']=upgraded_from
    statepath.write_text(json.dumps(state,indent=2),encoding='utf-8')
    notes=['한국어가 자동 적용됩니다.']
    if upgraded_from:notes.insert(0,'이전 한글패치 %s 을(를) 원본으로 되돌린 뒤 새 버전을 넣었습니다.'%upgraded_from)
    result={'ok':True,'launch_line':'','notes':notes,'warnings':[],'receipt':{'markers':[STATE],'files':[{'path':'data.win','before':item['before'],'after':item['after'],'backup':'patch_backup/data.win','on_change':'stop'}],'cleanup':[STATE]}}
   else:
    state=json.loads(statepath.read_text('utf-8')) if statepath.exists() else {}
    restore(game,manifest)
    backup=bounded(game,'patch_backup/data.win')
    if state and not state.get('preexisting_backup',True) and backup.exists() and sha(backup)==item['before'] and sha(dst)==item['before']:
     backup.unlink()
     if not any(backup.parent.iterdir()):backup.parent.rmdir()
    result={'ok':True,'removed':1,'notes':['원본으로 복원했습니다.'],'warnings':[]}
 except Exception as e:result={'ok':False,'error':str(e),'code':'install_error'}
 print(json.dumps(result,ensure_ascii=False));sys.exit(0 if result['ok'] else 1)
