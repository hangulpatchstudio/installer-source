"""Additive Underkeep installer; update migration never restores an obsolete game."""
from pathlib import Path,PurePosixPath
import hashlib,json,os,shutil,struct,subprocess,tempfile,zipfile
EXE='underkeep.exe';STATE='.hps_underkeep';RECORD=STATE+'/installed.json'
PROXIES=('winmm.dll','version.dll')  # 한글패치가 쓰는(쓰던) 대리 DLL — 다른 모드가 같은 이름을 쓰면 그 파일은 남의 것으로 둔다
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes()) if p.is_file() else None
def safe(game,rel):
 p=PurePosixPath(rel)
 if not p.parts or p.is_absolute() or '..' in p.parts or ':' in rel or '\\' in rel or any(ord(c)<32 for c in rel):raise ValueError('잘못된 경로입니다.')
 dest=(game/Path(*p.parts)).resolve()
 if dest==game or not dest.is_relative_to(game):raise ValueError('게임 폴더 밖의 경로입니다.')
 return dest
COMPAT_FILES=('HPS_Underkeep/README-compat.txt','HPS_Underkeep/compat.sample.ini')  # 모드 호환 통로 안내·견본(20261125) — compat.ini·user_text 는 사용자 파일이라 넣지 않는다
PLUGIN_DIR='mods/hangulpatchstudio-korean/'  # 추가 버전(20261212~): 모드 프레임워크가 불러오는 한글패치 플러그인
def allowed(rel):return rel in PROXIES or rel in COMPAT_FILES or rel.startswith(PLUGIN_DIR) or rel.startswith(('HPS_Underkeep/assets/','HPS_Underkeep/source/','HPS_Underkeep/data/','HPS_Underkeep/migration/'))
def running(game):
 if os.name=='nt':
  r=subprocess.run(['tasklist','/FI','IMAGENAME eq '+EXE,'/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
  return b'"underkeep.exe"' in r.stdout.lower()
 for p in Path('/proc').glob('[0-9]*/cmdline'):
  try:
   cmd=p.read_bytes().replace(b'\0',b' ').decode(errors='ignore').lower()
   if EXE in cmd and str(game).lower() in cmd:return True
  except OSError:pass
 return False
def game_path(game):
 game=Path(game).resolve()
 if not (game/EXE).is_file():raise ValueError('underkeep.exe가 있는 폴더를 선택해 주세요.')
 if running(game):raise ValueError('Underkeep을 종료한 뒤 다시 시도해 주세요.')
 return game
def atomic(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);fd,tmp=tempfile.mkstemp(prefix='.hps-write-',dir=p.parent)
 try:
  with os.fdopen(fd,'wb') as f:f.write(data)
  os.replace(tmp,p)
 finally:
  if Path(tmp).exists():Path(tmp).unlink()
def transaction(game,changes,fail_after=None):
 before={r:safe(game,r).read_bytes() if safe(game,r).is_file() else None for r in changes};written=[]
 try:
  for rel,data in changes.items():
   p=safe(game,rel);written.append(rel)
   if data is None:p.unlink(missing_ok=True)
   else:atomic(p,data)
   if fail_after and len(written)>=fail_after:raise OSError('Injected write failure')
 except BaseException:
  for rel in reversed(written):
   p=safe(game,rel)
   if before[rel] is None:p.unlink(missing_ok=True)
   else:atomic(p,before[rel])
  raise
def record(game):
 p=safe(game,RECORD)
 if not p.exists():return None
 r=json.loads(p.read_text('utf-8'))
 if r.get('game')!='Underkeep' or r.get('schema') not in [1,2]:raise ValueError('설치 기록이 올바르지 않습니다.')
 for rel,v in r['files'].items():
  safe(game,rel)
  if r['schema']==2 and not allowed(rel):raise ValueError('설치 기록의 경로가 올바르지 않습니다.')
  if v.get('backup'):
   if v['backup']!=STATE+'/original/'+rel:raise ValueError('백업 경로가 올바르지 않습니다.')
   safe(game,v['backup'])
 return r
def read_payload(payload):
 with zipfile.ZipFile(payload) as z:
  names=z.namelist();man=json.loads(z.read('manifest.json'));files={}
  if len(names)!=len(set(names)) or set(names)!={'manifest.json',*man['files']}:raise ValueError('설치 자료 목록 오류')
  for rel,v in man['files'].items():
   if not allowed(rel):raise ValueError('설치 자료 경로 오류')
   b=z.read(rel)
   if sha(b)!=v['sha256']:raise ValueError('설치 자료 해시 오류: '+rel)
   files[rel]=b
 return man,files
def compatible(game,man):
 b=(game/EXE).read_bytes()
 try:
  pe=struct.unpack_from('<I',b,60)[0];assert b[pe:pe+6]==b'PE\0\0\x64\x86';sections=struct.unpack_from('<H',b,pe+6)[0];opts=struct.unpack_from('<H',b,pe+20)[0];optional=pe+24;assert struct.unpack_from('<H',b,optional)[0]==0x20b
  def off(rva):
   for i in range(sections):
    _,vs,va,sz,ptr=struct.unpack_from('<8sIIII',b,optional+opts+40*i)
    if va<=rva<va+sz:return ptr+rva-va
   raise ValueError('주소 범위 오류')
  rva,size=struct.unpack_from('<II',b,optional+112+3*8);p=off(rva)
  starts=[struct.unpack_from('<I',b,p+i)[0] for i in range(0,size,12)]
  for s in man['native_signatures']:
   pat,mask=bytes.fromhex(s['pattern']),bytes.fromhex(s['mask']);hits=0
   for a in starts:
    raw=b[off(a):off(a)+len(pat)]
    if len(raw)==len(pat) and all(x&m==y&m for x,y,m in zip(raw,pat,mask)):hits+=1
   if hits!=1:raise ValueError('실행 연결 구조가 변경되었습니다. 새 호환 패치가 필요합니다.')
 except (AssertionError,struct.error,IndexError):raise ValueError('지원하는 Underkeep Windows 실행 파일이 아닙니다.')
 return True
def ukmf_present(game):
 p=game/'version.dll'
 try:return p.is_file() and b'Underkeep Mod Framework' in p.read_bytes()
 except OSError:return False
def qol_present(game):return (game/'uk_qol').is_dir() and (game/'winmm.dll').is_file()
def check_mods(game,man,oldfiles):
 plugin=any(r.startswith(PLUGIN_DIR) for r in man['files'])
 if plugin and not ukmf_present(game):raise ValueError('이 한글패치는 Underkeep Mod Framework(모드 프레임워크)용 추가 버전입니다. 모드 프레임워크를 먼저 설치해 주세요. 모드 없이(또는 underkeep-qol 과) 쓰신다면 정식 버전을 받아 설치해 주세요.')
 if not plugin and 'version.dll' in man['files'] and ukmf_present(game):raise ValueError('Underkeep Mod Framework(모드 프레임워크)가 설치되어 있습니다. 정식 버전은 모드 프레임워크와 같은 파일을 써서 함께 쓸 수 없습니다. 사이트의 "추가 버전 · 모드 프레임워크 호환"을 받아 설치해 주세요.')
def migrate(game,old,man,data):
 changes={}
 if not old or old['schema']==2:return changes
 legacy=man['legacy'];exe=digest(game/EXE);current=legacy['builds'].get(exe)
 if not current:raise ValueError('구형 한패 정리에는 확인된 게임 버전이 필요합니다. 게임 파일을 보존하고 중지했습니다.')
 for rel,v in old['files'].items():
  trusted=legacy['files'].get(rel)
  if not trusted or v['before']!=trusted['before'] or v['after'] not in trusted['after']:raise ValueError('알 수 없는 구형 설치 기록: '+rel)
  p=safe(game,rel);cur=digest(p);newhash=current.get(rel)
  if cur not in {v['before'],v['after'],newhash,None}:raise ValueError('다른 수정 파일을 보존하기 위해 중지했습니다: '+rel)
  backup=v.get('backup')
  if backup and digest(safe(game,backup))!=v['before']:raise ValueError('구형 원본 백업 오류: '+rel)
  if cur==v['after'] or (cur==v['before'] and newhash!=v['before']):
   if newhash:
    fresh=data.get('HPS_Underkeep/migration/'+exe+'/'+rel)
    if fresh is None and backup and newhash==v['before']:fresh=safe(game,backup).read_bytes()
    if fresh is None or sha(fresh)!=newhash:raise ValueError('현재 버전의 원본 자료가 없습니다: '+rel)
    changes[rel]=fresh
   else:changes[rel]=None
  elif cur is None and newhash:raise ValueError('원본 게임 파일이 빠졌습니다: '+rel)
  if backup:changes[backup]=None
 return changes
def install(game,payload,log=lambda s:None,fail_after=None):
 game=game_path(game);man,data=read_payload(payload);compatible(game,man);old=record(game);changes=migrate(game,old,man,data)
 oldfiles=old['files'] if old and old['schema']==2 else {};owned={};check_mods(game,man,oldfiles)
 for rel,b in data.items():
  p=safe(game,rel);cur=digest(p);prev=oldfiles.get(rel)
  if cur not in {None,v:=man['files'][rel]['sha256'],prev['after'] if prev else None}:
   if rel=='version.dll':raise ValueError('다른 모드의 version.dll 이 있어 설치하지 않았습니다. 그 모드를 지운 뒤 다시 설치해 주세요.')
   raise ValueError('기존 파일과 충돌합니다: '+rel)
  owned[rel]=dict(before=None,after=v,backup=None)
  if cur!=v:changes[rel]=b
 for rel,v in oldfiles.items():
  if rel not in owned:
   cur=digest(safe(game,rel))
   if rel in PROXIES and cur not in {v['after'],None}:log(rel+'은 다른 모드 파일이라 그대로 둡니다');continue
   if cur not in {v['after'],None}:raise ValueError('수정된 한패 파일을 보존합니다: '+rel)
   changes[rel]=None
 receipt=dict(schema=2,game='Underkeep',version=man['version'],variant=man['variant'],stage=man['stage'],compare_f1=man['compare_f1'],strategy='additive-overlay',files=owned)
 changes[RECORD]=(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode();transaction(game,changes,fail_after)
 assert all(digest(safe(game,r))==v['after'] for r,v in owned.items())
 log('설치 완료 — '+man['stage']+' · '+man['version']+' · 게임 원본과 분리된 한패')
 return receipt
def uninstall(game,log=lambda s:None,fail_after=None):
 game=game_path(game);r=record(game)
 if not r:return {'removed':0}
 if r['schema']!=2:raise ValueError('기존 교체형 패치는 새 설치로 전환한 뒤 제거해 주세요.')
 changes={}
 for rel,v in r['files'].items():
  cur=digest(safe(game,rel))
  if rel in PROXIES and cur not in {v['after'],None}:log(rel+'은 다른 모드 파일이라 그대로 둡니다');continue
  if cur not in {v['after'],None}:raise ValueError('수정된 한패 파일을 보존합니다: '+rel)
  changes[rel]=None
 # Only these generated resource files belong to this runtime; preserve unknowns.
 for name in ['_font.db','_texture.db','def_def.txt.rfile']+[f'text_text_{t}_en.txt.rfile' for t in ['common','game','items','skills']]:
  for suffix in ['', '.tmp']:
   rel='HPS_Underkeep/cache/base/'+name+suffix
   if safe(game,rel).is_file():changes[rel]=None
 cache=safe(game,'HPS_Underkeep/cache/base')  # 모드 프레임워크 글 표 사본(ukmf.h 가 만든 것)
 if cache.is_dir():
  for p in cache.iterdir():
   if p.is_file() and p.name.startswith('ukmf_'):changes['HPS_Underkeep/cache/base/'+p.name]=None
 changes[RECORD]=None;transaction(game,changes,fail_after)
 for rootname in ['HPS_Underkeep',STATE,PLUGIN_DIR.rstrip('/')]:
  root=safe(game,rootname)
  if not root.exists():continue
  for p in sorted(root.rglob('*'),key=lambda p:len(p.parts),reverse=True):
   if p.is_dir() and p.resolve().is_relative_to(root.resolve()):
    try:p.rmdir()
    except OSError:pass
  try:root.rmdir()
  except OSError:pass
 log('제거 완료 — 게임 원본·저장·설정을 보존했습니다.')
 return {'removed':len(r['files'])}
def status(game):
 game=game_path(game);r=record(game)
 if not r:return dict(ok=True,installed=False,blocked='',code='')
 changed=[rel for rel,v in r['files'].items() if digest(safe(game,rel))!=v['after']]
 return dict(ok=True,installed=True,version=r['version'],variant=r['variant'],blocked='',code='',notes=['변경된 한패 파일: '+', '.join(changed)] if changed else [])

# Appended to engine.py; the resulting script is standard-library-only.
if __name__=='__main__':
 import argparse
 ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True)
 for mode in ['status','install','uninstall']:g.add_argument('--'+mode,action='store_true')
 ap.add_argument('--game',required=True);ap.add_argument('--steam-root');ap.add_argument('--yes',action='store_true');ap.add_argument('--json',action='store_true')
 a,_=ap.parse_known_args()
 try:
  here=Path(__file__).resolve().parent;game=Path(a.game).resolve()
  if not (game/EXE).is_file():
   result={'ok':False,'installed':False,'error':'Steam에서 Windows판을 Proton으로 실행하도록 설정한 뒤 설치해 주세요.','code':'needs_proton'}
  elif a.status:result=status(game)
  elif not a.yes:raise ValueError('--yes가 필요합니다.')
  elif a.install:
   outer=json.loads((here/'manifest.json').read_text('utf-8'));payload=here/outer['payload']
   if digest(payload)!=outer['payload_sha256']:raise ValueError('설치 묶음 해시가 일치하지 않습니다.')
   r=install(game,payload)
   result={'ok':True,'launch_line':'','launch_keep':'WINEDLLOVERRIDES="version=n,b"','notes':['Steam에서 실행하면 한국어로 시작합니다.','모드 프레임워크 실행 옵션(version=n,b)은 그대로 두세요.'],'warnings':[],
    'receipt':{'markers':[RECORD],'files':[{'path':rel,**{k:v[k] for k in ['before','after']},'backup':v['backup'],'on_change':'keep' if v['before'] else 'stop'} for rel,v in r['files'].items()], 'cleanup':[RECORD]}}
  else:result={'ok':True,**uninstall(game),'notes':[],'warnings':[]}
 except Exception as e:result={'ok':False,'error':str(e),'code':'install_error'}
 print(json.dumps(result,ensure_ascii=True));raise SystemExit(0 if result['ok'] else 1)
