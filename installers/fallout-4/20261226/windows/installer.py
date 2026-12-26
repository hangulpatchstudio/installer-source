"""폴아웃 4 한글패치 설치 화면 (Tk). 창 크기는 작업 영역에 맞추고 설치·제거 단추는 늘 보인다.
Claude Opus 5.6, 2026-12-24. 배치는 앞선 게임들의 설치 화면(amazingwizard · casualtiesunknown)을 따른다."""
import ctypes
import json
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import engine as E

BG, PANEL, LINE = "#0d1712", "#12211a", "#2b4a38"
INK, MUTED, GREEN = "#e6f2e8", "#a9c4b0", "#5dff8b"
FONT = "맑은 고딕"
AFTER = "게임이 업데이트된 뒤에는 이 설치기를 한 번 더 실행해 주세요. 새로 생긴 글까지 맞춰 줍니다."


class Wizard:
    def __init__(self, res, package, work_area=None):
        self.package = package
        self.meta = json.loads((res / "build.json").read_text("utf-8"))
        r = self.root = tk.Tk()
        r.title("폴아웃 4 한글패치 설치")
        r.configure(bg=BG)
        try:
            r.iconbitmap(str(res / "icon.ico"))
        except tk.TclError:
            pass
        left, top, w0, h0 = work_area or self.work_area()
        w, h = min(760, w0 - 18), min(560, h0 - 48)
        r.geometry(f"{w}x{h}+{left + max(0, (w0 - w) // 2 - 5)}+{top + max(0, (h0 - h) // 2 - 14)}")
        r.minsize(min(w, 520), min(h, 330))
        self.events, self.busy = queue.Queue(), False
        st = ttk.Style(r)
        st.theme_use("clam")
        st.configure("TButton", font=(FONT, 10), padding=(14, 7), background="#24382d", foreground=INK, bordercolor=LINE, lightcolor="#24382d", darkcolor="#24382d", focuscolor=GREEN)
        st.map("TButton", background=[("disabled", "#18271f"), ("active", "#31503f")], foreground=[("disabled", "#6d8575")])
        st.configure("Go.TButton", font=(FONT, 10, "bold"), background=GREEN, foreground="#07140c", lightcolor=GREEN, darkcolor=GREEN)
        st.map("Go.TButton", background=[("disabled", "#18271f"), ("active", "#8dffb0")], foreground=[("disabled", "#6d8575")])
        st.configure("TEntry", fieldbackground=PANEL, foreground=INK, insertcolor=INK, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
        st.map("TEntry", fieldbackground=[("disabled", PANEL)], foreground=[("disabled", MUTED)])
        st.configure("Horizontal.TProgressbar", background=GREEN, troughcolor=PANEL, bordercolor=LINE, lightcolor=GREEN, darkcolor=GREEN)

        self.banner = tk.PhotoImage(file=str(res / "banner.png"))
        if h >= 540:                                         # 낮은 화면에서는 그림을 뺀다
            tk.Label(r, bg=BG, bd=0, image=self.banner).pack(fill="x")
        body = tk.Frame(r, bg=BG, padx=24, pady=14)
        body.pack(fill="both", expand=True)
        bar = tk.Frame(body, bg=BG)                          # 단추 줄을 먼저 놓아 모자라면 기록 칸이 줄게 한다
        bar.pack(side="bottom", fill="x", pady=(10, 0))
        self.off = ttk.Button(bar, text="한글패치 제거", command=lambda: self.start(False))
        self.off.pack(side="left")
        self.on = ttk.Button(bar, text="한글패치 설치", style="Go.TButton", command=lambda: self.start(True))
        self.on.pack(side="right")
        self.status = tk.Label(bar, bg=BG, fg=MUTED, font=(FONT, 9))
        self.status.pack(side="right", padx=14)
        self.gauge = ttk.Progressbar(body, maximum=100)
        self.gauge.pack(side="bottom", fill="x", pady=(10, 0))

        if h < 540:
            self.text(body, "폴아웃 4 한글패치", (FONT, 16, "bold"), INK)
        self.text(body, f"{self.meta['stage']}   ·   패치 {self.meta['version']}   ·   한글 번역 SummerSpring", (FONT, 10), GREEN, (0, 10))
        self.text(body, "게임 폴더", (FONT, 10, "bold"), INK)
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", pady=(4, 9))
        found = E.discover()
        self.place = tk.StringVar(value=str(found[0]) if found else "")
        self.pick = ttk.Button(row, text="폴더 선택", command=self.browse)
        self.pick.pack(side="right", padx=(8, 0))
        self.entry = ttk.Entry(row, textvariable=self.place, font=(FONT, 10))
        self.entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.text(body, "폴아웃 4와 런처를 끄고 설치해 주세요. 설치한 뒤 게임을 켜면 바로 한국어로 나옵니다.", (FONT, 10), MUTED)
        self.text(body, AFTER, (FONT, 10), MUTED, (2, 8))
        self.box = tk.Text(body, height=3, bg=PANEL, fg=INK, font=(FONT, 9), relief="flat", wrap="word", state="disabled",
                           padx=10, pady=8, highlightthickness=1, highlightbackground=LINE)
        self.box.pack(fill="both", expand=True)
        if not found:
            self.write("폴아웃 4를 찾지 못했습니다. [폴더 선택]을 눌러 Fallout4.exe가 있는 폴더를 골라 주세요.")
        self.refresh()
        self.entry.bind("<FocusOut>", lambda e: self.refresh())
        r.protocol("WM_DELETE_WINDOW", self.close)
        self.timer = r.after(80, self.poll)

    def text(self, parent, s, font, fg, pady=0):
        x = tk.Label(parent, text=s, font=font, bg=BG, fg=fg, justify="left", anchor="w")
        x.pack(fill="x", pady=pady)
        parent.bind("<Configure>", lambda e: x.configure(wraplength=max(260, e.width - 52)), add="+")

    def work_area(self):
        from ctypes import wintypes
        a = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(a), 0):
            return a.left, a.top, a.right - a.left, a.bottom - a.top
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48

    def refresh(self):
        """지금 폴더의 설치 상태를 단추 줄에 적는다"""
        p, t = self.place.get().strip(), "폴더를 골라 주세요."
        if p:
            try:
                if not E.is_game(p):
                    t = "이 폴더에는 폴아웃 4가 없습니다."
                else:
                    s = E.state(p)
                    t = ("설치할 수 있습니다." if not s["installed"] else "설치가 도중에 끊겼습니다. 다시 설치해 주세요." if not s["complete"]
                         else "게임이 업데이트되었습니다. 다시 설치해 주세요." if s["stale"] else f"패치 {s['version']} 설치됨")
            except (OSError, ValueError) as e:
                t = str(e)
        self.status.configure(text=t)

    def browse(self):
        p = filedialog.askdirectory(parent=self.root, title="Fallout4.exe가 있는 폴더", initialdir=self.place.get())
        if p:
            self.place.set(str(Path(p)))
            self.refresh()

    def write(self, s):
        self.box.configure(state="normal")
        self.box.insert("end", s + "\n")
        self.box.see("end")
        self.box.configure(state="disabled")

    def lock(self, on):
        self.busy = on
        for x in (self.on, self.off, self.pick, self.entry):
            x.configure(state="disabled" if on else "normal")

    def start(self, install):
        if self.busy:
            return
        self.lock(True)
        self.gauge["value"] = 0
        p, put = self.place.get().strip(), self.events.put

        def work():
            log, step = lambda s: put(("log", s)), lambda n, s: put(("step", (n, s)))
            try:
                if not p:
                    raise E.Problem("게임 폴더를 골라 주세요.")
                if install:
                    z = self.package / "payload.zip"
                    if not z.is_file() or E.sha_file(z) != self.meta["payload_sha256"]:
                        raise E.Problem("설치 자료(payload.zip)를 찾지 못했습니다. 내려받은 ZIP을 한 폴더에 모두 풀고 다시 실행해 주세요.")
                    E.install(p, z, log, step)
                else:
                    E.uninstall(p, log, step)
                put(("done", None))
            except PermissionError as e:
                put(("fail", f"파일을 쓸 권한이 없습니다. 게임 폴더가 읽기 전용이거나 다른 프로그램이 쓰고 있습니다. ({e.filename or e})"))
            except Exception as e:                           # 화면이 멈추지 않게 무엇이든 알린다
                put(("fail", str(e) or type(e).__name__))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            k, v = self.events.get()
            if k == "log":
                self.write(v)
            elif k == "step":
                self.gauge["value"] = v[0]
                self.status.configure(text=v[1])
            else:
                self.lock(False)
                if k == "fail":
                    self.gauge["value"] = 0
                    self.write(v)
                self.refresh()
                if k == "fail":
                    self.status.configure(text="끝내지 못했습니다. 위 내용을 확인해 주세요.")
        self.timer = self.root.after(80, self.poll)

    def close(self):
        if not self.busy:
            self.root.after_cancel(self.timer)
            self.root.destroy()


if __name__ == "__main__":
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    Wizard(here, Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else here).root.mainloop()
