"""Dressmaker 한글패치 설치·제거 — 추가 파일만 넣고(게임 원본을 덮지 않는다), 실패하면 되돌리고, 제거는 해시가 같은 우리 파일만 지운다.
본보기: tools/probablystolen/installer/engine.py"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile
EXE='Dressmaker.exe'
RECORD='BepInEx/plugins/Dressmaker.Korean/installed_manifest.json'
VERSION=''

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
    return rel in ('BepInEx/plugins/Dressmaker.Korean/translations.json','winhttp.dll','doorstop_config.ini','.doorstop_version') or rel.startswith(('BepInEx/core/','BepInEx/plugins/Dressmaker.Korean/','BepInEx/patchers/'))
def validate_game(game):
    game=Path(game).resolve()
    if not (game/EXE).is_file() or not (game/'Dressmaker_Data/Managed/Assembly-CSharp.dll').is_file():raise ValueError('Dressmaker.exe가 있는 게임 설치 폴더를 선택해 주세요.')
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
    fd,tmp=tempfile.mkstemp(prefix='.dmko-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,p)
    finally:
        if Path(tmp).exists():Path(tmp).unlink()
def install(game,payload,log=lambda s:None,fail_after=None):
    game=validate_game(game);old=record(game);staged={};owned={}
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
    log('설치 완료 — '+str(man.get('stage','3차 검수'))+' 번역 · 한글 글꼴 '+str(man['fonts'])+'종 · 그림 '+str(man['images'])+'종')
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
    else:
        p.unlink();cleanup_runtime(game,log)
    log('패치 제거 완료. 저장 데이터와 다른 모드는 보존했습니다.')
    return {'preserved_modified':list(kept)}
# BepInEx 가 실행 중에 스스로 만든 것(로그·기본 설정·캐시). 다른 모드가 하나도 없을 때만 지우고, 빈 폴더를 걷는다.
RUNTIME=('BepInEx/LogOutput.log','BepInEx/ErrorLog.log','BepInEx/config/BepInEx.cfg')
def cleanup_runtime(game,log=lambda s:None):
    root=game/'BepInEx'
    if not root.is_dir():return
    rest=[q for q in root.rglob('*') if q.is_file() and q.relative_to(game).as_posix() not in RUNTIME and not q.relative_to(game).as_posix().startswith('BepInEx/cache/')]
    if rest:log('다른 모드 파일이 있어 BepInEx 폴더는 남겼습니다.');return
    for q in sorted(root.rglob('*'),key=lambda x:len(x.parts),reverse=True):
        if q.is_file():q.unlink()
        elif q.is_dir() and not any(q.iterdir()):q.rmdir()
    if root.is_dir() and not any(root.iterdir()):root.rmdir()


# ---------- 스팀덱 입구 (deck/CONTRACT_DECK_SCRIPT.md) ----------
# build_installer.py 가 engine.py 뒤에 이 파일을 붙여 deck_install.py 한 파일로 만든다 — 윈도우 마법사와 같은 설치·제거 코드를 쓴다.
# 표준 라이브러리만. 인터넷·Proton 실행·게임 폴더 밖 쓰기 없음. 게임 원본 파일은 덮지 않는다.
LAUNCH_LINE='WINEDLLOVERRIDES="winhttp=n,b" %command%'
def deck_running():
    if os.name=='nt':
        r=subprocess.run(['tasklist','/FI','IMAGENAME eq '+EXE,'/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
        return ('"'+EXE+'"').encode() in r.stdout
    for q in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args=q.read_bytes().split(b'\0')
            if any(a.replace(b'\\',b'/').rsplit(b'/',1)[-1].lower()==EXE.lower().encode('utf8') for a in args):return True
        except OSError:pass
    return False
running=deck_running

def deck_main():
    import argparse,sys
    ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True)
    for mode in ('status','install','uninstall'):g.add_argument('--'+mode,action='store_true')
    ap.add_argument('--game',required=True);ap.add_argument('--steam-root');ap.add_argument('--json',action='store_true');ap.add_argument('--yes',action='store_true')
    a,_=ap.parse_known_args();game=Path(a.game).resolve()
    try:
        own=safe(game,RECORD)
        if a.status:
            installed=own.is_file();old=record(game) if installed else {'version':'','files':{}}
            win=(game/EXE).is_file()
            blocked='' if win else 'Windows판 Dressmaker가 필요합니다. 게임 속성 → 호환성에서 Proton을 켜고 다시 설치해 주세요.'
            if win and running():blocked='게임을 종료한 뒤 설치해 주세요.'
            result={'ok':True,'installed':installed,'version':old.get('version',''),'blocked':blocked,'code':'' if win else 'needs_proton','notes':[]}
        elif a.install:
            if not a.yes:raise ValueError('--yes is required')
            here=Path(__file__).resolve().parent;man=json.loads((here/'manifest.json').read_text('utf-8'))
            payload=here/'payload.zip'
            if sha(payload.read_bytes())!=man['payload_sha256']:raise ValueError('설치 묶음 해시가 다릅니다.')
            print('@hps progress 10 설치 자료 확인',flush=True)
            got=install(game,payload,print)
            files=[{'path':r,'before':None,'after':h,'on_change':'keep'} for r,h in got['files'].items()]
            print('@hps progress 100 설치 완료',flush=True)
            result={'ok':True,'version':got['version'],'launch_line':LAUNCH_LINE,
                    'notes':['처음 켤 때 BepInEx 준비로 화면이 뜨기까지 시간이 걸릴 수 있습니다.','처음 켤 때부터 한국어로 나옵니다. 다른 언어는 게임의 설정 → 언어에서 고릅니다.'],
                    'warnings':[],'receipt':{'markers':[RECORD],'files':files,'cleanup':[RECORD]}}
        else:
            if not a.yes:raise ValueError('--yes is required')
            removed=uninstall(game,print) if own.exists() else {'preserved_modified':[]}
            if removed['preserved_modified']:
                # 사용자가 고친 우리 파일이 있으면 기록을 남기고 실패로 알린다(플러그인이 영수증을 남겨 다시 시도할 수 있게)
                raise ValueError('수정된 패치 파일을 보존했습니다: '+', '.join(removed['preserved_modified']))
            result={'ok':True,'notes':[]}
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')),flush=True)
        return 0
    except Exception as e:
        print(json.dumps({'ok':False,'error':str(e),'code':'install_failed'},ensure_ascii=False),flush=True)
        return 1

if __name__=='__main__':
    import sys
    sys.exit(deck_main())
