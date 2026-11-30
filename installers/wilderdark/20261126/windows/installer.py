"""Wilderdark 한글패치 설치 마법사 (SummerSpring · HangulPatchStudio). payload.zip 은 이 프로그램과 같은 폴더에 둔다."""
from pathlib import Path
import ctypes, json, os, queue, re, sys, threading, zipfile
import tkinter as tk
from tkinter import ttk, filedialog

HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
BESIDE = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
PAYLOAD = BESIDE / 'payload.zip'
sys.path.insert(0, str(HERE))
from engine import install, uninstall  # noqa: E402

BG, FG, SUB, LOGBG, ACC = '#0a0e11', '#b0e7d0', '#8fb3a5', '#0f1619', '#cdc999'


def manifest():
    try:
        with zipfile.ZipFile(PAYLOAD) as z:
            return json.loads(z.read('manifest.json'))
    except Exception:
        return None


def discover():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k:
            roots.append(Path(winreg.QueryValueEx(k, 'SteamPath')[0]))
    except OSError:
        pass
    roots += [Path(r'C:\Program Files (x86)\Steam'), Path(r'C:\Program Files\Steam')]
    libs = list(roots)
    for r in roots:
        vdf = r / 'steamapps/libraryfolders.vdf'
        if vdf.exists():
            libs += [Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding='utf-8', errors='ignore'))]
    for lib in libs:
        g = lib / 'steamapps/common/Wilderdark'
        if (g / 'PrehistoricPress.exe').is_file():
            return str(g)
    return ''


class Wizard:
    def __init__(self):
        self.man = manifest()
        self.root = tk.Tk()
        self.root.title('Wilderdark 한글패치 설치 — SummerSpring')
        self.root.configure(bg=BG)
        self.fit(760, 680)
        self.q = queue.Queue()
        self.busy = False
        st = ttk.Style()
        st.theme_use('clam')
        st.configure('TButton', font=('맑은 고딕', 11), padding=8)
        self.banner = tk.PhotoImage(file=str(HERE / 'banner.png'))
        if self.h >= 580:
            tk.Label(self.root, image=self.banner, borderwidth=0, bg=BG).pack()
        elif self.h >= 450:
            self.banner_small = self.banner.subsample(2)
            tk.Label(self.root, image=self.banner_small, borderwidth=0, bg=BG).pack(fill='x')
        panel = tk.Frame(self.root, bg=BG, padx=24, pady=12)
        panel.pack(fill='both', expand=True)
        # 버튼 줄을 먼저(아래에) — 창이 낮아도 설치·제거 단추가 보이게
        row = tk.Frame(panel, bg=BG)
        row.pack(side='bottom', fill='x', pady=(12, 0))
        self.remove = ttk.Button(row, text='한글패치 제거', command=lambda: self.start(False))
        self.remove.pack(side='left')
        self.button = ttk.Button(row, text='한글패치 설치', command=lambda: self.start(True))
        self.button.pack(side='right')
        self.status = tk.Label(row, text='설치할 준비가 되었습니다.', font=('맑은 고딕', 10), fg=SUB, bg=BG)
        self.status.pack(side='left', padx=12)
        ver = self.man['version'] if self.man else '?'
        rnd = ('%d차 검수' % self.man['tr_round']) if self.man else ''
        tk.Label(panel, text='Wilderdark  ·  한글패치 ' + rnd, font=('맑은 고딕', 17, 'bold'), fg=FG, bg=BG).pack(anchor='w')
        tk.Label(panel, text='SummerSpring  /  ' + ver + '\n번역·글꼴·게임 속 그림 17장·엔딩 영상 2편을 한국어로 바꿉니다.',
                 font=('맑은 고딕', 10), justify='left', fg=SUB, bg=BG).pack(anchor='w', pady=(5, 12))
        tk.Label(panel, text='1. 게임을 종료하고 설치 폴더를 확인해 주세요.', font=('맑은 고딕', 11), fg=ACC, bg=BG).pack(anchor='w')
        r2 = tk.Frame(panel, bg=BG)
        r2.pack(fill='x', pady=8)
        self.path = tk.StringVar(value=discover())
        ttk.Entry(r2, textvariable=self.path, font=('맑은 고딕', 10)).pack(side='left', fill='x', expand=True)
        ttk.Button(r2, text='폴더 선택', command=self.browse).pack(side='left', padx=(8, 0))
        tk.Label(panel, text='2. 설치 후 스팀에서 평소처럼 게임을 실행하면 처음부터 한국어로 나옵니다.\n'
                             '원본 파일은 백업해 두며, [한글패치 제거]로 원래대로 되돌릴 수 있습니다.\n'
                             '게임이 업데이트되면 한글이 풀릴 수 있습니다 — 그때는 한글패치를 다시 설치해 주세요.',
                 font=('맑은 고딕', 10), justify='left', fg=SUB, bg=BG).pack(anchor='w', pady=(0, 10))
        self.logbox = tk.Text(panel, height=7, font=('맑은 고딕', 9), bg=LOGBG, fg=FG, wrap='word', relief='flat', state='disabled')
        self.logbox.pack(fill='both', expand=True)
        if self.man is None:
            self.put('payload.zip 을 찾지 못했습니다. 받은 ZIP 의 파일을 모두 한 폴더에 풀고 다시 실행해 주세요.')
            self.button.config(state='disabled')
        self.root.protocol('WM_DELETE_WINDOW', lambda: None if self.busy else self.root.destroy())
        self.root.after(70, self.poll)

    def workarea(self):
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
        h = max(1, min(h, ah - 48))
        self.h = h
        self.root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
        self.root.minsize(min(w, 520), min(h, 360))
        self.root.resizable(True, True)

    def browse(self):
        p = filedialog.askdirectory(title='Wilderdark 설치 폴더', initialdir=self.path.get())
        if p:
            self.path.set(p)

    def put(self, text):
        self.logbox.config(state='normal')
        self.logbox.insert('end', text + '\n')
        self.logbox.see('end')
        self.logbox.config(state='disabled')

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
                    install(path, PAYLOAD, lambda s: self.q.put(('log', s)))
                else:
                    uninstall(path, lambda s: self.q.put(('log', s)))
                self.q.put(('done', '설치 완료 — 게임을 실행해 주세요.' if apply else '제거 완료'))
            except Exception as e:
                self.q.put(('error', str(e)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            kind, text = self.q.get()
            self.put(text)
            if kind != 'log':
                self.busy = False
                self.button.config(state='normal')
                self.remove.config(state='normal')
                self.status.config(text=text if kind == 'done' else '하지 못했습니다. 로그를 확인해 주세요.')
        self.root.after(70, self.poll)

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    Wizard().run()
