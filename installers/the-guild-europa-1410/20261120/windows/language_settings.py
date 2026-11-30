"""Persist Unreal's language setting without touching the running Steam client."""
import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile

KEYS=('culture','language','locale')

def ensure_game_closed():
    r=subprocess.run(['tasklist','/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
    if r.returncode:raise ValueError('게임 실행 상태를 확인하지 못했습니다.')
    if re.search(rb'(?i)"Europa1410(?:-Win64-Shipping)?\.exe"',r.stdout):
        raise ValueError('게임을 종료한 뒤 다시 눌러 주세요. Steam은 켜 두셔도 됩니다.')

def config_path():
    return Path(os.environ['LOCALAPPDATA'])/'Europa1410/Saved/Config/Windows/GameUserSettings.ini'

def decode(raw):
    encoding='utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else ('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
    return raw.decode(encoding),encoding

def scan(text):
    result=[];section=''
    for i,line in enumerate(text.splitlines(keepends=True)):
        h=re.match(r'\s*\[([^]]+)\]',line)
        if h:section=h[1].lower()
        elif section=='internationalization':
            m=re.match(r'\s*(culture|language|locale)\s*=\s*([^;\r\n]*)(?:;[^\r\n]*)?',line,re.I)
            if m:result.append((i,m[1].lower(),m[2].strip().strip('"'),line))
    return result

def apply(text,values):
    lines=text.splitlines(keepends=True);newline='\r\n' if '\r\n' in text else '\n'
    indices={i for i,key,value,line in scan(text) if key in values}
    lines=[line for i,line in enumerate(lines) if i not in indices]
    at=next((i+1 for i,line in enumerate(lines) if re.match(r'\s*\[Internationalization\]',line,re.I)),None)
    if at is None:
        if lines and not lines[-1].endswith(('\n','\r')):lines[-1]+=newline
        lines.append('[Internationalization]'+newline);at=len(lines)
    inserted=[]
    for key,rawlines in values.items():inserted.extend(line if line.endswith(('\n','\r')) else line+newline for line in rawlines)
    lines[at:at]=inserted
    return ''.join(lines)

def prepare(previous=None):
    ensure_game_closed();path=config_path();before=path.read_bytes() if path.exists() else None
    text,encoding=decode(before or b'')
    # 2026-11-20: 설치 기록의 Windows 계정이 지금과 다르면(Windows 재설치·계정 변경 — 게임은 다른 드라이브에 남은 경우)
    # 옛 계정 설정은 되돌릴 수 없으니, 이 계정의 설정은 처음 설치처럼 다룬다. 전에는 여기서 막혀 업데이트·제거가 모두 안 됐다.
    if previous and str(path)!=previous['path']:previous=None
    original={key:[line for _,k,_,line in scan(text) if k==key] for key in KEYS}
    record=previous or {'path':str(path),'original':original,'existed':before is not None}
    after=apply(text,{key:[key.capitalize()+'=ko'] for key in KEYS}).encode(encoding)
    if not previous:
        # Exact restore only if nothing else changed; otherwise restore owned keys only.
        record['before']=base64.b64encode(before).decode() if before is not None else None
    exact=not previous or (previous.get('applied') and before==base64.b64decode(previous['applied']))
    record=dict(record,applied=base64.b64encode(after).decode() if exact else None)
    return path,before,after,record

def write(path,before,after):
    if before==after:return
    ensure_game_closed()
    current=path.read_bytes() if path.exists() else None
    if current!=before:raise ValueError('게임 설정이 변경되었습니다. 게임을 종료하고 다시 시도하세요.')
    if after is None:
        if path.exists():path.unlink()
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='europa-ko-',delete=False) as f:
        tmp=Path(f.name);f.write(after)
    try:os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()

def prepare_remove(record):
    ensure_game_closed();path=config_path()
    if str(path)!=record['path']:   # 다른 계정에서 설치한 기록 — 이 계정의 설정은 우리가 바꾼 적이 없어 그대로 둔다
        before=path.read_bytes() if path.exists() else None
        return path,before,before
    before=path.read_bytes() if path.exists() else None
    if before is None:return path,before,before
    if record.get('applied') and before==base64.b64decode(record['applied']):
        return path,before,base64.b64decode(record['before']) if record['before'] is not None else None
    text,encoding=decode(before)
    current={key:[value for _,k,value,_ in scan(text) if k==key] for key in KEYS}
    restore={key:record['original'][key] for key in KEYS if current[key] and all(v.lower()=='ko' for v in current[key])}
    after=apply(text,restore).encode(encoding) if restore else before
    return path,before,after
