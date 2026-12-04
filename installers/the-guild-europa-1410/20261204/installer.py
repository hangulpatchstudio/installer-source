"""Standalone, reversible installer for the Europa 1410 loose-pak patch."""
import language_settings
import steam_options
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

HERE=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
REL=Path('Europa1410/Content/Paks')
NAMES=['Europa1410-Windows_P.pak','Europa1410-Windows_P.utoc','Europa1410-Windows_P.ucas']
STATE='europa1410-ko-install.json'
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def bounded(root,rel):
    root=Path(root).resolve(); p=(root/rel).resolve()
    if not p.is_relative_to(root) or p==root:raise ValueError('게임 폴더 밖의 경로입니다.')
    return p
def validate_game(game):
    game=Path(game).resolve()
    if not (game/'Europa1410.exe').is_file() or not (game/REL/'Europa1410-Windows.pak').is_file():
        raise ValueError('Europa1410.exe가 있는 게임 설치 폴더를 선택하세요.')
    bounded(game,REL)
    return game
def install(game,here=HERE,log=print):
    game=validate_game(game); here=Path(here)
    manifest=json.loads((here/'manifest.json').read_text('utf-8'))
    for name in NAMES:
        if sha(here/'files'/name)!=manifest['files'][name]:raise ValueError('패치 파일이 손상되었습니다: '+name)
    state_path=bounded(game,STATE)
    previous=json.loads(state_path.read_text('utf-8')) if state_path.exists() else None
    if previous:
        for name in NAMES:
            if sha(bounded(game,REL/name))!=previous['installed'][name]:
                raise ValueError('설치된 패치가 다른 파일로 바뀌었습니다. 파일을 확인한 뒤 다시 설치하세요.')
    option_path,option_before,option_after,option_record=language_settings.prepare(previous.get('language_settings') if previous else None)
    backup=bounded(game,'europa1410-ko-backup')
    backup.mkdir(exist_ok=True)
    original=previous['original'] if previous else {}
    if not previous:
        if any(backup.iterdir()):raise ValueError('이전 백업 폴더가 남아 있습니다. 백업을 별도로 보관한 뒤 다시 설치하세요.')
        for name in NAMES:
            dst=bounded(game,REL/name)
            original[name]=sha(dst) if dst.exists() else None
            if dst.exists():shutil.copy2(dst,backup/name)
    # Prepare every file before changing any installed file; rollback on failure.
    with tempfile.TemporaryDirectory(prefix='europa1410-ko-') as temp:
        temp=Path(temp); replaced=[]; staged=[]
        try:
            for name in NAMES:
                dst=bounded(game,REL/name)
                if dst.exists():shutil.copy2(dst,temp/name)
                staging=bounded(game,REL/(name+'.hps-new'))
                if staging.exists():raise ValueError('진행 중인 설치 파일이 있습니다: '+staging.name)
                staged.append(staging)
                shutil.copy2(here/'files'/name,staging)
            for name in NAMES:
                os.replace(bounded(game,REL/(name+'.hps-new')),bounded(game,REL/name))
                replaced.append(name);log('설치: '+name)
            language_settings.write(option_path,option_before,option_after)
            state={'version':manifest['version'],'installed':manifest['files'],'original':original,'language_settings':option_record, 'steam_options':previous.get('steam_options') if previous else None}
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=game,prefix='europa1410-ko-',suffix='.tmp',delete=False) as f:
                json.dump(state,f,ensure_ascii=False,indent=2)
                state_temp=Path(f.name)
            os.replace(state_temp,state_path)
        except Exception:
            if (option_path.read_bytes() if option_path.exists() else None)==option_after:
                try:language_settings.write(option_path,option_after,option_before)
                except Exception as rollback_error:log('언어 설정 복원 확인 필요: '+str(rollback_error))
            for name in replaced:
                dst=bounded(game,REL/name)
                if (temp/name).exists():shutil.copy2(temp/name,dst)
                elif dst.exists():dst.unlink()
            raise
        finally:
            for staging in staged:
                if staging.exists():staging.unlink()
    log('설치 완료. 게임 언어를 한국어로 자동 설정했습니다. Steam에서 게임을 실행하세요.')
def uninstall(game,log=print):
    game=validate_game(game); state_path=bounded(game,STATE)
    if not state_path.exists():raise ValueError('이 설치마법사의 설치 기록이 없습니다.')
    state=json.loads(state_path.read_text('utf-8')); backup=bounded(game,'europa1410-ko-backup')
    for name in NAMES:
        dst=bounded(game,REL/name)
        if not dst.is_file() or sha(dst)!=state['installed'][name]:
            raise ValueError('설치 후 변경된 파일이 있어 제거를 멈췄습니다: '+name)
        old=state['original'][name]
        if old and (not (backup/name).is_file() or sha(backup/name)!=old):raise ValueError('이전 패치 백업을 확인할 수 없습니다.')
    language_settings.ensure_game_closed()
    if state.get('language_settings'):
        language_settings.write(*language_settings.prepare_remove(state['language_settings']))
    if state.get('steam_options',{}):
        try:steam_options.remove(state['steam_options'])
        except (ValueError,OSError) as e:log('이전 버전의 Steam 실행 옵션은 유지했습니다. 필요하면 속성에서 -culture=ko를 삭제하세요: '+str(e))
    for name in NAMES:
        dst=bounded(game,REL/name)
        if state['original'][name]:shutil.copy2(backup/name,dst)
        else:dst.unlink()
        log('복원: '+name)
    state_path.unlink()
    # Backup files remain for the user; no recursive removal.
    for name in NAMES:
        p=backup/name
        if p.exists() and sha(p)==state['original'][name]:p.unlink()
    if not any(backup.iterdir()):backup.rmdir()
    log('제거 완료. 게임 언어 설정을 복원했습니다.')
def find_game():
    roots=[]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:
            roots.append(Path(winreg.QueryValueEx(k,'SteamPath')[0]))
    except OSError:pass
    for root in list(roots):
        p=root/'steamapps/libraryfolders.vdf'
        if p.exists():roots.extend(Path(s.replace('\\\\','\\')) for s in re.findall(r'"path"\s+"([^"]+)"',p.read_text('utf-8')))
    for root in roots:
        p=root/'steamapps/common/The Guild - Europa 1410'
        try:return str(validate_game(p))
        except ValueError:pass
    return ''

class Wizard:
    def __init__(self,root):
        self.root=root; self.busy=False; self.events=queue.Queue()
        root.title('더 길드1 리메이크 · 한글패치 설치마법사')
        # 2026-11-03: 화면 배율이 100%보다 크면 Windows 가 740×620 창을 통째로 키워 작업 영역을 넘고, 크기를 못 줄여
        # 아래 설치·제거 버튼이 잘렸다(Probably Stolen 제보, 같은 틀). 창을 작업 영역 안에 맞추고 크기를 바꿀 수 있게 하며,
        # 버튼 줄을 먼저(아래에) 놓아 모자라면 로그 칸이 줄게 한다.
        self.fit(740,620)
        root.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(root);style.theme_use('clam');style.configure('.',font=('맑은 고딕',10))
        body=ttk.Frame(root,padding=22 if self.h>=560 else 12);body.pack(fill='both',expand=True)
        self.status=tk.StringVar(value='게임 폴더를 확인하고 설치를 눌러 주세요.')
        ttk.Label(body,textvariable=self.status,wraplength=680).pack(side='bottom',anchor='w',pady=(8,0))
        controls=ttk.Frame(body);controls.pack(side='bottom',fill='x',pady=(8,0))
        self.remove=ttk.Button(controls,text='패치 제거',command=lambda:self.start(False));self.remove.pack(side='left')
        self.add=ttk.Button(controls,text='한글패치 설치',command=lambda:self.start(True));self.add.pack(side='right')
        ttk.Label(body,text='설치 시 게임 언어를 한국어로 자동 설정합니다.\nSteam 실행 옵션을 입력하거나 Steam을 종료할 필요가 없습니다.',wraplength=680).pack(side='bottom',anchor='w',pady=5)
        # 창이 낮으면 배너(690×145)를 절반으로, 더 낮으면 빼서 설치 폴더 칸까지 보이게 한다.
        banner=HERE/'banner.png'
        if banner.exists() and self.h>=440:
            self.banner=tk.PhotoImage(file=str(banner))
            if self.h<560:self.banner=self.banner.subsample(2)
            ttk.Label(body,image=self.banner).pack(anchor='center')
        ttk.Label(body,text='더 길드1 리메이크: 유로파 1410',font=('맑은 고딕',18,'bold')).pack(anchor='w',pady=(12,3))
        release=json.loads((HERE/'manifest.json').read_text('utf-8'))
        review=f"{release['tr_round']}차 검수" if release['tr_round'] else '초벌 번역'
        ttk.Label(body,text=f"{review} · {release['version']}",foreground='#6c5734').pack(anchor='w')
        ttk.Label(body,text='게임만 종료한 뒤 설치하세요. Steam은 켜 두셔도 됩니다. 기존 게임 파일은 유지하며, 이전 패치가 있으면 백업합니다.',wraplength=680).pack(anchor='w',pady=(12,10))
        row=ttk.Frame(body);row.pack(fill='x');self.path=tk.StringVar(value=find_game())
        self.entry=ttk.Entry(row,textvariable=self.path);self.entry.pack(side='left',fill='x',expand=True)
        self.browse=ttk.Button(row,text='폴더 찾기',command=self.pick);self.browse.pack(side='right',padx=(8,0))
        ttk.Label(body,text='Steam → 관리 → 로컬 파일 탐색에서 열린 폴더를 선택하세요.',foreground='#666').pack(anchor='w',pady=5)
        self.logbox=tk.Text(body,height=7,wrap='word',font=('맑은 고딕',10),state='disabled')
        self.logbox.pack(fill='both',expand=True,pady=8)
        root.after(100,self.poll)
    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        try:
            import ctypes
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
    def pick(self):
        p=filedialog.askdirectory(title='Europa1410.exe가 있는 게임 폴더')
        if p:self.path.set(p)
    def copy(self):self.root.clipboard_clear();self.root.clipboard_append('-culture=ko');self.root.update()
    def start(self,adding):
        if self.busy:return
        try:game=validate_game(self.path.get().strip().strip('"'))
        except Exception as e:messagebox.showerror('폴더 확인',str(e));return
        if not adding and not messagebox.askyesno('패치 제거','한글패치를 제거하고 설치 전 상태로 되돌릴까요?'):return
        self.busy=True
        for w in [self.add,self.remove,self.browse,self.entry]:w.configure(state='disabled')
        self.status.set('작업 중입니다. 창을 닫지 마세요.')
        def worker():
            try:
                if adding:install(game,log=lambda s:self.events.put(('log',s)))
                else:uninstall(game,log=lambda s:self.events.put(('log',s)))
                self.events.put(('done','설치 완료 · 한국어 자동 설정 완료. 게임을 실행하세요.' if adding else '제거 완료 · 언어 설정 복원 완료.'))
            except Exception as e:self.events.put(('done','작업을 완료하지 못했습니다: '+str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        while not self.events.empty():
            kind,msg=self.events.get();self.logbox.configure(state='normal');self.logbox.insert('end',msg+'\n');self.logbox.see('end');self.logbox.configure(state='disabled')
            if kind=='done':
                self.busy=False;self.status.set(msg)
                for w in [self.add,self.remove,self.browse,self.entry]:w.configure(state='normal')
        self.root.after(100,self.poll)
    def close(self):
        if self.busy:messagebox.showinfo('작업 중','파일 작업이 끝난 뒤 닫아 주세요.')
        else:self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();Wizard(root);root.mainloop()
