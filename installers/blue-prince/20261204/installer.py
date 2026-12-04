"""Self-contained, reversible installer for the Blue Prince Korean patch."""
from pathlib import Path, PurePosixPath
import ctypes, hashlib, json, os, queue, re, shutil, sys, tempfile, threading, zipfile
import tkinter as tk
from tkinter import ttk, filedialog
import gamepass
HERE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
PAYLOAD=(Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else HERE)/'payload.zip'
EXE='BLUE PRINCE.exe'
RECORD='BepInEx/plugins/SummerSpring.BluePrince/installed_manifest.json'
with zipfile.ZipFile(PAYLOAD) as _archive:
    _manifest=json.loads(_archive.read('manifest.json'));VERSION=_manifest['version'];TR_ROUND=_manifest['tr_round']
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
    editions = {}
    for lib in libraries:
        game=lib/'steamapps/common/Blue Prince'
        if (game/EXE).is_file():
            editions[f'Steam · {game}'] = str(game)
    for game in gamepass.discover():
        editions[f'Xbox 앱 · PC Game Pass · {game}'] = str(game)
    return editions
from engine import install, uninstall

class Wizard:
    def __init__(self):
        self.root=tk.Tk();self.root.title('Blue Prince 한글패치 설치 — SummerSpring');self.root.configure(bg='#17232e')
        self.fit(760,660)
        self.q=queue.Queue();self.busy=False
        style=ttk.Style();style.theme_use('clam');style.configure('TButton',font=('맑은 고딕',11),padding=8)
        self.banner=tk.PhotoImage(file=str(HERE/'banner.png'))
        if self.h>=560:tk.Label(self.root,image=self.banner,borderwidth=0).pack()
        elif self.h>=440:
            self.banner_small=self.banner.subsample(2)
            tk.Label(self.root,image=self.banner_small,borderwidth=0,bg='#17232e').pack(fill='x')
        panel=tk.Frame(self.root,bg='#17232e',padx=24,pady=12);panel.pack(fill='both',expand=True)
        actions=tk.Frame(panel,bg='#17232e');actions.pack(side='bottom',fill='x',pady=(12,0))
        self.remove=ttk.Button(actions,text='한글패치 제거',command=lambda:self.start(False));self.remove.pack(side='left')
        self.button=ttk.Button(actions,text='한글패치 설치',command=lambda:self.start(True));self.button.pack(side='right')
        self.status=tk.Label(actions,text='설치할 준비가 되었습니다.',font=('맑은 고딕',10),fg='#c6d0d7',bg='#17232e');self.status.pack(side='left',padx=12)
        tk.Label(panel,text=f'Blue Prince  ·  한글패치 {TR_ROUND}차 검수',font=('맑은 고딕',17,'bold'),fg='#eee5ce',bg='#17232e').pack(anchor='w')
        tk.Label(panel,text='SummerSpring  /  '+VERSION+'\n한글 글꼴·이미지 1,104장·영상 자막을 포함합니다.',font=('맑은 고딕',10),justify='left',fg='#c6d0d7',bg='#17232e').pack(anchor='w',pady=(5,12))
        tk.Label(panel,text='1. 게임을 종료하고 적용할 판 또는 설치 폴더를 선택하세요.',font=('맑은 고딕',11),fg='#eee5ce',bg='#17232e').pack(anchor='w')
        row=tk.Frame(panel,bg='#17232e');row.pack(fill='x',pady=8)
        self.editions=discover()
        self.path=tk.StringVar(value=next(iter(self.editions)) if len(self.editions)==1 else '')
        self.entry=ttk.Combobox(row,textvariable=self.path,values=list(self.editions),font=('맑은 고딕',10));self.entry.pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='폴더 선택',command=self.browse).pack(side='left',padx=(8,0))
        tk.Label(panel,text='2. 설치한 판에 맞춰 Steam 또는 Xbox 앱에서 게임을 실행하세요.\n게임 중 F1을 누르면 한글과 영어 원문을 전환할 수 있습니다.',font=('맑은 고딕',10),justify='left',fg='#c6d0d7',bg='#17232e').pack(anchor='w',pady=(0,10))
        self.logbox=tk.Text(panel,height=7,font=('맑은 고딕',9),bg='#101923',fg='#d9e3e8',wrap='word',relief='flat',state='disabled');self.logbox.pack(fill='both',expand=True)
        self.root.protocol('WM_DELETE_WINDOW',lambda:None if self.busy else self.root.destroy());self.root.after(70,self.poll)
    def workarea(self):
        try:
            from ctypes import wintypes
            rc=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30,0,ctypes.byref(rc),0):return rc.left,rc.top,rc.right-rc.left,rc.bottom-rc.top
        except Exception:pass
        return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()-48
    def fit(self,w,h):
        left,top,aw,ah=self.workarea()
        w=max(1,min(w,aw-16));h=max(1,min(h,ah-48))
        self.h=h
        self.root.geometry(f'{w}x{h}+{left+max(0,(aw-w)//2-8)}+{top+max(0,(ah-h)//2-32)}')
        self.root.minsize(min(w,520),min(h,360));self.root.resizable(True,True)
    def browse(self):
        p=filedialog.askdirectory(title='Blue Prince 설치 폴더',initialdir=self.editions.get(self.path.get(),self.path.get()))
        if p:self.path.set(p)
    def start(self,apply):
        if self.busy:return
        value=self.path.get().strip()
        if not value:
            self.status.config(text='적용할 게임판을 선택해 주세요.')
            self.entry.focus_set()
            return
        self.busy=True;self.button.config(state='disabled');self.remove.config(state='disabled');self.status.config(text='설치 중…' if apply else '제거 중…')
        path=self.editions.get(value,value)
        def work():
            try:
                if apply:install(path,PAYLOAD,lambda s:self.q.put(('log',s)))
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
