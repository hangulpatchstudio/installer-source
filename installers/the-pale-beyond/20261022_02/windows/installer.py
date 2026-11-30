"""Self-contained, reversible installer for the Pale Beyond Korean draft."""
from pathlib import Path, PurePosixPath
import ctypes, hashlib, json, os, queue, re, shutil, sys, tempfile, threading, zipfile
import tkinter as tk
from tkinter import ttk, filedialog
HERE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
EXE='The Pale Beyond.exe'
RECORD='BepInEx/plugins/PaleBeyond.Korean/installed_manifest.json'
VERSION='20261022'
def sha(data):return hashlib.sha256(data).hexdigest()
def running():
    if os.name!='nt':return False
    # Read-only process enumeration. Never launch/stop the game from the installer.
    import subprocess
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq '+EXE,'/FO','CSV','/NH'],capture_output=True,text=True,creationflags=0x08000000)
    return '"'+EXE+'"' in r.stdout
def discover():
    roots=[]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:roots.append(Path(winreg.QueryValueEx(k,'SteamPath')[0]))
    except OSError:pass
    roots+=[Path(r'C:\Program Files (x86)\Steam'),Path(r'C:\Program Files\Steam')]
    libraries=list(roots)
    for root in roots:
        vdf=root/'steamapps/libraryfolders.vdf'
        if vdf.exists():libraries += [Path(p.replace('\\\\','\\')) for p in re.findall(r'"path"\s+"([^"]+)"',vdf.read_text(encoding='utf-8'))]
    for lib in libraries:
        game=lib/'steamapps/common/The Pale Beyond'
        if (game/EXE).is_file():return str(game)
    return ''
def validate_game(game):
    game=Path(game).resolve()
    if not (game/EXE).is_file() or not (game/'The Pale Beyond_Data/Managed/Ink-Libraries.dll').is_file():raise ValueError('The Pale Beyond가 설치된 폴더를 선택해 주세요.')
    if running():raise ValueError('게임을 완전히 종료한 뒤 다시 설치해 주세요.')
    return game
def install(game,payload,log=lambda s:None):
    game=validate_game(game)
    old=json.loads((game/RECORD).read_text(encoding='utf-8')) if (game/RECORD).exists() else {'files':{}}
    oldfiles=old['files']; staged={}
    with zipfile.ZipFile(payload) as archive:
        for info in archive.infolist():
            if info.is_dir():continue
            parts=PurePosixPath(info.filename).parts
            if not parts or '..' in parts or ':' in info.filename or '\\' in info.filename or info.filename.startswith('/'):raise ValueError('배포물 경로 검사에 실패했습니다.')
            target=(game/Path(*parts)).resolve()
            if not target.is_relative_to(game):raise ValueError('게임 폴더 밖의 경로입니다.')
            data=archive.read(info);digest=sha(data)
            if target.exists():
                current=sha(target.read_bytes())
                if info.filename not in oldfiles:
                    if current==digest:continue # foreign identical loader: do not take ownership
                    raise ValueError('기존 파일과 충돌합니다: '+info.filename+'\n기존 모드 파일은 변경하지 않았습니다.')
                if current!=oldfiles[info.filename] and current!=digest:raise ValueError('설치 후 수정된 파일입니다: '+info.filename)
            staged[info.filename]=data
    backup={};written=[]
    try:
        for rel,data in staged.items():
            dest=game/rel;backup[rel]=dest.read_bytes() if dest.exists() else None
            dest.parent.mkdir(parents=True,exist_ok=True)
            temp=dest.with_name(dest.name+'.summerspring.tmp');temp.write_bytes(data);temp.replace(dest);written.append(rel)
            log('설치: '+rel)
        owned={**oldfiles,**{p:sha(d) for p,d in staged.items()}}
        manifest={'version':VERSION,'files':owned,'original_assets_modified':False}
        rec=game/RECORD;rec.parent.mkdir(parents=True,exist_ok=True)
        temp=rec.with_suffix('.tmp');temp.write_text(json.dumps(manifest,ensure_ascii=False,indent=1),encoding='utf-8');temp.replace(rec)
        log('완료 — 한글패치 파일 '+str(len(owned))+'개. 게임 원본과 저장 데이터는 그대로입니다.')
        return manifest
    except BaseException:
        for rel in reversed(written):
            dest=game/rel
            if backup[rel] is None:dest.unlink(missing_ok=True)
            else:dest.write_bytes(backup[rel])
        raise
def uninstall(game,log=lambda s:None):
    game=validate_game(game)
    rec=game/RECORD
    if not rec.exists():raise ValueError('이 설치 마법사의 설치 기록이 없습니다.')
    record=json.loads(rec.read_text(encoding='utf-8'));kept=[]
    for rel,digest in record['files'].items():
        p=(game/rel).resolve()
        if not p.is_relative_to(game):raise ValueError('설치 기록의 경로 검사에 실패했습니다.')
        if p.is_file():
            if sha(p.read_bytes())==digest:p.unlink();log('제거: '+rel)
            else:kept.append(rel);log('수정된 파일 보존: '+rel)
    if kept:
        record['files']={p:record['files'][p] for p in kept};rec.write_text(json.dumps(record,ensure_ascii=False,indent=1),encoding='utf-8')
    else:rec.unlink()
    log('한글패치를 제거했습니다. 이후 생성된 설정·로그·다른 모드는 보존했습니다.')

class Wizard:
    def __init__(self):
        self.root=tk.Tk();self.root.title('The Pale Beyond 한글패치 설치 — SummerSpring');self.root.configure(bg='#17232e')
        # 화면 배율이 100%보다 크면 Windows 가 760×660 창을 통째로 키워 작업 영역보다 커지고, 고정 크기라 아래 설치·제거 버튼이 잘렸다
        # (2026-11-03 주인 지시, README 작업 규칙 15). 창을 작업 영역 안에 맞추고 크기를 바꿀 수 있게 하며, 버튼 줄을 먼저(아래에) 놓아 모자라면 로그 칸이 줄게 한다.
        self.fit(760,660)
        self.q=queue.Queue();self.busy=False
        style=ttk.Style();style.theme_use('clam');style.configure('TButton',font=('맑은 고딕',11),padding=8)
        # 창이 낮으면 배너(760×220)를 절반으로, 더 낮으면 빼서 설치 폴더 칸까지 보이게 한다(안내·폴더·버튼에 약 320 이 든다).
        self.banner=tk.PhotoImage(file=str(HERE/'banner.png'))
        if self.h>=560:tk.Label(self.root,image=self.banner,borderwidth=0).pack()
        elif self.h>=440:self.banner_small=self.banner.subsample(2);tk.Label(self.root,image=self.banner_small,borderwidth=0,bg='#325d64').pack(fill='x')
        panel=tk.Frame(self.root,bg='#17232e',padx=24,pady=12);panel.pack(fill='both',expand=True)
        row=tk.Frame(panel,bg='#17232e');row.pack(side='bottom',fill='x',pady=(12,0))
        self.remove=ttk.Button(row,text='한글패치 제거',command=lambda:self.start(False));self.remove.pack(side='left')
        self.button=ttk.Button(row,text='한글패치 설치',command=lambda:self.start(True));self.button.pack(side='right')
        self.status=tk.Label(row,text='설치할 준비가 되었습니다.',font=('맑은 고딕',10),fg='#c6d0d7',bg='#17232e');self.status.pack(side='left',padx=12)
        tk.Label(panel,text='The Pale Beyond  ·  한글패치 2차 검수',font=('맑은 고딕',17,'bold'),fg='#eee5ce',bg='#17232e').pack(anchor='w')
        tk.Label(panel,text='SummerSpring  /  '+VERSION+'\n2차 검수 번역과 한국어 이미지 12장을 포함합니다.',font=('맑은 고딕',10),justify='left',fg='#c6d0d7',bg='#17232e').pack(anchor='w',pady=(5,12))
        tk.Label(panel,text='1. 게임을 종료하고 설치 폴더를 확인해 주세요.',font=('맑은 고딕',11),fg='#eee5ce',bg='#17232e').pack(anchor='w')
        row=tk.Frame(panel,bg='#17232e');row.pack(fill='x',pady=8)
        self.path=tk.StringVar(value=discover());self.entry=ttk.Entry(row,textvariable=self.path,font=('맑은 고딕',10));self.entry.pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='폴더 선택',command=self.browse).pack(side='left',padx=(8,0))
        tk.Label(panel,text='2. 설치 후 스팀에서 평소처럼 게임을 실행하면 한글이 적용됩니다.\n게임 원본을 덮어쓰지 않으며 업데이트 후에도 추가한 패치 파일은 유지됩니다.\n업데이트로 새로 생기거나 바뀐 문장은 후속 번역이 필요할 수 있습니다.',font=('맑은 고딕',10),justify='left',fg='#c6d0d7',bg='#17232e').pack(anchor='w',pady=(0,10))
        self.logbox=tk.Text(panel,height=7,font=('맑은 고딕',9),bg='#101923',fg='#d9e3e8',wrap='word',relief='flat',state='disabled');self.logbox.pack(fill='both',expand=True)
        self.root.protocol('WM_DELETE_WINDOW',lambda:None if self.busy else self.root.destroy());self.root.after(70,self.poll)
    def workarea(self):
        # 작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다.
        try:
            from ctypes import wintypes
            rc=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30,0,ctypes.byref(rc),0):return rc.left,rc.top,rc.right-rc.left,rc.bottom-rc.top
        except Exception:pass
        return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()-48
    def fit(self,w,h):
        left,top,aw,ah=self.workarea()
        w=max(1,min(w,aw-16));h=max(1,min(h,ah-48))  # 제목 표시줄·테두리 몫을 남긴다
        self.h=h
        self.root.geometry(f'{w}x{h}+{left+max(0,(aw-w)//2-8)}+{top+max(0,(ah-h)//2-32)}')
        self.root.minsize(min(w,520),min(h,360));self.root.resizable(True,True)
    def browse(self):
        p=filedialog.askdirectory(title='The Pale Beyond 설치 폴더',initialdir=self.path.get())
        if p:self.path.set(p)
    def start(self,apply):
        if self.busy:return
        self.busy=True;self.button.config(state='disabled');self.remove.config(state='disabled');self.status.config(text='설치 중…' if apply else '제거 중…')
        path=self.path.get()
        def work():
            try:
                if apply:install(path,HERE/'payload.zip',lambda s:self.q.put(('log',s)))
                else:uninstall(path,lambda s:self.q.put(('log',s)))
                self.q.put(('done','설치 완료 — 게임을 실행해 주세요.' if apply else '제거 완료'))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        while not self.q.empty():
            kind,text=self.q.get();self.logbox.config(state='normal');self.logbox.insert('end',text+'\n');self.logbox.see('end');self.logbox.config(state='disabled')
            if kind!='log':
                self.busy=False;self.button.config(state='normal');self.remove.config(state='normal');self.status.config(text=text if kind=='done' else '설치하지 못했습니다. 로그를 확인해 주세요.')
        self.root.after(70,self.poll)
    def run(self):self.root.mainloop()
if __name__=='__main__':Wizard().run()
