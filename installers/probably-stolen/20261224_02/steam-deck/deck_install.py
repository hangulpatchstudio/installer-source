"""Validated additive installation, rollback and hash-guarded removal."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, zipfile
EXE='Probably Stolen.exe'
RECORD='BepInEx/plugins/ProbablyStolen.Korean/installed_manifest.json'
VERSION='20261224_02'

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
    return rel in ('BepInEx/plugins/ProbablyStolen.Korean/translations.json','winhttp.dll','doorstop_config.ini','.doorstop_version') or rel.startswith(('BepInEx/core/','BepInEx/plugins/ProbablyStolen.Korean/','BepInEx/patchers/'))
def validate_game(game):
    game=Path(game).resolve()
    if not (game/EXE).is_file() or not (game/'Probably Stolen_Data/Managed/Assembly-CSharp.dll').is_file():raise ValueError('Probably Stolen.exe가 있는 게임 설치 폴더를 선택해 주세요.')
    if running():raise ValueError('게임을 완전히 종료한 뒤 다시 설치해 주세요.')
    return game
# 한글패치가 먼저다(주인 지시 2026-12-12, 버그 리포트 #22): 모드·다른 BepInEx 가 넣거나 바꿔 둔 파일이 있어도 설치를 멈추지 않는다.
# 그 파일은 여기에 보관하고 자리에는 한글패치 판을 넣는다. 패치를 지울 때 보관한 파일로 되돌린다.
# BepInEx 가 읽지 않는 자리(plugins·patchers 밖)이고 이름 끝을 .bak 으로 해 DLL 로 불리지 않게 한다.
REPLACED='BepInEx/hps-replaced/'
def kept_copy(rel): return REPLACED+rel+'.bak'
def record(game):
    p=safe(game,RECORD)
    data=json.loads(p.read_text('utf-8')) if p.exists() else {'files':{}}
    for rel,h in data['files'].items():
        safe(game,rel)
        if not allowed(rel) or rel==RECORD or not isinstance(h,str) or len(h)!=64:raise ValueError('설치 기록이 손상되었습니다.')
    for rel,h in data.get('replaced',{}).items():
        safe(game,rel);safe(game,kept_copy(rel))
        if rel not in data['files'] or not isinstance(h,str) or len(h)!=64:raise ValueError('설치 기록이 손상되었습니다.')
    return data
def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.drifter-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,p)
    finally:
        if Path(tmp).exists():Path(tmp).unlink()
def install(game,payload,log=lambda s:None,fail_after=None):
    game=validate_game(game);old=record(game);staged={};owned={};replaced=dict(old.get('replaced',{}));taken=[]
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
            if current is not None and current not in (h,previous):
                # 다른 프로그램이 넣거나 바꿔 둔 파일 — 멈추지 않고 보관한 뒤 한글패치 판으로 바꾼다(보관을 먼저 쓴다).
                staged[kept_copy(rel)]=dest.read_bytes();replaced[rel]=current;taken.append(rel);owned[rel]=h
            # Foreign identical loader files are shared, never owned or removed.
            elif current is None or previous is not None:owned[rel]=h
            if current!=h:staged[rel]=data
    # Preserve old ownership for unchanged files, remove obsolete owned files only by hash.
    obsolete={r for r,h in old['files'].items() if r not in man['files'] and safe(game,r).is_file() and sha(safe(game,r).read_bytes())==h}
    changes={**staged,**{r:None for r in obsolete}}
    for r in [r for r in replaced if r not in man['files']]:
        # 이번 판에 없는 파일을 예전에 바꿔 끼웠다면, 우리 파일을 빼는 자리에 보관해 둔 원래 파일을 되돌린다.
        b=safe(game,kept_copy(r));orig=b.read_bytes() if b.is_file() else None
        if r in obsolete and orig is not None and sha(orig)==replaced[r]:changes[r]=orig
        if orig is not None:changes[kept_copy(r)]=None
        del replaced[r]
    receipt={'version':man['version'],'tr_round':man['tr_round'],'images':man['images'],'files':owned,'replaced':replaced,'original_assets_modified':False}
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
    for rel in taken:log('다른 프로그램이 바꿔 둔 파일을 보관하고 한글패치 판으로 바꿨습니다: '+rel)
    log(f'설치 완료 — {man["tr_round"]}차 검수 번역 · 역할별 한글 글꼴 13종 · 이미지 {man.get("images", 47)}장 · 홍보 이미지 원문 유지')
    return receipt
def uninstall(game,log=lambda s:None):
    game=validate_game(game);p=safe(game,RECORD)
    if not p.exists():raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    data=record(game);replaced=data.get('replaced',{});left=[];restored=[]
    for rel,h in data['files'].items():
        dest=safe(game,rel);b=safe(game,kept_copy(rel))
        orig=b.read_bytes() if rel in replaced and b.is_file() else None
        if orig is not None and sha(orig)!=replaced[rel]:orig=None
        if dest.is_file() and sha(dest.read_bytes())!=h:
            # 패치를 깐 뒤 다른 프로그램이 다시 바꾼 파일 — 지금 그쪽이 쓰는 것이라 그대로 둔다. 다음 설치를 막는 기록도 남기지 않는다.
            left.append(rel);log('다른 프로그램이 바꾼 파일은 그대로 둡니다: '+rel)
        elif orig is not None:atomic(dest,orig);restored.append(rel);log('보관해 둔 원래 파일로 되돌렸습니다: '+rel)
        elif dest.is_file():dest.unlink()
        if b.is_file():b.unlink()
    p.unlink()
    top=safe(game,REPLACED.rstrip('/'))
    if top.is_dir():
        for d in sorted((x for x in top.rglob('*') if x.is_dir()),key=lambda x:len(x.parts),reverse=True):
            if not any(d.iterdir()):d.rmdir()
        if not any(top.iterdir()):top.rmdir()
    log('패치 제거 완료. 저장 데이터와 다른 모드는 보존했습니다.')
    return {'preserved_modified':[],'left_changed':left,'restored':restored}

# Native Python entry point; no GUI, Proton subprocess, pip or original file writes.
def deck_running():
    if os.name=='nt':
        r=subprocess.run(['tasklist','/FI','IMAGENAME eq '+EXE,'/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
        return ('"'+EXE+'"').encode() in r.stdout
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args=p.read_bytes().split(b'\0')
            if any(a.replace(b'\\',b'/').rsplit(b'/',1)[-1].lower()==EXE.lower().encode('utf8') for a in args):return True
        except OSError:pass
    return False
running=deck_running

def deck_main():
    import argparse,sys
    ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True)
    for mode in ('status','install','uninstall'):g.add_argument('--'+mode,action='store_true')
    ap.add_argument('--game',required=True);ap.add_argument('--steam-root');ap.add_argument('--json',action='store_true');ap.add_argument('--yes',action='store_true')
    a,_=ap.parse_known_args();game=Path(a.game).resolve();own=safe(game,RECORD)
    try:
        if a.status:
            installed=own.is_file();old=record(game) if installed else {'version':'','files':{}}
            blocked='' if (game/EXE).is_file() else 'Windows판 Probably Stolen이 필요합니다. Proton으로 전환해 주세요.'
            if running():blocked='게임을 종료한 뒤 설치해 주세요.'
            result={'ok':True,'installed':installed,'version':old.get('version',''),'blocked':blocked,'code':'needs_proton' if not (game/EXE).is_file() else '','notes':[]}
        elif a.install:
            if not a.yes:raise ValueError('--yes is required')
            here=Path(__file__).resolve().parent;man=json.loads((here/'manifest.json').read_text('utf-8'))
            payload=here/'payload.zip'
            if sha(payload.read_bytes())!=man['payload_sha256']:raise ValueError('설치 묶음 해시가 다릅니다.')
            print('@hps progress 10 설치 자료 확인',flush=True)
            installed=install(game,payload)
            # 다른 프로그램 파일을 보관하고 바꿔 끼운 자리는 원래 해시·보관 자리를 함께 적는다 — 스크립트 사본이 없어져 플러그인이 기록으로 되돌릴 때도 원래 파일이 돌아온다.
            rep=installed.get('replaced',{})
            files=[dict({'path':r,'before':None,'after':h,'on_change':'keep'},**({'before':rep[r],'backup':kept_copy(r)} if r in rep else {})) for r,h in installed['files'].items()]
            print('@hps progress 100 설치 완료',flush=True)
            result={'ok':True,'version':installed['version'],'launch_line':'WINEDLLOVERRIDES="winhttp=n,b" %command%','notes':[],'warnings':[],
                    'receipt':{'markers':[RECORD],'files':files,'cleanup':[RECORD]}}
        else:
            if not a.yes:raise ValueError('--yes is required')
            # 패치를 깐 뒤 다른 프로그램이 바꾼 파일은 그쪽 것이라 남기고 제거를 마친다(2026-12-12 — 예전에는 여기서 멈춰 다시 설치도 막혔다).
            removed=uninstall(game) if own.exists() else {'left_changed':[],'restored':[]}
            result={'ok':True,'notes':[]}
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')),flush=True)
        return 0
    except Exception as e:
        print(json.dumps({'ok':False,'error':str(e),'code':'install_failed'},ensure_ascii=False),flush=True)
        return 1
if __name__=='__main__':
    import sys
    sys.exit(deck_main())
