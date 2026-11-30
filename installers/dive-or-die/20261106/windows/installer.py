"""DIVE or DIE - Children of Rain 한글패치 설치 마법사 (SummerSpring).

본보기: tools/probablystolen/installer/installer.py — 창을 작업 영역(작업 표시줄 뺀 화면) 안에 맞추고,
버튼 줄을 먼저 아래에 놓아 창이 낮아도 설치·제거 버튼이 늘 보이게 한다(작업 규칙 15).
시험용: 환경변수 HPS_FAKE_WORKAREA="853x448" 이면 작업 영역을 그 크기로 흉내 낸다.
"""
from pathlib import Path
import ctypes, json, os, queue, re, sys, threading, zipfile
import tkinter as tk
from tkinter import ttk, filedialog

HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
GAME_DIR = 'DIVE or DIE - Children of Rain'
EXE = 'Dive or Die.exe'
with zipfile.ZipFile(HERE / 'payload.zip') as _archive:
    MAN = json.loads(_archive.read('manifest.json'))
VERSION, STAGE = MAN['version'], MAN.get('stage', '')

BG, PANEL, INK, MUTED, ACCENT, LOG_BG = '#0B1A18', '#0B1A18', '#ECE6D8', '#B4C7C1', '#79D2B4', '#081311'
FONT = '맑은 고딕'


def discover():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k:
            roots.append(Path(winreg.QueryValueEx(k, 'SteamPath')[0]))
    except OSError:
        pass
    roots += [Path(r'C:\Program Files (x86)\Steam'), Path(r'C:\Program Files\Steam')]
    libraries = list(roots)
    for root in roots:
        vdf = root / 'steamapps/libraryfolders.vdf'
        if vdf.exists():
            try:
                text = vdf.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            libraries += [Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    for lib in libraries:
        game = lib / 'steamapps/common' / GAME_DIR
        if (game / EXE).is_file():
            return str(game)
    return ''


from engine import install, uninstall


class Wizard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('DIVE or DIE 한글패치 설치 — SummerSpring')
        self.root.configure(bg=BG)
        try:
            self.root.iconbitmap(str(HERE / 'icon.ico'))
        except tk.TclError:
            pass
        self.fit(760, 660)
        self.q = queue.Queue()
        self.busy = False
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', font=(FONT, 11), padding=8)
        # 배너는 760×220. 창이 낮으면 절반으로, 더 낮으면 빼서 설치 폴더 칸과 버튼이 보이게 한다.
        self.banner = tk.PhotoImage(file=str(HERE / 'banner.png'))
        if self.h >= 560:
            tk.Label(self.root, image=self.banner, borderwidth=0, bg=BG).pack()
        elif self.h >= 440:
            self.banner_small = self.banner.subsample(2)
            tk.Label(self.root, image=self.banner_small, borderwidth=0, bg='#08201C').pack(fill='x')
        panel = tk.Frame(self.root, bg=PANEL, padx=24, pady=12)
        panel.pack(fill='both', expand=True)
        # 버튼 줄을 가장 먼저 아래에 붙인다 — 자리가 모자라면 로그 칸이 줄어든다.
        row = tk.Frame(panel, bg=PANEL)
        row.pack(side='bottom', fill='x', pady=(12, 0))
        self.remove = ttk.Button(row, text='한글패치 제거', command=lambda: self.start(False))
        self.remove.pack(side='left')
        self.button = ttk.Button(row, text='한글패치 설치', command=lambda: self.start(True))
        self.button.pack(side='right')
        self.status = tk.Label(row, text='설치할 준비가 되었습니다.', font=(FONT, 10), fg=MUTED, bg=PANEL)
        self.status.pack(side='left', padx=12)
        tk.Label(panel, text='DIVE or DIE  ·  한글패치 ' + STAGE, font=(FONT, 17, 'bold'), fg=INK, bg=PANEL).pack(anchor='w')
        tk.Label(panel, text='SummerSpring  /  ' + VERSION + '\n' + MAN.get('summary', ''), font=(FONT, 10),
                 justify='left', fg=MUTED, bg=PANEL).pack(anchor='w', pady=(5, 12))
        tk.Label(panel, text='1. 게임을 종료하고 설치 폴더를 확인해 주세요.', font=(FONT, 11), fg=INK, bg=PANEL).pack(anchor='w')
        row2 = tk.Frame(panel, bg=PANEL)
        row2.pack(fill='x', pady=8)
        self.path = tk.StringVar(value=discover())
        self.entry = ttk.Entry(row2, textvariable=self.path, font=(FONT, 10))
        self.entry.pack(side='left', fill='x', expand=True)
        ttk.Button(row2, text='폴더 선택', command=self.browse).pack(side='left', padx=(8, 0))
        tk.Label(panel, text='2. 설치 후 스팀에서 평소처럼 게임을 실행하면 한글이 나옵니다.\n'
                             '게임 원본 파일은 바꾸지 않고, 게임 폴더에 BepInEx 와 한글패치 파일만 더합니다.\n'
                             '예전에 설치한 한글패치가 있으면 새 버전으로 바꿉니다.',
                 font=(FONT, 10), justify='left', fg=MUTED, bg=PANEL).pack(anchor='w', pady=(0, 10))
        self.logbox = tk.Text(panel, height=6, font=(FONT, 9), bg=LOG_BG, fg='#D9E6E1', wrap='word', relief='flat',
                              state='disabled')
        self.logbox.pack(fill='both', expand=True)
        self.root.protocol('WM_DELETE_WINDOW', lambda: None if self.busy else self.root.destroy())
        self.root.after(70, self.poll)

    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        fake = os.environ.get('HPS_FAKE_WORKAREA', '').lower().replace(' ', '')
        if 'x' in fake:
            try:
                w, h = (int(v) for v in fake.split('x', 1))
                return 0, 0, w, h
            except ValueError:
                pass
        try:
            from ctypes import wintypes
            rc = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):
                return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception:
            pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def fit(self, w, h):
        left, top, aw, ah = self.workarea()
        w = max(1, min(w, aw - 16))
        h = max(1, min(h, ah - 48))  # 제목 표시줄·테두리 몫을 남긴다
        self.h = h
        self.root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
        self.root.minsize(min(w, 520), min(h, 360))
        self.root.resizable(True, True)

    def browse(self):
        p = filedialog.askdirectory(title='DIVE or DIE 설치 폴더', initialdir=self.path.get() or None)
        if p:
            self.path.set(p)

    def start(self, apply):
        if self.busy:
            return
        self.busy = True
        self.button.config(state='disabled')
        self.remove.config(state='disabled')
        self.status.config(text='설치 중…' if apply else '제거 중…')
        path = self.path.get()

        def work():
            try:
                if apply:
                    install(path, HERE / 'payload.zip', lambda s: self.q.put(('log', s)))
                else:
                    uninstall(path, lambda s: self.q.put(('log', s)))
                self.q.put(('done', '설치 완료 — 게임을 실행해 주세요.' if apply else '제거 완료'))
            except Exception as e:
                self.q.put(('error', str(e)))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            kind, text = self.q.get()
            self.logbox.config(state='normal')
            self.logbox.insert('end', text + '\n')
            self.logbox.see('end')
            self.logbox.config(state='disabled')
            if kind != 'log':
                self.busy = False
                self.button.config(state='normal')
                self.remove.config(state='normal')
                self.status.config(text=text if kind == 'done' else '설치하지 못했습니다. 로그를 확인해 주세요.')
        self.root.after(70, self.poll)

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    Wizard().run()
