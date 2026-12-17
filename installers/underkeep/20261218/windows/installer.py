"""Responsive Windows installer. Only the selected game's files are modified."""
from pathlib import Path
import ctypes,json,os,queue,re,sys,threading,zipfile
import tkinter as tk
from tkinter import ttk,filedialog
from PIL import Image,ImageTk
from engine import install,uninstall
HERE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
BG='#101d2b';FG='#eadfc5';MUTED='#b8b39c'
def discover():
 roots=[]
 try:
  import winreg
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:roots.append(Path(winreg.QueryValueEx(k,'SteamPath')[0]))
 except OSError:pass
 roots += [Path('C:/Program Files (x86)/Steam'),Path('C:/Program Files/Steam')]
 libs=list(roots)
 for root in roots:
  p=root/'steamapps/libraryfolders.vdf'
  if p.is_file():libs += [Path(s.replace('\\\\','\\')) for s in re.findall(r'"path"\s+"([^"]+)"',p.read_text('utf-8'))]
 for lib in libs:
  p=lib/'steamapps/common/Underkeep'
  if (p/'underkeep.exe').is_file():return str(p)
 return ''
class Wizard:
 def __init__(self):
  with zipfile.ZipFile(HERE/'payload.zip') as z:self.man=json.loads(z.read('manifest.json'))
  self.root=tk.Tk();self.root.title('Underkeep 한글패치 설치 — SummerSpring');self.root.configure(bg=BG)
  l,t,aw,ah=self.workarea();w=min(800,max(1,aw-20));h=min(660,max(1,ah-48))
  self.root.geometry(f'{w}x{h}+{l+max(0,(aw-w)//2)}+{t+max(0,(ah-h)//2-20)}')
  self.root.minsize(min(w,520),min(h,360));self.root.resizable(True,True)
  self.q=queue.Queue();self.busy=False
  style=ttk.Style();style.theme_use('clam');style.configure('TButton',font=('맑은 고딕',11),padding=(10,7))
  if h>=560:
   banner=tk.Frame(self.root,bg='#0b1723',height=215);banner.pack(fill='x');banner.pack_propagate(False)
   self.art=ImageTk.PhotoImage(Image.open(HERE/'steam-header.jpg'))
   tk.Label(banner,image=self.art,borderwidth=0).pack(side='left')
   tk.Label(banner,text='언더킵\n한글패치',font=('맑은 고딕',24,'bold'),fg='#e5d19e',bg='#0b1723',justify='left').pack(side='left',padx=22)
  panel=tk.Frame(self.root,bg=BG,padx=22,pady=12);panel.pack(fill='both',expand=True)
  bottom=tk.Frame(panel,bg=BG);bottom.pack(side='bottom',fill='x',pady=(8,0))
  self.remove=ttk.Button(bottom,text='한글패치 제거',command=lambda:self.start(False));self.remove.pack(side='left')
  self.button=ttk.Button(bottom,text='한글패치 설치',command=lambda:self.start(True));self.button.pack(side='right')
  self.status=tk.Label(panel,text='게임을 종료하고 설치 폴더를 확인해 주세요.',font=('맑은 고딕',10),bg=BG,fg=MUTED,anchor='w',justify='left',wraplength=720)
  self.status.pack(side='bottom',fill='x',pady=(8,0))
  tk.Label(panel,text='Underkeep  ·  '+self.man['stage'],font=('맑은 고딕',17,'bold'),fg=FG,bg=BG).pack(anchor='w')
  tk.Label(panel,text='한글 번역 SummerSpring  /  패치 '+self.man['version'],font=('맑은 고딕',10),fg=MUTED,bg=BG).pack(anchor='w',pady=(3,8))
  row=tk.Frame(panel,bg=BG);row.pack(fill='x',pady=(0,8))
  self.path=tk.StringVar(value=discover());self.entry=ttk.Entry(row,textvariable=self.path,font=('맑은 고딕',10));self.entry.pack(side='left',fill='x',expand=True)
  self.browse_button=ttk.Button(row,text='폴더 선택',command=self.browse);self.browse_button.pack(side='right',padx=(8,0))
  txt='설치 후 Steam에서 실행하면 바로 한국어로 시작합니다.\n게임 원본과 분리하여 적용합니다. 저장 데이터와 설정은 유지합니다.\n모드 없이, 또는 underkeep-qol 과 함께 쓰는 정식 버전입니다. 모드 프레임워크를 쓰시면 추가 버전을 받아 주세요.'
  self.info=tk.Label(panel,text=txt,justify='left',font=('맑은 고딕',10),fg=FG,bg=BG,wraplength=720);self.info.pack(anchor='w',fill='x',pady=(0,8))
  self.logbox=tk.Text(panel,height=5,font=('맑은 고딕',9),bg='#09131e',fg=FG,relief='flat',wrap='word',state='disabled');self.logbox.pack(fill='both',expand=True)
  self.root.bind('<Configure>',lambda e:self.resize_text(e))
  self.root.protocol('WM_DELETE_WINDOW',self.close);self.poll_id=self.root.after(50,self.poll)
 def close(self):
  if self.busy:return
  self.root.after_cancel(self.poll_id);self.root.destroy()
 def resize_text(self,e):
  if e.widget==self.root:
   self.info.configure(wraplength=max(200,e.width-50));self.status.configure(wraplength=max(200,e.width-50))
 def workarea(self):
  from ctypes import wintypes
  r=wintypes.RECT()
  if ctypes.windll.user32.SystemParametersInfoW(0x30,0,ctypes.byref(r),0):return r.left,r.top,r.right-r.left,r.bottom-r.top
  return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()-48
 def browse(self):
  p=filedialog.askdirectory(title='Underkeep 설치 폴더',initialdir=self.path.get())
  if p:self.path.set(p)
 def start(self,apply):
  if self.busy:return
  self.busy=True
  for b in [self.button,self.remove,self.browse_button]:b.configure(state='disabled')
  self.status.configure(text='설치 중…' if apply else '제거 중…');game=self.path.get()
  def run():
   try:
    if apply:install(game,HERE/'payload.zip',lambda s:self.q.put(('log',s)))
    else:uninstall(game,lambda s:self.q.put(('log',s)))
    self.q.put(('done','설치 완료 — Steam에서 게임을 실행해 주세요.' if apply else '제거 완료 — 게임 원본·저장·설정을 보존했습니다.'))
   except Exception as e:self.q.put(('error',str(e)))
  threading.Thread(target=run,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   kind,msg=self.q.get();self.logbox.configure(state='normal');self.logbox.insert('end',msg+'\n');self.logbox.see('end');self.logbox.configure(state='disabled')
   if kind!='log':
    self.busy=False
    for b in [self.button,self.remove,self.browse_button]:b.configure(state='normal')
    self.status.configure(text=msg)
  self.poll_id=self.root.after(50,self.poll)
 def run(self):self.root.mainloop()
if __name__=='__main__':Wizard().run()
