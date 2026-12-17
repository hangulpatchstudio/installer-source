"""Transactional external BepInEx installer. Never patch current game assets.
The sole asset write is a hash-verified migration from our legacy file patch.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, shutil, subprocess, tempfile, uuid, zipfile
VERSION='20261217'
PLUGIN='BepInEx/plugins/SilverPines.Korean/'
STATE='.silverpines-korean'
RECORD='installed.json'
CFG='BepInEx/config/BepInEx.cfg'
GENERATED=('BepInEx/interop/','BepInEx/unity-libs/')
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def write(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(v,ensure_ascii=False,indent=1),'utf8');os.replace(t,p)
def running():
 if os.name=='nt':
  return b'"Carpenter.exe"' in subprocess.run(['tasklist','/FI','IMAGENAME eq Carpenter.exe','/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000).stdout
 for p in Path('/proc').glob('[0-9]*/cmdline'):
  try:
   if b'Carpenter.exe' in p.read_bytes():return True
  except OSError:pass
 return False
def safe(root,rel):
 rel=str(rel).replace('\\','/');p=PurePosixPath(rel)
 if p.is_absolute() or not p.parts or any(x in ('..','') or ':' in x for x in p.parts):raise ValueError('Unsafe relative path')
 out=(Path(root)/Path(*p.parts)).resolve();base=Path(root).resolve()
 if not out.is_relative_to(base) or out==base:raise ValueError('Path escapes destination')
 return out
def allowed(rel):
 r=rel.replace('\\','/')
 return r in ('winhttp.dll','doorstop_config.ini','.doorstop_version','BepInEx/config/BepInEx.cfg') or r.startswith(('BepInEx/core/','dotnet/',PLUGIN)+GENERATED)
def game(path):
 g=Path(path).resolve()
 if not (g/'Carpenter.exe').is_file() or not (g/'GameAssembly.dll').is_file():raise ValueError('Carpenter.exe가 있는 Silver Pines 게임 폴더를 선택해주세요.')
 if running():raise ValueError('게임을 완전히 종료한 뒤 설치해주세요.')
 return g
def legacy_plan(g):
 changes=[];seen={}
 for name in ('_한글패치_원본','_HangulPatch_Original'):
  bk=g/name;record=bk/'install_record.json'
  if not record.is_file():continue
  for rel,v in read(record).get('files',{}).items():
   dst=safe(g/'Carpenter_Data',rel)
   if not dst.is_file():continue  # A removed/update-owned file must never reappear.
   current=sha(dst)
   if current!=v.get('patched_sha256'):continue  # Steam's updated/original file wins.
   original=safe(bk/'Carpenter_Data',rel)
   if not original.is_file() or sha(original)!=v.get('original_sha256'):raise ValueError('이전 패치 원본 백업을 확인할 수 없습니다. Steam 파일 무결성 검사 후 다시 설치해주세요: '+rel)
   if str(dst) in seen and seen[str(dst)]!=v['original_sha256']:raise ValueError('Conflicting legacy backups')
   seen[str(dst)]=v['original_sha256'];changes.append((dst,original,current,v['original_sha256']))
 return list({str(a[0]):a for a in changes}.values())
def install(path,payload,log=print,progress=lambda a,b:None,fail_after=None):
 g=game(path);state=g/STATE;record=state/RECORD;prior=read(record) if record.exists() else {'files':{}}
 txn=state/('txn-'+uuid.uuid4().hex);txn.mkdir(parents=True)
 operations=[];done=[];committed=False
 try:
  with zipfile.ZipFile(payload) as z:
   manifest=json.loads(z.read('manifest.json'));files=manifest['files']
   if len(z.namelist())!=len(files)+1 or set(z.namelist())!={'manifest.json',*files}:raise ValueError('Payload inventory differs')
   for i,(rel,h) in enumerate(files.items()):
    if not allowed(rel):raise ValueError('Unexpected package path: '+rel)
    p=safe(txn/'stage',rel);p.parent.mkdir(parents=True,exist_ok=True)
    with z.open(rel) as src,p.open('wb') as out:shutil.copyfileobj(src,out)
    if sha(p)!=h:raise ValueError('설치 자료가 손상되었습니다: '+rel)
    progress(i+1,len(files)*3)
  log('번역·이미지·BepInEx 설치 자료 확인 완료')
  oldfiles=prior.get('files',{});newfiles={};owned_plugin=(g/PLUGIN/'SilverPines.Korean.dll').is_file()
  foreign=has_other_plugins(g)
  for rel,h in files.items():
   dst=safe(g,rel);current=sha(dst) if dst.is_file() else None;old=oldfiles.get(rel)
   generated=rel.startswith(GENERATED)
   own_config=bool(old and old.get('owned') and not old.get('restore') and current==old['sha256'])
   source=safe(txn/'stage',rel)
   if rel==CFG and current and not own_config:
    import re
    raw=dst.read_bytes();s=raw.decode('utf-8-sig');changed=re.sub(r'(?m)^UpdateInteropAssemblies[ \t]*=[ \t]*false[ \t]*(?=\r?$)', 'UpdateInteropAssemblies = true',s)
    source.write_bytes(raw if changed==s else changed.encode('utf8'));h=sha(source)
   elif current and current!=h and not generated and not own_config and not rel.startswith(PLUGIN) and not (old and current==old['sha256']):
    raise ValueError('다른 모드의 파일과 충돌해 설치를 멈췄습니다: '+rel)
   if current and rel.startswith(PLUGIN) and not old and not owned_plugin and current!=h:raise ValueError('Unknown plugin files')
   owned=old.get('owned',False) if old else current is None or rel.startswith(PLUGIN) or (generated and owned_plugin and not foreign)
   ent={'sha256':h,'owned':owned}
   if old and old.get('restore'):ent['restore']=old['restore']
   if rel==CFG and current and current!=h and not own_config and not ent.get('restore'):
    b=state/'original'/hashlib.sha256(rel.encode()).hexdigest();b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst,b);ent['restore']=str(b.relative_to(state));ent['restore_sha256']=current
   if old and old.get('restore_sha256'):ent['restore_sha256']=old['restore_sha256']
   newfiles[rel]=ent
   if current!=h:operations.append((dst,source,current,h))
  # Remove obsolete files only when they are ours and still match our record.
  for rel,v in oldfiles.items():
   generated=rel.startswith(GENERATED)
   if rel in files or not v.get('owned') or not (rel.startswith(PLUGIN) or generated and not foreign):continue
   dst=safe(g,rel)
   if dst.is_file():
    current=sha(dst)
    if generated or current==v['sha256']:operations.append((dst,None,current,None))
  migrations=legacy_plan(g);operations+=migrations
  log(f'확정 이미지 {manifest["images"]}장과 한글 번역을 설치합니다.')
  for i,(dst,src,oldhash,newhash) in enumerate(operations):
   now=sha(dst) if dst.is_file() else None
   if now!=oldhash:raise ValueError('설치 중 파일이 변경되었습니다. Steam 작업이 끝난 뒤 다시 시도해주세요.')
   backup=txn/'rollback'/str(i);backup.parent.mkdir(parents=True,exist_ok=True)
   if dst.exists():shutil.copy2(dst,backup)
   dst.parent.mkdir(parents=True,exist_ok=True);done.append((dst,backup if oldhash else None))
   if src is None:dst.unlink()
   else:
    temp=dst.with_name(dst.name+'.hps-'+uuid.uuid4().hex);shutil.copy2(src,temp)
    if sha(temp)!=newhash:temp.unlink();raise ValueError('Copy checksum failure')
    os.replace(temp,dst)
   progress(len(files)+i+1,len(files)+len(operations)+1)
   if fail_after is not None and len(done)>=fail_after:raise OSError('Injected transactional failure')
  for rel,v in newfiles.items():
   if sha(safe(g,rel))!=v['sha256']:raise ValueError('Installed hash differs: '+rel)
  write(record,{'version':manifest['version'],'files':newfiles,'images':manifest['images'],'table_rows':manifest['table_rows'],'legacy_restored':len(migrations),'method':'BepInEx 6 IL2CPP external runtime'})
  committed=True
  result={'version':manifest['version'],'images':manifest['images'],'files':len(newfiles),'changed':len(operations),'legacy_restored':len(migrations),'method':'BepInEx 6 IL2CPP'}
  try:
   write(g/'SilverPines_HangulPatch_log.txt',result);progress(1,1);log('설치 완료. Steam에서 게임을 실행해주세요.')
  except OSError:pass
  return result
 except BaseException:
  if not committed:
   for dst,bk in reversed(done):
    if bk:os.replace(bk,dst)
    else:dst.unlink(missing_ok=True)
  raise
 finally:
  if txn.resolve().is_relative_to(state.resolve()):shutil.rmtree(txn)
def has_other_plugins(g):
 return any(not p.resolve().is_relative_to((g/PLUGIN).resolve()) for p in (g/'BepInEx/plugins').rglob('*.dll'))

def uninstall(path,log=print,progress=lambda a,b:None):
 g=game(path);state=g/STATE;rp=state/RECORD
 if not rp.exists():raise ValueError('이 설치기로 설치한 한글패치 기록이 없습니다.')
 record=read(rp);files=record['files'];kept=[];removed=[]
 for rel,v in files.items():
  safe(g,rel)
  if not allowed(rel):raise ValueError('Unsafe installation record')
  if v.get('restore') and sha(safe(state,v['restore']))!=v['restore_sha256']:raise ValueError('Original config backup differs')
 foreign=has_other_plugins(g)
 for i,(rel,v) in enumerate(files.items()):
  p=safe(g,rel)
  if not allowed(rel):raise ValueError('Unsafe installation record')
  if not p.exists():continue
  generated_owned=rel.startswith(GENERATED) and v.get('owned') and not foreign
  if not generated_owned and sha(p)!=v['sha256']:kept.append(rel);continue
  if v.get('restore'):
   original=safe(state,v['restore'])
   if sha(original)!=v['restore_sha256']:raise ValueError('Original config backup differs')
   shutil.copy2(original,p);removed.append(rel)
  elif v.get('owned') and (rel.startswith(PLUGIN) or not foreign):p.unlink();removed.append(rel)
  progress(i+1,len(files))
 # Keep the audit record for recovery, but it is no longer an active install.
 write(state/'last_uninstalled.json',record);rp.unlink();log('한글패치를 제거했습니다. 게임 원본 파일은 변경하지 않았습니다.')
 return {'removed':len(removed),'changed_files_preserved':kept,'other_mods_preserved':bool(foreign)}


# Deck contract adapter: self-contained so the plugin's uninstall copy works.
import sys
def deck_main(argv):
 def opt(n):return argv[argv.index(n)+1] if n in argv and argv.index(n)+1<len(argv) else None
 g=Path(opt('--game') or '').resolve();rp=g/STATE/RECORD
 def emit(v):print(json.dumps(v,ensure_ascii=False),flush=True);return 0 if v.get('ok') else 1
 try:
  if '--install' in argv:
   install(g,Path(__file__).resolve().parent/'runtime_payload.zip',progress=lambda a,b:print('@hps progress %d 번역과 이미지 설치 중'%min(99,100*a/max(1,b)),flush=True))
   rec=read(rp);files=[]
   for rel,v in rec['files'].items():
    if v.get('restore'):
     files.append({'path':rel,'before':v['restore_sha256'],'after':v['sha256'],'backup':STATE+'/'+v['restore'],'on_change':'keep'})
    elif v.get('owned'):files.append({'path':rel,'before':None,'after':v['sha256'],'on_change':'keep'})
   return emit({'ok':True,'launch_line':'WINEDLLOVERRIDES="winhttp=n,b" %command%','notes':['게임 업데이트 뒤 첫 실행은 연결 파일을 다시 준비하니 잠시 기다려 주세요.'],'warnings':[],'receipt':{'markers':[STATE+'/'+RECORD],'files':files,'cleanup':[STATE+'/'+RECORD,'SilverPines_HangulPatch_log.txt']}})
  if '--uninstall' in argv:
   result=uninstall(g) if rp.exists() else {'removed':0}
   return emit({'ok':True,**result,'notes':[],'warnings':[]})
  rec=read(rp) if rp.exists() else {}
  blocked='게임을 완전히 종료해주세요.' if running() else ''
  if not (g/'Carpenter.exe').exists():blocked='Proton으로 실행하는 Silver Pines 폴더를 선택해주세요.'
  return emit({'ok':True,'installed':bool(rec),'version':rec.get('version',''),'blocked':blocked,'notes':[]})
 except Exception as e:return emit({'ok':False,'error':str(e)})
if __name__=='__main__':sys.exit(deck_main(sys.argv[1:]))
