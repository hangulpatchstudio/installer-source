"""PC 설치 마법사. 화면 짜임은 reka/release_build/installer.py를 따랐다."""
import ctypes
import json
import os
from pathlib import Path
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import install, is_game, sha_file, uninstall

BG = "#171a13"
FIELD = "#0e100b"
PAPER = "#ece8dc"
MUTED = "#b4b3a2"
ACCENT = "#d9a45c"
NOTE = "게임이 업데이트돼도 한글은 그대로 나옵니다. 새로 더해지거나 바뀐 문장만 원문으로 나옵니다."
FONT = "맑은 고딕"


def discover():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
    except (ImportError, OSError):
        pass
    for key in ("ProgramFiles(x86)", "ProgramFiles"):
        if os.environ.get(key):
            roots.append(Path(os.environ[key]) / "Steam")
    libraries = list(roots)
    for root in roots:
        try:
            vdf = (root / "steamapps/libraryfolders.vdf").read_text("utf-8")
            libraries.extend(Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf))
        except OSError:
            continue
    for library in dict.fromkeys(libraries):
        game = library / "steamapps/common/Defilade"
        if is_game(game):
            return str(game)
    return ""


class Wizard:
    def __init__(self, resources, work_area=None, folder=""):
        self.payload = resources / "payload.zip"
        self.meta = json.loads((resources / "build.json").read_text("utf-8"))
        self.root = tk.Tk()
        self.root.title("디필레이드 한글패치 설치")
        self.root.configure(bg=BG)
        try:
            self.root.iconbitmap(str(resources / "icon.ico"))
        except tk.TclError:
            pass
        left, top, width, height = work_area or self.work_area()
        w, h = min(730, width - 18), min(500, height - 48)
        self.root.geometry(f"{w}x{h}+{left + max(0, (width-w)//2-5)}+{top + max(0, (height-h)//2-14)}")
        self.root.minsize(min(w, 490), min(h, 345))
        self.events = queue.Queue()
        self.busy = False
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TButton", font=(FONT, 10), padding=(13, 7))
        style.configure("Apply.TButton", background=ACCENT, foreground="#241a12")
        style.map("Apply.TButton", background=[("active", "#eec48c"), ("disabled", "#7d6c53")])
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        self.banner = tk.PhotoImage(file=str(resources / "banner.png"))
        if h >= 484:
            self.header = tk.Label(outer, bg=BG, bd=0, image=self.banner)
            self.header.pack(fill="x")
        panel = tk.Frame(outer, bg=BG, padx=22, pady=12)
        panel.pack(fill="both", expand=True)
        actions = tk.Frame(panel, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(7, 0))
        self.remove = ttk.Button(actions, text="한글패치 제거", command=lambda: self.start(False))
        self.remove.pack(side="left")
        self.apply = ttk.Button(actions, text="한글패치 설치", style="Apply.TButton", command=lambda: self.start(True))
        self.apply.pack(side="right")
        self.status = tk.Label(actions, bg=BG, fg=MUTED, font=(FONT, 9), text="설치 준비 완료")
        self.status.pack(side="right", padx=12)
        self.label(panel, "디필레이드(Defilade) 한글패치", font=(FONT, 18, "bold"))
        self.label(panel, f"{self.meta['stage']}   ·   패치 {self.meta['version']}   ·   한글 번역 SummerSpring",
                   fg=MUTED, font=(FONT, 10), pady=(2, 12))
        self.label(panel, "게임 설치 폴더", font=(FONT, 11, "bold"))
        row = tk.Frame(panel, bg=BG)
        row.pack(fill="x", pady=(4, 7))
        self.location = tk.StringVar(value=folder or discover())
        self.entry = ttk.Entry(row, textvariable=self.location, font=(FONT, 10))
        self.entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.select = ttk.Button(row, text="폴더 선택", command=self.browse)
        self.select.pack(side="right", padx=(7, 0))
        self.label(panel, "게임을 종료한 뒤 설치해 주세요. 설치하고 스팀에서 실행하면 한국어로 시작합니다.",
                   fg=MUTED, font=(FONT, 10))
        self.label(panel, NOTE, fg=ACCENT, font=(FONT, 9), pady=(1, 6))
        self.logbox = tk.Text(panel, height=2, bg=FIELD, fg=PAPER, font=(FONT, 9),
                              relief="flat", wrap="word", state="disabled", padx=9, pady=6)
        self.logbox.pack(fill="both", expand=True)
        if self.location.get() and is_game(Path(self.location.get())):
            self.logbox.configure(state="normal")
            self.logbox.insert("end", "Defilade.exe를 찾았습니다.\n")
            self.logbox.configure(state="disabled")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.poll_timer = self.root.after(75, self.poll)

    def label(self, parent, text, font, fg=PAPER, pady=0):
        label = tk.Label(parent, text=text, font=font, bg=BG, fg=fg, justify="left", anchor="w")
        label.pack(fill="x", pady=pady)
        parent.bind("<Configure>", lambda e, label=label: label.configure(wraplength=max(260, e.width-46)), add="+")

    def work_area(self):
        from ctypes import wintypes
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def browse(self):
        path = filedialog.askdirectory(parent=self.root, title="디필레이드 설치 폴더", initialdir=self.location.get())
        if path:
            self.location.set(path)

    def start(self, applying):
        if self.busy:
            return
        self.busy = True
        for control in (self.apply, self.remove, self.select, self.entry):
            control.configure(state="disabled")
        self.status.configure(text="설치 중…" if applying else "제거 중…")
        directory = self.location.get()

        def work():
            try:
                if not directory:
                    raise ValueError("게임 설치 폴더를 선택해 주세요.")
                if applying:
                    if sha_file(self.payload) != self.meta["payload_sha256"]:
                        raise ValueError("설치 자료가 손상됐습니다. 배포물을 다시 내려받아 주세요.")
                    install(directory, self.payload, lambda message: self.events.put(("log", message)))
                else:
                    uninstall(directory, lambda message: self.events.put(("log", message)))
                self.events.put(("done", "설치 완료" if applying else "제거 완료"))
            except Exception as exc:
                self.events.put(("error", str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            kind, message = self.events.get()
            self.logbox.configure(state="normal")
            self.logbox.insert("end", message + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
            if kind != "log":
                self.busy = False
                for control in (self.apply, self.remove, self.select, self.entry):
                    control.configure(state="normal")
                self.status.configure(text=message if kind == "done" else "작업 기록을 확인해 주세요.")
        self.poll_timer = self.root.after(75, self.poll)

    def close(self):
        if not self.busy:
            self.root.after_cancel(self.poll_timer)
            self.root.destroy()


if __name__ == "__main__":
    resources = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    # 게임 폴더를 인자로 주면 그 폴더를 먼저 보여 준다.
    Wizard(resources, folder=sys.argv[1] if len(sys.argv) > 1 else "").root.mainloop()
