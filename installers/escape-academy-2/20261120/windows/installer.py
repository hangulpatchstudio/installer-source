"""이스케이프 아카데미 2: 백 투 스쿨 한글패치 설치 마법사 (SummerSpring) — 빌드 생성 파일(tools/escapeacademy2/release_build/build.py wizard).
게임 원본 파일은 바꾸지 않는다. BepInEx 외부 런타임과 한글패치 플러그인 폴더만 넣고, 제거 때 넣은 것만 지운다(engine.py).
"""
from pathlib import Path
import json,multiprocessing,os,queue,re,sys,threading,traceback
import engine as E
VERSION=E.VERSION
HERE=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
BASE=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent.parent/'release'/VERSION
EXE=E.EXE
GAME_DIR_NAME='EscapeAcademy2Back2School'
def install(path,log=print,progress=lambda a,b:None,workers=None):return E.install(path,BASE/'runtime_payload.zip',log,progress)
def uninstall(path,log=print,progress=lambda a,b:None):return E.uninstall(path,log,progress)
def discover() -> str:
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.append(Path(winreg.QueryValueEx(k, "SteamPath")[0]))
    except OSError:
        pass
    roots += [Path(r"C:\Program Files (x86)\Steam"), Path(r"C:\Program Files\Steam")]
    libraries = list(roots)
    for root in roots:
        vdf = root / "steamapps/libraryfolders.vdf"
        if vdf.exists():
            libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace"))]
    for lib in libraries:
        game = lib / "steamapps/common" / GAME_DIR_NAME
        if (game / EXE).is_file():
            return str(game)
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        marker = Path(letter + ":/.GamingRoot")
        try:
            raw = marker.read_bytes() if marker.is_file() else b""
        except OSError:
            continue
        name = raw[8:].decode("utf-16-le", "ignore").split("\x00")[0].strip("\\/ ") if raw[:4] == b"RGBX" else ""
        if not name:
            continue
        try:
            configs = list((Path(letter + ":/") / name).glob("*/Content/MicrosoftGame.config"))
        except OSError:
            continue
        for cfg in configs:
            try:
                if "iam8bit.EscapeAcademy2Back2School" in cfg.read_text("utf-8", "ignore") and (cfg.parent / E.EXE_GAMEPASS).is_file():
                    return str(cfg.parent)
            except OSError:
                pass
    return ""


class Wizard:
    BG = "#140c0c"
    FG = "#efe4dc"
    SUB = "#c9b8ae"

    def __init__(self):
        import tkinter as tk
        from tkinter import ttk, filedialog
        self.tk, self.ttk, self.fd = tk, ttk, filedialog
        self.root = tk.Tk()
        self.root.title("이스케이프 아카데미 2 한글패치 설치 — SummerSpring")
        # 화면 배율이 100%보다 크면 Windows 가 760×690 창을 통째로 키워 작업 영역보다 커지고, 고정 크기라 아래 설치·제거 버튼이
        # 잘렸다(2026-11-03, README 작업 규칙 15). 창을 작업 영역 안에 맞추고 크기를 바꿀 수 있게 하며, 버튼 줄을 먼저(아래에)
        # 놓아 모자라면 로그 칸이 줄게 한다. 100% 화면에서는 예전과 같은 760×690 이다.
        self.fit(760, 690)
        self.root.configure(bg=self.BG)
        try:
            self.root.iconbitmap(str(HERE / "icon.ico"))
        except Exception:
            pass
        self.q = queue.Queue()
        self.busy = False
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("맑은 고딕", 11), padding=8)
        style.configure("Red.Horizontal.TProgressbar", troughcolor="#2a1c1a", background="#c8261c")
        self.banner = tk.PhotoImage(file=str(HERE / "banner.png"))
        # 창이 낮으면 배너(760×220)를 절반으로, 더 낮으면 빼서 설치 폴더 칸까지 보이게 한다
        # (배너 밑 안내·폴더·진행 막대·버튼에 약 330 이 들고, 로그 칸이 몇 줄은 남게 기준을 잡았다).
        if self.h >= 590:
            tk.Label(self.root, image=self.banner, borderwidth=0).pack()
        elif self.h >= 480:
            self.banner_small = self.banner.subsample(2)
            tk.Label(self.root, image=self.banner_small, borderwidth=0, bg=self.BG).pack()
        panel = tk.Frame(self.root, bg=self.BG, padx=24, pady=12)
        panel.pack(fill="both", expand=True)
        tk.Label(panel, text="이스케이프 아카데미 2  ·  한글패치 4차 검수", font=("맑은 고딕", 17, "bold"), fg=self.FG, bg=self.BG).pack(anchor="w")
        tk.Label(panel, text=f"SummerSpring  /  {VERSION}", font=("맑은 고딕", 10), fg=self.SUB, bg=self.BG).pack(anchor="w", pady=(4, 12))
        tk.Label(panel, text="1. 게임을 끄고, 아래 폴더가 맞는지 확인해 주세요.", font=("맑은 고딕", 11), fg=self.FG, bg=self.BG).pack(anchor="w")
        row = tk.Frame(panel, bg=self.BG)
        row.pack(fill="x", pady=8)
        self.path = tk.StringVar(value=discover())
        ttk.Entry(row, textvariable=self.path, font=("맑은 고딕", 10)).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="폴더 선택", command=self.browse).pack(side="left", padx=(8, 0))
        tk.Label(panel, text="2. [한글패치 설치] 를 누르면 한글 대사·메뉴·그림·글꼴을 넣어요. 창을 닫지 말고 기다려 주세요.\n"
                             "3. 끝나면 스팀이나 Xbox 앱에서 평소처럼 게임을 켜면 처음부터 한국어로 나와요.\n"
                             "게임이 업데이트된 뒤(게임패스판은 설치한 뒤에도) 처음 켤 때는 한글패치가 준비하느라\n게임이 늦게 떠요. 끄지 말고 기다려 주세요.",
                 font=("맑은 고딕", 10), justify="left", fg=self.SUB, bg=self.BG).pack(anchor="w", pady=(0, 8))
        self.bar = ttk.Progressbar(panel, style="Red.Horizontal.TProgressbar", maximum=1000)
        self.bar.pack(fill="x", pady=(0, 8))
        self.logbox = tk.Text(panel, height=7, font=("맑은 고딕", 9), bg="#0d0808", fg="#e6d9d0", wrap="word", relief="flat", state="disabled")
        self.logbox.pack(fill="both", expand=True)
        row = tk.Frame(panel, bg=self.BG)
        # 버튼 줄은 놓는 차례로 맨 앞(아래쪽)에 둔다 — 창이 낮으면 로그 칸이 줄고 버튼은 늘 보인다.
        # 만드는 차례(Tab 이동 차례)는 예전 그대로다.
        row.pack(side="bottom", fill="x", pady=(12, 0), before=panel.pack_slaves()[0])
        self.remove = ttk.Button(row, text="한글패치 제거", command=lambda: self.start(False))
        self.remove.pack(side="left")
        self.button = ttk.Button(row, text="한글패치 설치", command=lambda: self.start(True))
        self.button.pack(side="right")
        self.status = tk.Label(row, text="설치할 준비가 됐어요.", font=("맑은 고딕", 10), fg=self.SUB, bg=self.BG)
        self.status.pack(side="left", padx=12)
        self.root.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else self.root.destroy())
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
        w = max(1, min(w, aw - 16)); h = max(1, min(h, ah - 48))  # 제목 표시줄·테두리 몫을 남긴다
        self.h = h
        self.root.geometry(f"{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}")
        self.root.minsize(min(w, 520), min(h, 360))
        self.root.resizable(True, True)

    def browse(self):
        p = self.fd.askdirectory(title="이스케이프 아카데미 2 설치 폴더", initialdir=self.path.get() or None)
        if p:
            self.path.set(p)

    def start(self, apply: bool):
        if self.busy:
            return
        self.busy = True
        self.button.config(state="disabled")
        self.remove.config(state="disabled")
        self.status.config(text="설치하는 중…" if apply else "지우는 중…")
        self.bar["value"] = 0
        path = self.path.get()

        def work():
            try:
                log = lambda s: self.q.put(("log", s))
                prog = lambda d, t: self.q.put(("prog", int(1000 * d / max(1, t))))
                if apply:
                    install(path, log, prog)
                else:
                    uninstall(path, log, prog)
                self.q.put(("done", "설치가 끝났어요. 게임을 켜 주세요." if apply else "한글패치를 지웠어요."))
            except Exception as e:
                self.q.put(("log", str(e)))
                if not isinstance(e, ValueError):
                    self.q.put(("log", traceback.format_exc(limit=3)))
                self.q.put(("error", "설치하지 못했어요." if apply else "지우지 못했어요."))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            kind, val = self.q.get()
            if kind == "prog":
                self.bar["value"] = val
                continue
            self.logbox.config(state="normal")
            self.logbox.insert("end", str(val) + "\n")
            self.logbox.see("end")
            self.logbox.config(state="disabled")
            if kind in ("done", "error"):
                self.busy = False
                self.button.config(state="normal")
                self.remove.config(state="normal")
                self.status.config(text=val)
        self.root.after(80, self.poll)

    def run(self):
        self.root.mainloop()


def cli(argv: list[str]) -> int:
    """창 없이: --install|--uninstall <게임 폴더> [--workers N] [--result 파일] [--progress-file 파일]
    스팀덱 스크립트(deck_install.py)가 Proton 으로 이 모양으로 부른다. 결과는 --result 파일에 JSON 으로 남긴다
    (창 프로그램이라 표준출력이 안 보일 수 있다)."""
    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    action, game = argv[0], argv[1]
    result_path, progress_path = opt("--result"), opt("--progress-file")
    lines = []

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    def prog(d, t):
        if progress_path:
            try:
                Path(progress_path).write_text(str(int(100 * d / max(1, t))), encoding="utf-8")
            except OSError:
                pass

    try:
        if action == "--install":
            out = install(game, log, prog, workers=int(opt("--workers", "0")) or None)
        else:
            out = uninstall(game, log, prog)
        res = {"ok": True, **out, "log": lines[-12:]}
    except Exception as e:
        res = {"ok": False, "error": str(e), "log": lines[-12:],
               "trace": "" if isinstance(e, ValueError) else traceback.format_exc(limit=4)}
    if result_path:
        Path(result_path).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False), flush=True)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) >= 3 and sys.argv[1] in ("--install", "--uninstall"):
        sys.exit(cli(sys.argv[1:]))
    else:
        Wizard().run()
