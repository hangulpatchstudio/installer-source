"""Kathy Rain 한글패치 설치 마법사 (2026-10-22, Claude Opus 5.5 — 드리프터 설치기 화면을 본떴다). 실제 일은 engine.py 가 한다."""
from pathlib import Path
import os, queue, re, sys, threading
import tkinter as tk
from tkinter import ttk, filedialog

HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
sys.path.insert(0, str(HERE))
# 설치 자료는 ZIP 을 푼 폴더에 설치기와 나란히 들어 있다. 스팀덱도 같은 파일을 쓴다.
PAYLOAD = (Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else HERE) / 'payload.zip'
from engine import install, uninstall, VERSION, EXE

TR_ROUND = 2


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
            libraries += [Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding='utf-8', errors='replace'))]
    for lib in libraries:
        game = lib / 'steamapps/common/Kathy Rain'
        if (game / EXE).is_file():
            return str(game)
    return ''


class Wizard:
    def __init__(self):
        self.root = tk.Tk(); self.root.title('Kathy Rain 한글패치 설치 — SummerSpring')
        # 화면 배율이 100%보다 크면 Windows 가 760×660 창을 통째로 키워 작업 영역보다 커지고, 고정 크기라 아래 설치·제거 버튼이 잘렸다
        # (2026-11-03, README 작업 규칙 15). 창을 작업 영역 안에 맞추고 크기를 바꿀 수 있게 하며, 버튼 줄을 먼저(아래에) 놓아 모자라면 로그 칸이 줄게 한다.
        self.fit(760, 660)
        self.root.configure(bg='#10191c')
        self.q = queue.Queue(); self.busy = False
        style = ttk.Style(); style.theme_use('clam'); style.configure('TButton', font=('맑은 고딕', 11), padding=8)
        bg, fg, sub = '#10191c', '#e6f1ef', '#b9cbc8'
        # 창이 낮으면 배너(760×220)를 절반으로, 더 낮으면 빼서 설치 폴더 칸까지 보이게 한다(안내·폴더·버튼에 약 320 이 든다).
        self.banner = tk.PhotoImage(file=str(HERE / 'banner.png'))
        if self.h >= 560: tk.Label(self.root, image=self.banner, borderwidth=0).pack()
        elif self.h >= 440: self.banner_small = self.banner.subsample(2); tk.Label(self.root, image=self.banner_small, borderwidth=0, bg=bg).pack(fill='x')
        panel = tk.Frame(self.root, bg=bg, padx=24, pady=12); panel.pack(fill='both', expand=True)
        tk.Label(panel, text='Kathy Rain  ·  한글패치 %d차 검수' % TR_ROUND, font=('맑은 고딕', 17, 'bold'), fg=fg, bg=bg).pack(anchor='w')
        tk.Label(panel, text='SummerSpring  /  ' + VERSION + '\n한글 번역 · 갈무리9 도트 글꼴 · 한글 그림 26장 · 스팀 도전과제 연결을 함께 넣습니다.',
                 font=('맑은 고딕', 10), justify='left', fg=sub, bg=bg).pack(anchor='w', pady=(5, 12))
        tk.Label(panel, text='1. 게임을 종료하고 설치 폴더를 확인해 주세요.', font=('맑은 고딕', 11), fg=fg, bg=bg).pack(anchor='w')
        row = tk.Frame(panel, bg=bg); row.pack(fill='x', pady=8)
        self.path = tk.StringVar(value=discover()); ttk.Entry(row, textvariable=self.path, font=('맑은 고딕', 10)).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='폴더 선택', command=self.browse).pack(side='left', padx=(8, 0))
        tk.Label(panel, text='2. 설치 후 스팀에서 평소처럼 게임을 실행하면 한국어로 시작합니다(설정 → 언어에서 바꿀 수 있습니다).\n'
                             '원래 실행 파일은 KathyRain.ags 로 이름만 바꿔 보관하고, 원본 파일은 덮어쓰지 않습니다.\n'
                             '스팀의 게임 파일 검사·업데이트로 한글이 빠지면 이 설치기를 다시 실행해 주세요.',
                 font=('맑은 고딕', 10), justify='left', fg=sub, bg=bg).pack(anchor='w', pady=(0, 10))
        self.logbox = tk.Text(panel, height=7, font=('맑은 고딕', 9), bg='#0b1214', fg='#d4e4e1', wrap='word', relief='flat', state='disabled')
        self.logbox.pack(fill='both', expand=True)
        row = tk.Frame(panel, bg=bg); row.pack(side='bottom', fill='x', pady=(12, 0), before=panel.pack_slaves()[0])  # 버튼 줄을 먼저 배치(만드는 순서는 그대로)
        self.remove = ttk.Button(row, text='한글패치 제거', command=lambda: self.start(False)); self.remove.pack(side='left')
        self.button = ttk.Button(row, text='한글패치 설치', command=lambda: self.start(True)); self.button.pack(side='right')
        self.status = tk.Label(row, text='설치할 준비가 되었습니다.', font=('맑은 고딕', 10), fg=sub, bg=bg); self.status.pack(side='left', padx=12)
        self.root.protocol('WM_DELETE_WINDOW', lambda: None if self.busy else self.root.destroy()); self.root.after(70, self.poll)

    def workarea(self):
        """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
        try:
            import ctypes
            from ctypes import wintypes
            rc = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):
                return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception:
            pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def fit(self, w, h):
        left, top, aw, ah = self.workarea()
        w = max(1, min(w, aw - 16)); h = max(1, min(h, ah - 48))  # 제목 표시줄·테두리 몫을 남긴다
        self.h = h
        self.root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
        self.root.minsize(min(w, 520), min(h, 360)); self.root.resizable(True, True)

    def browse(self):
        p = filedialog.askdirectory(title='Kathy Rain 설치 폴더', initialdir=self.path.get())
        if p:
            self.path.set(p)

    def start(self, apply):
        if self.busy:
            return
        self.busy = True; self.button.config(state='disabled'); self.remove.config(state='disabled')
        self.status.config(text='설치 중…' if apply else '제거 중…')
        path = self.path.get()

        def work():
            try:
                if apply:
                    if not PAYLOAD.is_file():
                        raise ValueError('설치 자료(payload.zip)가 없습니다. ZIP 파일 전체를 새 폴더에 풀고 그 안의 설치기를 실행해 주세요.')
                    install(path, PAYLOAD, lambda s: self.q.put(('log', s)))
                else:
                    uninstall(path, lambda s: self.q.put(('log', s)))
                self.q.put(('done', '설치 완료 — 스팀에서 게임을 실행해 주세요.' if apply else '제거 완료'))
            except Exception as e:
                self.q.put(('error', str(e)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            kind, text = self.q.get(); self.logbox.config(state='normal'); self.logbox.insert('end', text + '\n'); self.logbox.see('end'); self.logbox.config(state='disabled')
            if kind != 'log':
                self.busy = False; self.button.config(state='normal'); self.remove.config(state='normal')
                self.status.config(text=text if kind == 'done' else '설치하지 못했습니다. 위 기록을 확인해 주세요.')
        self.root.after(70, self.poll)

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    Wizard().run()
