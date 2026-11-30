"""Responsive Outlast PC installation wizard; shared verified Deck/PC engine."""
from pathlib import Path
import ctypes,os,queue,re,sys,threading,tkinter as tk
from tkinter import ttk,filedialog
from PIL import Image,ImageTk
from engine import install,uninstall,VERSION
HERE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
PACKAGE=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else HERE
BG='#101814';FG='#d5dbcf'
def discover():
    roots=[]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:roots.append(Path(winreg.QueryValueEx(k,'SteamPath')[0]))
    except (OSError,ImportError):pass
    roots += [Path(r'C:\Program Files (x86)\Steam'),Path(r'C:\Program Files\Steam')]
    for root in list(roots):
        p=root/'steamapps/libraryfolders.vdf'
        if p.exists():roots.extend(Path(s.replace('\\\\','\\')) for s in re.findall(r'"path"\s+"([^"]+)"',p.read_text('utf-8')))
    for root in roots:
        p=root/'steamapps/common/Outlast'
        if (p/'Binaries/Win64/OLGame.exe').is_file():return str(p)
    return ''
class Wizard:
    def __init__(self):
        self.root=tk.Tk();self.root.title('Outlast 한글패치 — SummerSpring');self.root.configure(bg=BG)
        self.fit(760,640);self.q=queue.Queue();self.busy=False
        style=ttk.Style();style.theme_use('clam');style.configure('TButton',font=('맑은 고딕',11),padding=8)
        footer=tk.Frame(self.root,bg=BG,padx=20,pady=12);footer.pack(side='bottom',fill='x')
        self.status=tk.Label(footer,text='게임을 종료한 뒤 설치해 주세요.',font=('맑은 고딕',10),fg=FG,bg=BG,anchor='w');self.status.pack(fill='x',pady=(0,8))
        buttons=tk.Frame(footer,bg=BG);buttons.pack(fill='x')
        self.remove=ttk.Button(buttons,text='한글패치 제거',command=lambda:self.start(False));self.remove.pack(side='left')
        self.button=ttk.Button(buttons,text='한글패치 설치',command=lambda:self.start(True));self.button.pack(side='right')
        if self.h>=510:
            header=tk.Frame(self.root,bg='#050906',height=160);header.pack(fill='x');header.pack_propagate(False)
            with Image.open(HERE/'steam-header.jpg') as img:self.banner=ImageTk.PhotoImage(img.resize((342,160),Image.Resampling.LANCZOS))
            tk.Label(header,image=self.banner,bg='#050906',borderwidth=0).pack(side='left')
            tk.Label(header,text='OUTLAST\n한글 번역 SummerSpring',font=('맑은 고딕',17),justify='left',fg=FG,bg='#050906').pack(side='left',padx=22)
        panel=tk.Frame(self.root,bg=BG,padx=20,pady=12);panel.pack(fill='both',expand=True)
        tk.Label(panel,text='아웃라스트 · 한글패치 2차 검수',font=('맑은 고딕',17,'bold'),fg=FG,bg=BG).pack(anchor='w')
        tk.Label(panel,text=VERSION+' 패치버전 · 본편 + 내부 고발자\n한글 글꼴 · 번역 이미지 165장 · 연관 재질 11장',font=('맑은 고딕',10),justify='left',fg=FG,bg=BG).pack(anchor='w',pady=(4,10))
        tk.Label(panel,text='게임 설치 폴더',font=('맑은 고딕',11),fg=FG,bg=BG).pack(anchor='w')
        row=tk.Frame(panel,bg=BG);row.pack(fill='x',pady=6)
        self.path=tk.StringVar(value=discover());self.entry=ttk.Entry(row,textvariable=self.path,font=('맑은 고딕',10));self.entry.pack(side='left',fill='x',expand=True)
        self.browse_button=ttk.Button(row,text='폴더 선택',command=self.browse);self.browse_button.pack(side='left',padx=(8,0))
        tk.Label(panel,text='원본을 백업하고 한글패치를 적용합니다. 제거하면 원본으로 복원합니다.\n설치 후 Steam에서 평소처럼 실행하세요. 저장 데이터는 유지됩니다.\n게임 업데이트로 패치가 풀리면 새 배포물을 확인해 주세요.',font=('맑은 고딕',10),justify='left',fg=FG,bg=BG).pack(anchor='w',pady=(2,6))
        self.logbox=tk.Text(panel,height=5,font=('맑은 고딕',9),bg='#070d09',fg=FG,wrap='word',relief='flat',state='disabled');self.logbox.pack(fill='both',expand=True)
        self.root.protocol('WM_DELETE_WINDOW',lambda:None if self.busy else self.root.destroy());self.root.after(70,self.poll)
    def workarea(self):
        try:
            from ctypes import wintypes
            rc=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30,0,ctypes.byref(rc),0):return rc.left,rc.top,rc.right-rc.left,rc.bottom-rc.top
        except Exception:pass
        return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()-48
    def fit(self,w,h):
        left,top,aw,ah=self.workarea();w=max(1,min(w,aw-16));h=max(1,min(h,ah-48));self.h=h
        self.root.geometry(f'{w}x{h}+{left+max(0,(aw-w)//2-8)}+{top+max(0,(ah-h)//2-24)}');self.root.minsize(min(w,620),min(h,360));self.root.resizable(True,True)
    def browse(self):
        p=filedialog.askdirectory(title='Outlast 설치 폴더',initialdir=self.path.get())
        if p:self.path.set(p)
    def start(self,apply):
        if self.busy:return
        self.busy=True
        for w in [self.button,self.remove,self.browse_button,self.entry]:w.config(state='disabled')
        self.status.config(text='설치 중…' if apply else '제거 중…');path=self.path.get()
        def work():
            try:
                if apply:install(path,PACKAGE/'payload.zip',lambda s:self.q.put(('log',s)))
                else:uninstall(path,lambda s:self.q.put(('log',s)))
                self.q.put(('done','설치 완료 — Steam에서 게임을 실행해 주세요.' if apply else '제거 완료 — 게임 원본으로 복원했습니다.'))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        while not self.q.empty():
            kind,text=self.q.get();self.logbox.config(state='normal');self.logbox.insert('end',text+'\n');self.logbox.see('end');self.logbox.config(state='disabled')
            if kind!='log':
                self.busy=False
                for w in [self.button,self.remove,self.browse_button,self.entry]:w.config(state='normal')
                self.status.config(text=text if kind=='done' else '작업을 완료하지 못했습니다. 아래 기록을 확인해 주세요.')
        self.root.after(70,self.poll)
    def run(self):self.root.mainloop()
if __name__=='__main__':Wizard().run()
