"""Outlast verified delta installer. Standard library; transactional original backup."""
import hashlib,json,os,shutil,struct,subprocess,sys,tempfile,zipfile,zlib
from pathlib import Path,PurePosixPath
VERSION='20261103'
STATE='.hps-outlast'
RECORD=STATE+'/installed.json'
EXE='Binaries/Win64/OLGame.exe'

def digest(data):return hashlib.sha256(data).hexdigest()
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(4*1024*1024),b''):h.update(data)
    return h.hexdigest()
def safe(root,rel):
    parts=PurePosixPath(rel)
    if parts.is_absolute() or not parts.parts or '..' in parts.parts or any(c in rel for c in '\\:') or any(ord(c)<32 for c in rel):raise ValueError('잘못된 파일 경로: '+rel)
    p=root.joinpath(*parts.parts).resolve()
    if p==root or not p.is_relative_to(root):raise ValueError('게임 폴더 밖 경로')
    return p
def allowed(rel):
    return rel=='OLGame/PCConsoleTOC.txt' or (rel.startswith(('OLGame/CookedPCConsole/','OLGame/CookedPCConsoleDLC/')) and rel.endswith(('.upk','.tfc'))) or (rel.startswith('OLGame/Localization/INT/') and rel.endswith('.int'))
def running():
    if os.name=='nt':
        p=subprocess.run(['tasklist','/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
        return any(x.lower().split(b',')[0] in (b'"olgame.exe"',b'"outlastlauncher.exe"') for x in p.stdout.splitlines())
    for p in Path('/proc').glob('[0-9]*/comm'):
        try:
            if p.read_text().strip().lower() in ('olgame.exe','outlastlauncher'):return True
        except OSError:pass
    return False
def game_root(value,check_running=True):
    root=Path(value).resolve()
    if not (root/EXE).is_file() or not (root/'OLGame/PCConsoleTOC.txt').is_file():raise ValueError('아웃라스트 Windows판 설치 폴더를 선택해 주세요. 스팀덱은 Steam 호환 설정에서 Proton을 선택해야 합니다.')
    if check_running and running():raise ValueError('아웃라스트를 종료한 뒤 다시 시도해 주세요.')
    return root
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.hps-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)
def writejson(path,data):atomic(path,json.dumps(data,ensure_ascii=False,indent=1).encode('utf-8'))
def copy_atomic(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.hps-',dir=dst.parent);os.close(fd)
    try:shutil.copyfile(src,name);os.replace(name,dst)
    finally:Path(name).unlink(missing_ok=True)
def clean_tree(root,rel):
    p=safe(root,rel)
    if not rel.startswith(STATE+'/'):raise ValueError('cleanup scope')
    if p.exists():
        for item in p.rglob('*'):
            if item.is_symlink() or not item.resolve().is_relative_to(p):raise ValueError('백업 경로에 연결 파일이 있습니다.')
        shutil.rmtree(p)

def unpack_upk(data):
    # Embedded UE3 summary and LZO decoder are appended by build_installer.py.
    s=upk_summary(data)
    if not s['chunks']:return data
    out=bytearray(data[:min(x[0] for x in s['chunks'])])
    for uoff,usize,coff,csize in s['chunks']:
        tag,block,compressed,uncompressed=struct.unpack_from('<Iiii',data,coff)
        if tag!=0x9e2a83c1 or block<=0 or uncompressed!=usize:raise ValueError('UE3 압축 정보 오류')
        count=(usize+block-1)//block;p=coff+16+8*count;chunks=[]
        for i in range(count):
            cs,us=struct.unpack_from('<ii',data,coff+16+8*i);b=data[p:p+cs];p+=cs
            d=zlib.decompress(b) if s['comp_flags']==1 else lzo_decompress(b,us) if s['comp_flags']==2 else None
            if d is None or len(d)!=us:raise ValueError('UE3 압축 해제 오류')
            chunks.append(d)
        raw=b''.join(chunks)
        if len(raw)!=usize:raise ValueError('UE3 길이 오류')
        if len(out)<uoff:out.extend(bytes(uoff-len(out)))
        out[uoff:uoff+usize]=raw
    return bytes(out)
def apply_delta(source,patch,kind):
    if patch[:9]!=b'HPSDELTA1':raise ValueError('변경 데이터 형식 오류')
    size,count=struct.unpack_from('<QI',patch,9);p=21
    if size>2*1024**3:raise ValueError('변경 데이터 크기 오류')
    out=bytearray(unpack_upk(source) if kind=='upk' else source)
    if len(out)<size:out.extend(bytes(size-len(out)))
    else:del out[size:]
    last=0
    for _ in range(count):
        off,n=struct.unpack_from('<QI',patch,p);p+=12
        if off<last or off+n>size or p+n>len(patch):raise ValueError('변경 데이터 범위 오류')
        out[off:off+n]=patch[p:p+n];p+=n;last=off+n
    if p!=len(patch):raise ValueError('변경 데이터 여분 오류')
    return out
def read_record(root):
    p=safe(root,RECORD)
    if not p.exists():return None
    r=json.loads(p.read_text('utf-8'))
    if r.get('game')!='Outlast' or not isinstance(r.get('files'),list):raise ValueError('설치 기록 오류')
    seen=set()
    for row in r['files']:
        rel=row['path'];safe(root,rel)
        if not allowed(rel) or rel in seen:raise ValueError('설치 기록 경로 오류')
        seen.add(rel)
        if row['backup']!=STATE+'/original/'+rel:raise ValueError('백업 기록 오류')
        safe(root,row['backup'])
    return r
def status(value):
    root=game_root(value,False);r=read_record(root)
    return dict(ok=True,installed=bool(r),version=r['version'] if r else '',blocked='',code='',notes=[])
def recover_install(root,log):
    p=safe(root,STATE+'/transaction.json')
    if not p.exists():return
    tx=json.loads(p.read_text('utf-8'))
    # An installed receipt is the commit marker; cleanup after a committed install.
    if safe(root,RECORD).exists():
        r=read_record(root)
        if all(safe(root,x['path']).is_file() and filehash(safe(root,x['path']))==x['after'] for x in r['files']):p.unlink();clean_tree(root,STATE+'/stage');return
    for row in reversed(tx['files']):
        if not allowed(row['path']) or row['backup']!=STATE+'/original/'+row['path']:raise ValueError('복구 기록 오류')
        dest=safe(root,row['path']);back=safe(root,row['backup'])
        if filehash(back)!=row['before']:raise ValueError('복구 백업 손상: '+row['path'])
        now=filehash(dest) if dest.exists() else None
        if now not in (None,row['before'],row['after']):raise ValueError('중단 후 변경된 파일을 보존했습니다: '+row['path'])
        if now!=row['before']:copy_atomic(back,dest)
    p.unlink();clean_tree(root,STATE+'/stage');log('중단된 설치를 원본으로 복구했습니다.')
def install(value,payload,log=lambda s:None,fail_after=None):
    root=game_root(value);recover_install(root,log);old=read_record(root)
    if old:
        if old['version']!=VERSION:raise ValueError('기존 한글패치를 먼저 제거해 주세요.')
        for row in old['files']:
            if not safe(root,row['path']).is_file() or filehash(safe(root,row['path']))!=row['after']:raise ValueError('설치 후 변경된 파일입니다. 기존 패치를 먼저 제거해 주세요: '+row['path'])
        log('같은 버전이 이미 정상 설치되어 있습니다.');return old
    state=safe(root,STATE);state.mkdir(exist_ok=True)
    rows=[];journal=[];committed=False
    try:
        with zipfile.ZipFile(payload) as z:
            man=json.loads(z.read('manifest.json'));names=z.namelist()
            if man['game']!='Outlast' or man['version']!=VERSION or len(names)!=len(set(names)):raise ValueError('배포물 정보 오류')
            if set(names)!={'manifest.json',*(x['delta'] for x in man['files'])}:raise ValueError('배포물 목록 오류')
            seen=set()
            for row in man['files']:
                rel=row['path'];dest=safe(root,rel)
                if not allowed(rel) or rel in seen:raise ValueError('배포 경로 오류')
                seen.add(rel)
                if row.get('optional') and rel.startswith('OLGame/CookedPCConsoleDLC/') and not dest.exists():continue
                if not dest.is_file() or filehash(dest)!=row['source_sha256']:raise ValueError('지원하는 원본과 다른 파일입니다. 기존 패치를 제거하거나 Steam에서 무결성을 확인해 주세요: '+rel)
                rows.append(row)
            needed=sum(x['source_size']+x['size'] for x in rows)+128*1024**2
            if shutil.disk_usage(root).free<needed:raise ValueError('백업과 설치에 필요한 여유 공간이 부족합니다.')
            for i,row in enumerate(rows):
                rel=row['path'];dest=safe(root,rel);back=safe(root,STATE+'/original/'+rel)
                if back.exists():
                    if filehash(back)!=row['source_sha256']:raise ValueError('기존 백업과 원본이 다릅니다: '+rel)
                else:copy_atomic(dest,back)
                patch=z.read(row['delta'])
                if digest(patch)!=row['delta_sha256']:raise ValueError('변경 데이터 해시 오류: '+rel)
                data=apply_delta(back.read_bytes(),patch,row['transform'])
                if digest(data)!=row['sha256']:raise ValueError('설치 결과 해시 오류: '+rel)
                stage=safe(root,STATE+'/stage/'+rel);atomic(stage,data)
                log(f'변환 {i+1}/{len(rows)}: {Path(rel).name}')
        receipt=dict(game='Outlast',version=VERSION,tr_round=2,files=[dict(path=x['path'],before=x['source_sha256'],after=x['sha256'],backup=STATE+'/original/'+x['path'],on_change='keep') for x in rows])
        for i,row in enumerate(receipt['files']):
            dest=safe(root,row['path'])
            if filehash(dest)!=row['before']:raise ValueError('설치 중 파일이 변경되었습니다: '+row['path'])
            journal.append(row);writejson(safe(root,STATE+'/transaction.json'),dict(files=journal))
            os.replace(safe(root,STATE+'/stage/'+row['path']),dest)
            if fail_after is not None and i+1>=fail_after:raise OSError('Injected install failure')
        for row in receipt['files']:
            if filehash(safe(root,row['path']))!=row['after']:raise ValueError('설치 후 확인 실패')
        writejson(safe(root,RECORD),receipt);committed=True
        safe(root,STATE+'/transaction.json').unlink(missing_ok=True)
        clean_tree(root,STATE+'/stage');log('설치 완료 — 2차 검수 · 이미지 165장 · 연관 재질 11장')
        return receipt
    except BaseException:
        if not committed:recover_install(root,log)
        raise
    finally:
        if not safe(root,STATE+'/transaction.json').exists():clean_tree(root,STATE+'/stage')
def uninstall(value,log=lambda s:None):
    root=game_root(value);recover_install(root,log);r=read_record(root)
    if not r:raise ValueError('이 설치기로 설치한 기록이 없습니다.')
    # Preflight all backups before changing any file. Updated game files are preserved.
    plan=[];kept=[]
    for row in r['files']:
        dest=safe(root,row['path']);back=safe(root,row['backup'])
        if not back.is_file() or filehash(back)!=row['before']:raise ValueError('원본 백업 손상: '+row['path'])
        current=filehash(dest) if dest.exists() else None
        if current==row['before']:continue
        if current==row['after']:plan.append(row)
        else:kept.append(row['path'])
    if kept:
        raise ValueError('설치 후 변경되거나 사라진 파일을 보존했습니다. 백업과 설치 기록을 유지합니다: '+', '.join(kept))
    for i,row in enumerate(plan):
        copy_atomic(safe(root,row['backup']),safe(root,row['path']))
        if filehash(safe(root,row['path']))!=row['before']:raise ValueError('원본 복원 확인 실패: '+row['path'])
        log(f'복원 {i+1}/{len(plan)}: {Path(row["path"]).name}')
    safe(root,RECORD).unlink();clean_tree(root,STATE+'/original')
    if state:=safe(root,STATE):
        if not any(state.iterdir()):state.rmdir()
    log('제거 완료 — 게임 원본 복원, 저장 데이터와 실행 옵션 보존')
    return dict(ok=True,removed=len(r['files']),notes=[],warnings=[])

"""LZO1X 압축 풀기 — 순수 파이썬(리눅스 커널 lzo1x_decompress_safe.c 의 상태 기계를 그대로 옮김).

UE3 패키지의 압축 블록(CompressionFlags=2)을 풀 때 쓴다. 외부 모듈·실행 파일 없이 돈다.
"""


def lzo_python(src: bytes, out_len: int) -> bytes:
    op = bytearray()
    ip = 0
    n = len(src)

    def lit(count):
        nonlocal ip
        op.extend(src[ip:ip + count]); ip += count

    def copy(dist_from_end, length):
        p = len(op) - dist_from_end
        if p < 0:
            raise ValueError("LZO: 잘못된 거리")
        pattern=bytes(op[p:p+min(length,dist_from_end)])
        op.extend((pattern*((length+len(pattern)-1)//len(pattern)))[:length])

    state = 0
    if src[0] > 17:
        t = src[0] - 17; ip = 1
        if t < 4:
            state = t; lit(t)
        else:
            lit(t); state = 4
    while ip < n:
        t = src[ip]; ip += 1
        if t < 16:
            if state == 0:
                if t == 0:
                    while src[ip] == 0:
                        t += 255; ip += 1
                    t += 15 + src[ip]; ip += 1
                lit(t + 3)
                state = 4
                continue
            if state != 4:
                nxt = t & 3
                dist = 1 + (t >> 2) + (src[ip] << 2); ip += 1
                copy(dist, 2)
            else:
                nxt = t & 3
                dist = 1 + 0x0800 + (t >> 2) + (src[ip] << 2); ip += 1
                copy(dist, 3)
        elif t >= 64:
            nxt = t & 3
            dist = 1 + ((t >> 2) & 7) + (src[ip] << 3); ip += 1
            copy(dist, (t >> 5) + 1)
        elif t >= 32:
            length = (t & 31) + 2
            if length == 2:
                while src[ip] == 0:
                    length += 255; ip += 1
                length += 31 + src[ip]; ip += 1
            v = src[ip] | (src[ip + 1] << 8); ip += 2
            nxt = v & 3
            copy(1 + (v >> 2), length)
        else:  # 16..31
            high = (t & 8) << 11
            length = (t & 7) + 2
            if length == 2:
                while src[ip] == 0:
                    length += 255; ip += 1
                length += 7 + src[ip]; ip += 1
            v = src[ip] | (src[ip + 1] << 8); ip += 2
            nxt = v & 3
            dist = high + (v >> 2)
            if dist == 0:
                break  # 끝 표시
            copy(dist + 0x4000, length)
        state = nxt
        if nxt:
            lit(nxt)
    if len(op) != out_len:
        raise ValueError(f"LZO: 길이 어긋남 {len(op)} != {out_len}")
    return bytes(op)

TAG = 0x9E2A83C1


class R:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]; self.p += 4; return v

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]; self.p += 4; return v

    def u16(self):
        v = struct.unpack_from("<H", self.b, self.p)[0]; self.p += 2; return v

    def fstr(self):
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            s = self.b[self.p:self.p + n].decode("latin-1").rstrip("\0"); self.p += n; return s
        n = -n
        s = self.b[self.p:self.p + 2 * n].decode("utf-16-le").rstrip("\0"); self.p += 2 * n; return s


def upk_summary(b):
    r = R(b)
    s = {}
    assert r.u32() == TAG, "UE3 패키지가 아님"
    s["ver"] = r.u16(); s["lic"] = r.u16()
    s["header_size"] = r.i32()
    s["folder"] = r.fstr()
    s["flags"] = r.u32()
    s["name_count"], s["name_off"] = r.i32(), r.i32()
    s["export_count"], s["export_off"] = r.i32(), r.i32()
    s["import_count"], s["import_off"] = r.i32(), r.i32()
    s["depends_off"] = r.i32()
    if s["ver"] >= 623:
        s["ie_guids_off"], s["import_guids"], s["export_guids"] = r.i32(), r.i32(), r.i32()
    if s["ver"] >= 584:
        s["thumb_off"] = r.i32()
    s["guid"] = b[r.p:r.p + 16].hex(); r.p += 16
    gen = r.i32()
    r.p += gen * (12 if s["ver"] >= 322 else 8)
    s["engine_ver"] = r.i32()
    s["cooker_ver"] = r.i32()
    s["comp_flags"] = r.u32()
    n = r.i32()
    s["chunks"] = [(r.i32(), r.i32(), r.i32(), r.i32()) for _ in range(n)]  # 원래 위치, 원래 크기, 압축 위치, 압축 크기
    s["after_chunks"] = r.p
    return s



_lzo_system=None
_lzo_windows=None
if os.name=='nt':
    import ctypes
    dll=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'lzo1x_fast.dll'
    if dll.is_file() and filehash(dll)=='031246940c240daee2f5f15432f931092c7404a7069fa4a16843caa3155e79ec':
        _lzo_windows=ctypes.CDLL(str(dll))
        _lzo_windows.lzo1x_dec.restype=ctypes.c_longlong
        _lzo_windows.lzo1x_dec.argtypes=[ctypes.c_char_p,ctypes.c_longlong,ctypes.c_void_p,ctypes.c_longlong]
if os.name!='nt':
    try:
        import ctypes,ctypes.util
        _lzo_system=ctypes.CDLL(ctypes.util.find_library('lzo2') or 'liblzo2.so.2')
        _lzo_system.lzo1x_decompress_safe.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.c_void_p]
        _lzo_system.lzo1x_decompress_safe.restype=ctypes.c_int
    except (OSError,AttributeError):_lzo_system=None
def lzo_decompress(data,size):
    if _lzo_windows is not None:
        buf=ctypes.create_string_buffer(size)
        if _lzo_windows.lzo1x_dec(data,len(data),buf,size)!=size:raise ValueError('LZO decompression failed')
        return buf.raw
    if _lzo_system is None:return lzo_python(data,size)
    buf=ctypes.create_string_buffer(size);out=ctypes.c_size_t(size)
    result=_lzo_system.lzo1x_decompress_safe(data,len(data),buf,ctypes.byref(out),None)
    if result or out.value!=size:raise ValueError('LZO decompression failed')
    return buf.raw


def main():
    import argparse,signal
    ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True)
    for name in ['status','install','uninstall']:g.add_argument('--'+name,action='store_true')
    ap.add_argument('--game',required=True);ap.add_argument('--steam-root');ap.add_argument('--yes',action='store_true');ap.add_argument('--json',action='store_true')
    a,_=ap.parse_known_args()
    def interrupted(signum,frame):raise KeyboardInterrupt('Installation interrupted')
    signal.signal(signal.SIGTERM,interrupted)
    try:
        if a.status:result=status(a.game)
        elif not a.yes:raise ValueError('--yes is required')
        elif a.install:
            def progress(message):
                import re
                m=re.search(r'(\d+)/(\d+)',message)
                print('@hps progress '+str(int(90*int(m[1])/int(m[2])))+' '+message if m else message,flush=True)
            r=install(a.game,Path(__file__).resolve().with_name('payload.zip'),progress)
            result=dict(ok=True,installed=True,version=r['version'],launch_line='',notes=['2차 검수 · 번역 이미지 165장과 연관 재질 11장을 적용했습니다.'],warnings=[],receipt=dict(markers=[RECORD],files=r['files'],cleanup=[RECORD]))
        else:result=uninstall(a.game,lambda s:print(s,flush=True))
        print(json.dumps(result,ensure_ascii=False),flush=True);return 0
    except BaseException as e:
        code='needs_proton' if 'Windows판' in str(e) else 'install_error'
        print(json.dumps(dict(ok=False,error=str(e) or type(e).__name__,code=code),ensure_ascii=False),flush=True);return 1
if __name__=='__main__':sys.exit(main())
