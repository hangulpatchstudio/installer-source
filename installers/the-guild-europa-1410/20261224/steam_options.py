"""Surgical VDF edits for this game's launch option only."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

APP='2977260'
OPTION='-culture=ko'
TOKEN=re.compile(r'//[^\r\n]*|"(?:\\.|[^"\\])*"|[{}]|[^\s{}"]+')

def nodes(text):
    tokens=[m for m in TOKEN.finditer(text) if not m.group().startswith('//')]
    i=0
    def value(m):return m.group()[1:-1] if m.group().startswith('"') else m.group()
    def block():
        nonlocal i
        out=[]
        while i<len(tokens) and tokens[i].group()!='}':
            key=tokens[i];i+=1
            if i>=len(tokens):raise ValueError('Steam 설정 형식을 확인할 수 없습니다.')
            val=tokens[i];i+=1
            if val.group()=='{':
                children=block()
                if i>=len(tokens):raise ValueError('Steam 설정이 닫히지 않았습니다.')
                end=tokens[i];i+=1
                out.append((value(key),children,key.start(),end.end(),end.start()))
            else:out.append((value(key),value(val),val.start(),val.end(),None))
        return out
    result=block()
    if i!=len(tokens):raise ValueError('Steam 설정 형식이 올바르지 않습니다.')
    return result

def child(items,name):
    found=[n for n in items if n[0].lower()==name.lower()]
    if len(found)!=1:raise ValueError('Steam 설정 항목을 확인할 수 없습니다: '+name)
    return found[0]

def locate(text):
    n=nodes(text)
    for key in ['UserLocalConfigStore','Software','Valve','Steam','apps',APP]:n=child(n,key)[1]
    return n

def edit(text,adding):
    app=locate(text)
    matches=[n for n in app if n[0].lower()=='launchoptions']
    if len(matches)>1:raise ValueError('실행 옵션 항목이 중복되어 있습니다.')
    if matches:
        n=matches[0];old=n[1]
        if not isinstance(old,str):raise ValueError('실행 옵션 형식이 잘못되었습니다.')
        if adding:
            cultures=re.findall(r'(?i)(?<!\S)-culture=([^\s"]+)',old)
            if cultures and any(c.lower()!='ko' for c in cultures):raise ValueError('다른 언어의 -culture 실행 옵션이 있습니다. 기존 언어 옵션을 지운 뒤 다시 설치하세요.')
            if cultures:return text,False
            new=old+(' ' if old else '')+OPTION
        else:
            new=re.sub(r'(?<!\S)-culture=ko(?=\s|$)','',old,count=1).rstrip()
        return text[:n[2]]+'"'+new+'"'+text[n[3]:],True
    if not adding:return text,False
    # Insert into the exact app block, retaining all unrelated bytes.
    n=nodes(text)
    for key in ['UserLocalConfigStore','Software','Valve','Steam','apps']:n=child(n,key)[1]
    pos=child(n,APP)[4]
    return text[:pos]+'\t"LaunchOptions"\t\t"'+OPTION+'"\n\t\t\t\t\t'+text[pos:],True

def ensure_closed():
    result=subprocess.run(['tasklist','/FI','IMAGENAME eq steam.exe','/FO','CSV','/NH'],capture_output=True,creationflags=0x08000000)
    if result.returncode or b'steam.exe' in result.stdout.lower():
        raise ValueError('실행 옵션을 안전하게 설정하려면 Steam 메뉴에서 종료한 뒤 다시 눌러 주세요. 설정 후 Steam을 다시 실행하면 됩니다.')

def config_path():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:root=Path(winreg.QueryValueEx(k,'SteamPath')[0])
    users=child(nodes((root/'config/loginusers.vdf').read_text('utf-8-sig')),'users')[1]
    recent=[n for n in users if any(x[0].lower()=='mostrecent' and x[1]=='1' for x in n[1])]
    if len(recent)!=1:raise ValueError('최근 Steam 계정을 찾지 못했습니다. Steam에 로그인해 게임을 한 번 실행한 뒤 종료해 주세요.')
    account=int(recent[0][0])-76561197960265728
    if account<0:raise ValueError('Steam 계정 번호가 올바르지 않습니다.')
    return root/'userdata'/str(account)/'config/localconfig.vdf'

def prepare(previous=None):
    ensure_closed();path=config_path()
    before=path.read_bytes();text=before.decode('utf-8')
    after,changed=edit(text,True)
    record=previous or {'path':str(path),'added':changed}
    if previous and str(path)!=previous['path']:raise ValueError('설치 때와 Steam 계정이 다릅니다. 원래 계정으로 전환해 주세요.')
    return path,before,after.encode('utf-8'),record

def write(path,before,after):
    if before==after:return
    ensure_closed()
    if path.read_bytes()!=before:raise ValueError('Steam 설정이 변경되었습니다. Steam을 종료하고 다시 시도하세요.')
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='hps-options-',delete=False) as f:
        tmp=Path(f.name);f.write(after)
    try:os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()

def remove(record):
    if not record or not record['added']:return
    ensure_closed();path=config_path()
    if str(path)!=record['path']:raise ValueError('설치 때 사용한 Steam 계정으로 전환해 주세요.')
    before=path.read_bytes();after,_=edit(before.decode('utf-8'),False)
    write(path,before,after.encode('utf-8'))
