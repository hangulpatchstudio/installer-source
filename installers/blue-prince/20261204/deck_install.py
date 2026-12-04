"""Validated additive installation, rollback and hash-guarded removal."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, subprocess, tempfile, zipfile
EXE='BLUE PRINCE.exe'
RECORD='BepInEx/plugins/SummerSpring.BluePrince/installed_manifest.json'
VERSION='20261204'
# BepInEx opens a console window at game start unless [Logging.Console] Enabled = false (its default is true).
# The setting lives in BepInEx's own config, which BepInEx rewrites on every launch, so it is set in place
# (never shipped or hash-owned) and the previous value is restored on removal. (2026-11-20 Claude Opus 5.5)
CFG='BepInEx/config/BepInEx.cfg'
CFG_NEW=b'[Logging.Console]\r\n\r\n## Enables showing a console for log output.\r\n# Setting type: Boolean\r\n# Default value: true\r\nEnabled = false\r\n'
def console_set(data,value):
    """Set [Logging.Console] Enabled, keeping every other byte. Returns (bytes, previous value or None)."""
    nl=b'\r\n' if b'\r\n' in data else b'\n'
    out=[];section=None;before=None;done=False
    for line in data.splitlines(keepends=True):
        s=line.strip().lstrip(b'\xef\xbb\xbf')
        if s.startswith(b'[') and s.endswith(b']'):
            if section==b'Logging.Console' and not done:out.append(b'Enabled = '+value+nl);done=True
            section=s[1:-1].strip()
        elif section==b'Logging.Console' and not done:
            body=line.rstrip(b'\r\n');m=re.match(rb'[ \t]*Enabled[ \t]*=(.*)$',body)
            if m:
                before=m[1].strip().decode('utf-8','replace');out.append(b'Enabled = '+value+(line[len(body):] or nl));done=True;continue
        out.append(line)
    if not done:
        if out and not out[-1].endswith(b'\n'):out.append(nl)
        out.append(b'Enabled = '+value+nl if section==b'Logging.Console' else nl+b'[Logging.Console]'+nl+nl+b'Enabled = '+value+nl)
    return b''.join(out),before
def restore_console(game,c):
    cfg=safe(game,CFG)
    if not cfg.is_file():return
    cur=cfg.read_bytes()
    if c['created'] and cur==CFG_NEW:cfg.unlink();return  # BepInEx never ran: back to no file
    back,now=console_set(cur,(c['before'] or 'true').encode('utf-8'))
    # Only undo our own value; a console the user switched back on stays as it is.
    if now is not None and now.lower()=='false' and back!=cur:atomic(cfg,back)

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
    return rel in ('changelog.txt', 'BepInEx/plugins/SummerSpring.BluePrince/text.json','winhttp.dll','doorstop_config.ini','.doorstop_version') or rel.startswith(('dotnet/','BepInEx/core/','BepInEx/plugins/SummerSpring.BluePrince/','BepInEx/patchers/'))
def validate_game(game):
    game=Path(game).resolve()
    if not (game/EXE).is_file() or not (game/'BLUE PRINCE_Data/il2cpp_data/Metadata/global-metadata.dat').is_file():raise ValueError('BLUE PRINCE.exe가 있는 게임 설치 폴더를 선택해 주세요.')
    if running():raise ValueError('게임을 완전히 종료한 뒤 다시 설치해 주세요.')
    return game
def record(game):
    p=safe(game,RECORD)
    data=json.loads(p.read_text('utf-8')) if p.exists() else {'files':{}}
    for rel,h in data['files'].items():
        safe(game,rel)
        if not allowed(rel) or rel==RECORD or not isinstance(h,str) or len(h)!=64:raise ValueError('설치 기록이 손상되었습니다.')
    c=data.get('console')
    if c is not None and not (isinstance(c,dict) and isinstance(c.get('created'),bool) and (c.get('before') is None or (isinstance(c['before'],str) and len(c['before'])<=32))):raise ValueError('설치 기록이 손상되었습니다.')
    return data
def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.blueprince-',dir=p.parent)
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
    assert CFG not in man['files']
    cfg=safe(game,CFG);cfg_old=cfg.read_bytes() if cfg.is_file() else None
    cfg_new,cfg_prev=(CFG_NEW,None) if cfg_old is None else console_set(cfg_old,b'false')
    # Reinstall/update keeps the value from before the first install.
    console=old.get('console') or {'created':cfg_old is None,'before':cfg_prev}
    if cfg_new!=cfg_old:changes[CFG]=cfg_new
    receipt={'version':man['version'],'tr_round':man['tr_round'],'images':man['images'],'files':owned,'original_assets_modified':False,'console':console}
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
        if console_set(cfg.read_bytes(),b'false')[1]!='false':raise ValueError('BepInEx 콘솔 설정을 쓰지 못했습니다.')
    except BaseException:
        for rel in reversed(written):
            dest=safe(game,rel)
            if backups[rel] is None:dest.unlink(missing_ok=True)
            else:atomic(dest,backups[rel])
        raise
    log('설치 완료 — 검수 번역 · 한글 글꼴 · 이미지 1,104장 · 홍보 이미지 원문 유지')
    return receipt
def uninstall(game,log=lambda s:None):
    game=validate_game(game);p=safe(game,RECORD)
    if not p.exists():raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    data=record(game);kept={}
    c=data.pop('console',None)
    if c:restore_console(game,c)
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
            blocked='' if (game/EXE).is_file() else 'Windows판 블루 프린스가 필요합니다. Proton으로 전환해 주세요.'
            if running():blocked='게임을 종료한 뒤 설치해 주세요.'
            result={'ok':True,'installed':installed,'version':old.get('version',''),'blocked':blocked,'code':'needs_proton' if not (game/EXE).is_file() else '','notes':[]}
        elif a.install:
            if not a.yes:raise ValueError('--yes is required')
            here=Path(__file__).resolve().parent;man=json.loads((here/'manifest.json').read_text('utf-8'))
            payload=here/'payload.zip'
            if sha(payload.read_bytes())!=man['payload_sha256']:raise ValueError('설치 묶음 해시가 다릅니다.')
            print('@hps progress 10 설치 자료 확인',flush=True)
            installed=install(game,payload)
            files=[{'path':r,'before':None,'after':h,'on_change':'keep'} for r,h in installed['files'].items()]
            print('@hps progress 100 설치 완료',flush=True)
            result={'ok':True,'version':installed['version'],'launch_line':'WINEDLLOVERRIDES="winhttp=n,b" %command%','notes':[],'warnings':[],
                    'receipt':{'markers':[RECORD],'files':files,'cleanup':[RECORD]}}
        else:
            if not a.yes:raise ValueError('--yes is required')
            if own.exists():removed=uninstall(game)
            else:removed={'preserved_modified':[]}
            if removed['preserved_modified']:
                # Keep the script/record until user-modified files can be safely removed.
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
