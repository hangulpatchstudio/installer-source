"""Blood West 한글패치 설치 마법사 — 화면 배율·작업 영역에 맞춰 나온다(README 작업 규칙 15). 본보기: tools/dressmaker/installer/installer.py"""
from pathlib import Path
import ctypes, json, queue, re, sys, threading, zipfile
import tkinter as tk
from tkinter import ttk, filedialog
HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
sys.path.insert(0, str(HERE))
from engine import install, uninstall, EXE
with zipfile.ZipFile(HERE / 'payload.zip') as _archive:
    _MAN = json.loads(_archive.read('manifest.json')); VERSION = _MAN['version']
BG, FG, DIM, BOX = '#251d19', '#f6e7d2', '#d7bd98', '#191511'

def discover():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: roots.append(Path(winreg.QueryValueEx(k, 'SteamPath')[0]))
    except OSError: pass
    roots += [Path(r'C:\Program Files (x86)\Steam'), Path(r'C:\Program Files\Steam')]
    libraries = list(roots)
    for root in roots:
        vdf = root / 'steamapps/libraryfolders.vdf'
        if vdf.exists(): libraries += [Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding='utf-8'))]
    for lib in libraries:
        game = lib / 'steamapps/common/Blood West'
        if (game / EXE).is_file(): return str(game)
    return ''

class Wizard:
    def __init__(self):
        self.root = tk.Tk(); self.root.title('Blood West 한글패치 설치 — SummerSpring'); self.root.configure(bg=BG)
        # 창을 작업 영역 안에 맞추고 크기를 바꿀 수 있게 하며, 버튼 줄을 먼저(아래에) 놓아 모자라면 로그 칸이 줄게 한다(작업 규칙 15).
        self.fit(760, 660)
        self.q = queue.Queue(); self.busy = False
        style = ttk.Style(); style.theme_use('clam'); style.configure('TButton', font=('맑은 고딕', 11), padding=8)
        # 창이 낮으면 배너(760×220)를 절반으로, 더 낮으면 빼서 설치 폴더 칸까지 보이게 한다.
        self.banner = tk.PhotoImage(file=str(HERE / 'banner.png'))
        if self.h >= 560: tk.Label(self.root, image=self.banner, borderwidth=0).pack()
        elif self.h >= 440: self.banner_small = self.banner.subsample(2); tk.Label(self.root, image=self.banner_small, borderwidth=0, bg=BG).pack(fill='x')
        panel = tk.Frame(self.root, bg=BG, padx=24, pady=12); panel.pack(fill='both', expand=True)
        row = tk.Frame(panel, bg=BG); row.pack(side='bottom', fill='x', pady=(12, 0))
        self.remove = ttk.Button(row, text='한글패치 제거', command=lambda: self.start(False)); self.remove.pack(side='left')
        self.button = ttk.Button(row, text='한글패치 설치', command=lambda: self.start(True)); self.button.pack(side='right')
        self.status = tk.Label(row, text='설치할 준비가 되었습니다.', font=('맑은 고딕', 10), fg=DIM, bg=BG); self.status.pack(side='left', padx=12)
        tk.Label(panel, text='Blood West  ·  한글패치 ' + _MAN['stage'], font=('맑은 고딕', 17, 'bold'), fg=FG, bg=BG).pack(anchor='w')
        tk.Label(panel, text='SummerSpring  /  ' + VERSION + ' 패치버전\n한글 글꼴 ' + str(_MAN['fonts']) + '종을 포함합니다. 영문·숫자는 게임의 원래 글꼴 그대로 나옵니다.', font=('맑은 고딕', 10), justify='left', fg=DIM, bg=BG).pack(anchor='w', pady=(5, 12))
        tk.Label(panel, text='1. 게임을 종료하고 설치 폴더를 확인해 주세요.', font=('맑은 고딕', 11), fg=FG, bg=BG).pack(anchor='w')
        row = tk.Frame(panel, bg=BG); row.pack(fill='x', pady=8)
        self.path = tk.StringVar(value=discover()); self.entry = ttk.Entry(row, textvariable=self.path, font=('맑은 고딕', 10)); self.entry.pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='폴더 선택', command=self.browse).pack(side='left', padx=(8, 0))
        tk.Label(panel, text='2. 설치 후 스팀에서 게임을 실행하면 처음부터 한국어로 나옵니다.' + ((' ' + _MAN['comparison_hint']) if _MAN.get('comparison_hint') else '') + '\n게임 원본을 덮어쓰지 않으며 업데이트 후에도 추가한 패치 파일은 유지됩니다.\n업데이트로 새로 생기거나 바뀐 문장은 후속 번역이 필요할 수 있습니다.', font=('맑은 고딕', 10), justify='left', fg=DIM, bg=BG, wraplength=700).pack(anchor='w', pady=(0, 10))
        self.logbox = tk.Text(panel, height=7, font=('맑은 고딕', 9), bg=BOX, fg=FG, wrap='word', relief='flat', state='disabled'); self.logbox.pack(fill='both', expand=True)
        self.root.protocol('WM_DELETE_WINDOW', lambda: None if self.busy else self.root.destroy()); self.root.after(70, self.poll)
    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        try:
            from ctypes import wintypes
            rc = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0): return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception: pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48
    def fit(self, w, h):
        left, top, aw, ah = self.workarea()
        w = max(1, min(w, aw - 16)); h = max(1, min(h, ah - 48))  # 제목 표시줄·테두리 몫을 남긴다
        self.h = h
        self.root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
        self.root.minsize(min(w, 520), min(h, 360)); self.root.resizable(True, True)
    def browse(self):
        p = filedialog.askdirectory(title='Blood West 설치 폴더', initialdir=self.path.get())
        if p: self.path.set(p)
    def start(self, apply):
        if self.busy: return
        self.busy = True; self.button.config(state='disabled'); self.remove.config(state='disabled'); self.status.config(text='설치 중…' if apply else '제거 중…')
        path = self.path.get()
        def work():
            try:
                if apply: install(path, HERE / 'payload.zip', lambda s: self.q.put(('log', s)))
                else:
                    result = uninstall(path, lambda s: self.q.put(('log', s)))
                    if result['preserved_modified']:
                        self.q.put(('done', '수정된 파일을 보존했습니다. 로그를 확인해 주세요.'))
                        return
                self.q.put(('done', '설치 완료 — 게임을 실행해 주세요.' if apply else '제거 완료'))
            except Exception as e: self.q.put(('error', str(e)))
        threading.Thread(target=work, daemon=True).start()
    def poll(self):
        while not self.q.empty():
            kind, text = self.q.get(); self.logbox.config(state='normal'); self.logbox.insert('end', text + '\n'); self.logbox.see('end'); self.logbox.config(state='disabled')
            if kind != 'log':
                self.busy = False; self.button.config(state='normal'); self.remove.config(state='normal'); self.status.config(text=text if kind == 'done' else '설치하지 못했습니다. 로그를 확인해 주세요.')
        self.root.after(70, self.poll)
    def run(self): self.root.mainloop()
if __name__ == '__main__': Wizard().run()
