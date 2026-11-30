"""Welcome to Elderfield 한글패치 설치 마법사 (SummerSpring) — Claude Opus 5.5, 2026-11-19. 본보기 tools/canemall/release_build/installer.py.
게임 원본 파일은 바꾸지 않는다. 게임 자체 모드 로더 자리(mods/HangulPatchStudio_Korean)에 한글패치 모드만 넣고, 제거 때 그것만 지운다(engine.py).
build_release.py 가 __VERSION__·__STAGE__·__CHANNEL__ 을 채워 dist 용 사본을 만든다.
"""
from pathlib import Path
import json, queue, re, sys, threading, traceback
import engine as E

VERSION = '20261122'
STAGE = '2차 검수'
CHANNEL = 'live'
HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
BASE = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
GAME_DIR_NAME = 'Welcome to Elderfield - Full Game'
TITLE = 'Welcome to Elderfield'   # 제목은 영문 그대로(#466 EQ01) — 사이트·설치 마법사·명판이 따른다


def install(path, log=print, progress=lambda a, b: None):
    return E.install(path, BASE / E.PAYLOAD, log, progress)


def uninstall(path, log=print, progress=lambda a, b: None):
    return E.uninstall(path, log, progress)


def discover() -> str:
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
            libraries += [Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding='utf-8', errors='replace'))]
    for lib in libraries:
        game = lib / 'steamapps/common' / GAME_DIR_NAME
        if (game / E.EXE).is_file() and (game / E.LOADER).is_file():
            return str(game)
    return ''


class Wizard:
    # 게임 타이틀 화면의 밤하늘(짙은 보라)·나무 간판 크림색·등불 주황
    BG = '#1a1426'
    FG = '#f2e6cf'
    SUB = '#c4b49f'
    ACCENT = '#e8893a'
    LOGBG = '#110c1a'
    LOGFG = '#eadfca'
    TROUGH = '#2b2238'

    def __init__(self):
        import tkinter as tk
        from tkinter import ttk, filedialog
        self.tk, self.ttk, self.fd = tk, ttk, filedialog
        self.root = tk.Tk()
        self.root.title(f'{TITLE} 한글패치 설치 — SummerSpring')
        # 작업 규칙 15: 창 크기를 고정하지 않는다 — 작업 영역 안에 맞추고, 버튼 줄을 먼저(아래에) 놓아 모자라면 로그 칸이 준다.
        self.fit(760, 680)
        self.root.configure(bg=self.BG)
        try:
            self.root.iconbitmap(str(HERE / 'icon.ico'))
        except Exception:
            pass
        self.q = queue.Queue()
        self.busy = False
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', font=('맑은 고딕', 11), padding=8)
        style.configure('Lamp.Horizontal.TProgressbar', troughcolor=self.TROUGH, background=self.ACCENT)
        self.banner = tk.PhotoImage(file=str(HERE / 'banner.png'))
        if self.h >= 590:
            tk.Label(self.root, image=self.banner, borderwidth=0).pack()
        elif self.h >= 480:
            self.banner_small = self.banner.subsample(2)
            tk.Label(self.root, image=self.banner_small, borderwidth=0, bg=self.BG).pack()
        panel = tk.Frame(self.root, bg=self.BG, padx=24, pady=12)
        panel.pack(fill='both', expand=True)
        test = '  ·  테스트판' if CHANNEL == 'test' else ''
        tk.Label(panel, text=f'{TITLE}  ·  한글패치 {STAGE}{test}', font=('맑은 고딕', 17, 'bold'), fg=self.FG, bg=self.BG).pack(anchor='w')
        tk.Label(panel, text=f'한글 번역 SummerSpring  /  패치 {VERSION}', font=('맑은 고딕', 10), fg=self.SUB, bg=self.BG).pack(anchor='w', pady=(4, 12))
        tk.Label(panel, text='1. 게임을 끄고, 아래 폴더가 맞는지 확인해 주세요.', font=('맑은 고딕', 11), fg=self.FG, bg=self.BG).pack(anchor='w')
        row = tk.Frame(panel, bg=self.BG)
        row.pack(fill='x', pady=8)
        self.path = tk.StringVar(value=discover())
        ttk.Entry(row, textvariable=self.path, font=('맑은 고딕', 10)).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='폴더 선택', command=self.browse).pack(side='left', padx=(8, 0))
        tk.Label(panel, text='2. [한글패치 설치] 를 누르면 한글 번역·그림·글꼴을 게임의 mods 폴더에 넣어요. 게임 원본 파일은 바꾸지 않아요.\n'
                             '3. 끝나면 스팀에서 평소처럼 게임을 켜면 처음부터 한국어로 나와요.\n'
                             '처음 켤 때는 게임의 모드 로더가 한글패치를 등록하느라 화면이 한 번 다시 열려요.',
                 font=('맑은 고딕', 10), justify='left', fg=self.SUB, bg=self.BG).pack(anchor='w', pady=(0, 8))
        self.bar = ttk.Progressbar(panel, style='Lamp.Horizontal.TProgressbar', maximum=1000)
        self.bar.pack(fill='x', pady=(0, 8))
        self.logbox = tk.Text(panel, height=7, font=('맑은 고딕', 9), bg=self.LOGBG, fg=self.LOGFG, wrap='word', relief='flat', state='disabled')
        self.logbox.pack(fill='both', expand=True)
        row = tk.Frame(panel, bg=self.BG)
        row.pack(side='bottom', fill='x', pady=(12, 0), before=panel.pack_slaves()[0])
        self.remove = ttk.Button(row, text='한글패치 제거', command=lambda: self.start(False))
        self.remove.pack(side='left')
        self.button = ttk.Button(row, text='한글패치 설치', command=lambda: self.start(True))
        self.button.pack(side='right')
        self.status = tk.Label(row, text='설치할 준비가 됐어요.', font=('맑은 고딕', 10), fg=self.SUB, bg=self.BG)
        self.status.pack(side='left', padx=12)
        self.root.protocol('WM_DELETE_WINDOW', lambda: None if self.busy else self.root.destroy())
        self.root.after(80, self.poll)

    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        try:
            import ctypes
            from ctypes import wintypes
            rc = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):  # SPI_GETWORKAREA
                return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception:
            pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def fit(self, w, h):
        left, top, aw, ah = self.workarea()
        w = max(1, min(w, aw - 16)); h = max(1, min(h, ah - 48))
        self.h = h
        self.root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
        self.root.minsize(min(w, 520), min(h, 360))
        self.root.resizable(True, True)

    def browse(self):
        p = self.fd.askdirectory(title='Welcome to Elderfield 설치 폴더', initialdir=self.path.get() or None)
        if p:
            self.path.set(p)

    def start(self, apply: bool):
        if self.busy:
            return
        self.busy = True
        self.button.config(state='disabled')
        self.remove.config(state='disabled')
        self.status.config(text='설치하는 중…' if apply else '지우는 중…')
        self.bar['value'] = 0
        path = self.path.get()

        def work():
            try:
                log = lambda s: self.q.put(('log', s))
                prog = lambda d, t: self.q.put(('prog', int(1000 * d / max(1, t))))
                if apply:
                    install(path, log, prog)
                else:
                    uninstall(path, log, prog)
                self.q.put(('done', '설치가 끝났어요. 게임을 켜 주세요.' if apply else '한글패치를 지웠어요.'))
            except Exception as e:
                self.q.put(('log', str(e)))
                if isinstance(e, PermissionError):
                    self.q.put(('log', '게임 폴더에 쓸 권한이 없어요. 설치 프로그램을 마우스 오른쪽 단추 → [관리자 권한으로 실행] 으로 다시 켜 주세요.'))
                elif not isinstance(e, (ValueError, LookupError, RuntimeError)):
                    self.q.put(('log', traceback.format_exc(limit=3)))
                self.q.put(('error', '설치하지 못했어요.' if apply else '지우지 못했어요.'))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            kind, val = self.q.get()
            if kind == 'prog':
                self.bar['value'] = val
                continue
            self.logbox.config(state='normal')
            self.logbox.insert('end', str(val) + '\n')
            self.logbox.see('end')
            self.logbox.config(state='disabled')
            if kind in ('done', 'error'):
                self.busy = False
                self.button.config(state='normal')
                self.remove.config(state='normal')
                self.status.config(text=val)
        self.root.after(80, self.poll)

    def run(self):
        self.root.mainloop()


def cli(argv):
    """창 없이: --install|--uninstall <게임 폴더> [--result 파일] — 시험·자동화용. 결과는 JSON."""
    action, game = argv[0], argv[1]
    result = argv[argv.index('--result') + 1] if '--result' in argv else ''
    lines = []

    def log(s):
        lines.append(str(s))
    try:
        out = install(game, log) if action == '--install' else uninstall(game, log)
        res = {'ok': True, **out, 'log': lines[-12:]}
    except Exception as e:
        res = {'ok': False, 'error': str(e), 'log': lines[-12:]}
    if result:
        Path(result).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] in ('--install', '--uninstall'):
        sys.exit(cli(sys.argv[1:]))
    Wizard().run()
