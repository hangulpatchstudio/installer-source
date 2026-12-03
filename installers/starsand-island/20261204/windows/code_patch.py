"""Guarded, reversible replacement of confirmed player-visible IL2CPP literals.

Only the literal length field and its existing byte allocation may change. No
native instructions, offsets, IDs, or other metadata fields are relocated.
"""
import hashlib,os,struct,uuid
from pathlib import Path

RELATIVE=Path('StarsandIsland_Data/il2cpp_data/Metadata/global-metadata.dat')
def digest(data):return hashlib.sha256(data).hexdigest()

def transform(raw,rules):
    if len(raw)<24:raise RuntimeError('게임 알림 파일이 올바르지 않아요.')
    magic,version,offset,size,data_offset,data_size=struct.unpack_from('<6I',raw)
    if magic!=0xFAB11BAF or version!=31 or size%8 or offset+size>len(raw) or data_offset+data_size>len(raw):
        raise RuntimeError('지원하지 않는 게임 알림 파일이에요. 새 한글패치를 확인해 주세요.')
    result=bytearray(raw);count=0
    for rule in rules:
        before=rule['before'].encode('utf-8');after=rule['after'].encode('utf-8')
        if not before or not after or len(after)>len(before):raise RuntimeError('알림 번역 데이터가 올바르지 않아요.')
        hits=[]
        for record in range(offset,offset+size,8):
            length,index=struct.unpack_from('<II',raw,record)
            if index+length>data_size:raise RuntimeError('게임 알림 파일의 문자열 범위가 올바르지 않아요.')
            if length==len(before) and raw[data_offset+index:data_offset+index+length]==before:hits.append((record,index))
        if len(hits)!=1:raise RuntimeError('현재 게임의 알림 원문이 달라요. 게임 파일 확인 또는 새 한글패치가 필요해요.')
        record,index=hits[0]
        for other in range(offset,offset+size,8):
            if other==record:continue
            other_length,other_index=struct.unpack_from('<II',raw,other)
            if max(index,other_index)<min(index+len(before),other_index+other_length):
                raise RuntimeError('게임 알림 문자열이 다른 데이터와 공간을 공유해 수정을 중단했어요.')
        struct.pack_into('<I',result,record,len(after))
        result[data_offset+index:data_offset+index+len(before)]=after+b'\0'*(len(before)-len(after))
        count+=1
    assert len(result)==len(raw)
    return bytes(result),count

def write_atomic(path,data):
    path=Path(path);tmp=path.with_name(path.name+'.hps-'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_bytes(data)
        if digest(tmp.read_bytes())!=digest(data):raise RuntimeError('게임 알림 파일 복사 검증에 실패했어요.')
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()

def install(game,storage,rules,previous=None):
    path=Path(game).resolve()/RELATIVE
    raw=path.read_bytes();current=digest(raw)
    source=raw
    if previous and current==previous.get('patched_sha256'):
        backup=Path(previous['backup'])
        if not backup.is_file() or digest(backup.read_bytes())!=previous.get('original_sha256'):
            raise RuntimeError('알림 원본 백업을 확인할 수 없어요. 설치 기록을 보존해 주세요.')
        source=backup.read_bytes()
    updated,count=transform(source,rules)
    if digest(updated)==current:return previous,False
    storage=Path(storage);storage.mkdir(parents=True,exist_ok=True)
    original=digest(source);backup=storage/('metadata-'+original+'.dat')
    if not backup.exists():write_atomic(backup,source)
    if digest(backup.read_bytes())!=original:raise RuntimeError('게임 알림 원본 백업이 일치하지 않아요.')
    before_backup=storage/('metadata-'+current+'.dat')
    if not before_backup.exists():write_atomic(before_backup,raw)
    if digest(before_backup.read_bytes())!=current:raise RuntimeError('설치 직전 알림 파일 백업이 일치하지 않아요.')
    info=dict(path=str(path),backup=str(backup),original_sha256=original,patched_sha256=digest(updated),count=count,
              previous_backup=str(before_backup),previous_sha256=current)
    write_atomic(path,updated)
    return info,True

def rollback(info):
    path=Path(info['path']);backup=Path(info['previous_backup'])
    if digest(path.read_bytes())!=info['patched_sha256']:raise RuntimeError('설치 중 게임 알림 파일이 변경됐어요.')
    raw=backup.read_bytes()
    if digest(raw)!=info['previous_sha256']:raise RuntimeError('설치 직전 백업이 일치하지 않아요.')
    write_atomic(path,raw)

def restore(info,log=print):
    if not info:return False
    path=Path(info['path']);backup=Path(info['backup'])
    if not path.is_file():return False
    current=digest(path.read_bytes())
    if current==info['original_sha256']:return True
    if current!=info['patched_sha256']:
        log('게임이 업데이트한 알림 파일은 그대로 뒀어요.')
        return False
    if not backup.is_file() or digest(backup.read_bytes())!=info['original_sha256']:
        raise RuntimeError('알림 원본 백업을 확인할 수 없어 복원을 중단했어요.')
    write_atomic(path,backup.read_bytes())
    log('게임 알림을 설치 전 원문으로 되돌렸어요.')
    return True
