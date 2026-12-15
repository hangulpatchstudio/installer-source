"""Validated additive installation, rollback and hash-guarded removal."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile
EXE='QueensDomain-Win64-Shipping.exe'
RECORD='_HPS_QueensDomain/installed.json'
VERSION='20261215_02'

def sha(data): return hashlib.sha256(data).hexdigest()
def running():
    if os.name!='nt':return False
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq '+EXE,'/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
    return ('"'+EXE+'"').encode() in r.stdout
def safe(game,rel):
    p=PurePosixPath(rel)
    if p.is_absolute() or not p.parts or '..' in p.parts or ':' in rel or '\\' in rel:raise ValueError('배포물 경로 검사에 실패했습니다.')
    dest=(game/Path(*p.parts)).resolve()
    if not dest.is_relative_to(game) or dest==game:raise ValueError('게임 폴더 밖의 경로입니다.')
    return dest
def allowed(rel):
    # Continue recognizing flat 3.0.1 receipts during upgrades.
    new_root = 'QueensDomain/Binaries/Win64/ue4ss/'
    if rel.startswith(new_root):
        return rel[len(new_root):] in (
            'UE4SS.dll', 'UE4SS-settings.ini', 'Mods/mods.txt',
            'Mods/HPSKorean/Scripts/main.lua',
        )
    return rel in ('QueensDomain/Content/Paks/QueensDomain-HangulPatchStudio_P.pak','QueensDomain/Binaries/Win64/UE4SS.dll','QueensDomain/Binaries/Win64/dwmapi.dll','QueensDomain/Binaries/Win64/UE4SS-settings.ini','QueensDomain/Binaries/Win64/Mods/mods.txt','QueensDomain/Binaries/Win64/Mods/HPSKorean/Scripts/main.lua') or rel.startswith('_HPS_QueensDomain/licenses/')
def validate_game(game):
    game=Path(game).resolve()
    if not (game/'QueensDomain.exe').is_file() or not (game/'QueensDomain/Content/Paks/QueensDomain-WindowsNoEditor.pak').is_file():raise ValueError('QueensDomain.exe가 있는 게임 설치 폴더를 선택해 주세요.')
    if running():raise ValueError('게임을 완전히 종료한 뒤 다시 설치해 주세요.')
    return game
def record(game):
    p=safe(game,RECORD)
    data=json.loads(p.read_text('utf-8')) if p.exists() else {'files':{}}
    for rel,h in data['files'].items():
        safe(game,rel)
        if not allowed(rel) or rel==RECORD or not isinstance(h,str) or len(h)!=64:raise ValueError('설치 기록이 손상되었습니다.')
    return data
def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.hps-queens-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,p)
    finally:
        if Path(tmp).exists():Path(tmp).unlink()
def install(game,payload,log=lambda s:None,fail_after=None):
    game=validate_game(game);old=record(game);staged={};owned={}
    if any(safe(game, p).is_file() and p not in old['files'] for p in ('QueensDomain/Binaries/Win64/UE4SS.dll', 'QueensDomain/Binaries/Win64/ue4ss/UE4SS.dll')):raise ValueError('기존 UE4SS가 있어 설치를 중단했습니다. 다른 모드 구성을 먼저 확인해 주세요.')
    with zipfile.ZipFile(payload) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('중복된 배포 경로입니다.')
        man=json.loads(z.read('manifest.json'))
        if set(names)!={'manifest.json',*man['files']}:raise ValueError('배포물 목록이 다릅니다.')
        for rel,h in man['files'].items():
            if not allowed(rel) or rel==RECORD:raise ValueError('허용하지 않는 배포 경로입니다.')
            dest=safe(game,rel);data=z.read(rel)
            if sha(data)!=h:raise ValueError('설치 자료가 손상되었습니다: '+rel)
            current=sha(dest.read_bytes()) if dest.exists() else None
            previous=old['files'].get(rel)
            if current is not None and current not in (h,previous):raise ValueError('다른 패치 또는 수정된 파일과 충돌합니다: '+rel)
            # Foreign identical loader files are shared, never owned or removed.
            if current is None or previous is not None:owned[rel]=h
            if current!=h:staged[rel]=data
    # Preserve old ownership for unchanged files, remove obsolete owned files only by hash.
    obsolete={r for r,h in old['files'].items() if r not in man['files'] and safe(game,r).is_file() and sha(safe(game,r).read_bytes())==h}
    changes={**staged,**{r:None for r in obsolete}}
    receipt={'version':man['version'],'tr_round':man['tr_round'],'images':man['images'],'files':owned,'original_assets_modified':False}
    changes[RECORD]=json.dumps(receipt,ensure_ascii=False,indent=1).encode('utf-8')
    backups={};written=[]
    try:
        for rel,data in changes.items():
            dest=safe(game,rel);backups[rel]=dest.read_bytes() if dest.exists() else None
            written.append(rel)
            if data is None:dest.unlink()
            else:atomic(dest,data)
            if fail_after is not None and len(written)>=fail_after:raise OSError('Injected write failure')
        for rel,h in man['files'].items():
            if sha(safe(game,rel).read_bytes())!=h:raise ValueError('설치 후 해시가 다릅니다: '+rel)
    except BaseException:
        for rel in reversed(written):
            dest=safe(game,rel)
            if backups[rel] is None:dest.unlink(missing_ok=True)
            else:atomic(dest,backups[rel])
        raise
    log('설치 완료 — 6차 검수 번역 · 함렛 글꼴 · 모든 이미지 원문 유지')
    return receipt
def uninstall(game,log=lambda s:None):
    game=validate_game(game);p=safe(game,RECORD)
    if not p.exists():raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    data=record(game);kept={}
    for rel,h in data['files'].items():
        dest=safe(game,rel)
        if dest.is_file():
            if sha(dest.read_bytes())==h:dest.unlink()
            else:kept[rel]=h;log('수정된 파일 보존: '+rel)
    if kept:
        data['files']=kept;atomic(p,json.dumps(data,ensure_ascii=False,indent=1).encode('utf-8'))
    else:p.unlink()
    log('패치 제거 완료. 저장 데이터와 다른 모드는 보존했습니다.')
    return {'preserved_modified':list(kept)}


import pathlib,sys,argparse,json
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def main():
 p=argparse.ArgumentParser();p.add_argument('--game',required=True);p.add_argument('--status',action='store_true');p.add_argument('--install',action='store_true');p.add_argument('--uninstall',action='store_true');p.add_argument('--yes',action='store_true');p.add_argument('--json',action='store_true');args,_=p.parse_known_args()
 game=pathlib.Path(args.game).resolve()
 try:
  if args.status:
   validate_game(game);r=record(game);answer={'ok':True,'installed':bool(r['files']),'version':r.get('version',''),'blocked':'','code':''}
  elif args.install:
   assert args.yes,'--yes required';r=install(game,HERE/'payload.zip')
   answer={'ok':True,'launch_line':'WINEDLLOVERRIDES="dwmapi=n,b" %command%','notes':['이미지는 원문을 유지합니다.'],'receipt':{'markers':[RECORD],'files':[{'path':path,'after':h,'on_change':'keep'} for path,h in r['files'].items()],'cleanup':[RECORD]}}
  elif args.uninstall:
   assert args.yes,'--yes required';r=uninstall(game);answer={'ok':True,'warnings':['수정된 파일을 보존했습니다: '+x for x in r['preserved_modified']]}
  else:raise ValueError('status/install/uninstall required')
 except Exception as ex:answer={'ok':False,'code':'install_error','error':str(ex),'blocked':str(ex)}
 print(json.dumps(answer,ensure_ascii=False));return 0 if answer['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
