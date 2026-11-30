"""Tales from the Borderlands 한글패치 설치 마법사(윈도우). 실제 적용·제거는 applier.py(스팀덱 deck_install.py 와 같은 코드)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import queue
import re
import sys
import threading

_applier_path = Path(__file__).resolve().parent / 'applier.py'
if _applier_path.is_file():
    _spec = importlib.util.spec_from_file_location('tftb_own_applier', _applier_path)
    _applier = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_applier)
else:
    import applier as _applier
apply_patch, restore, status = _applier.apply_patch, _applier.restore, _applier.status

HERE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
GAME_DIR = 'Tales from the Borderlands'


def validate_game(game, manifest):
    try:
        st = status(game, manifest)
        return st['installed'] or st['original'] or '다른 버전' in st['why'], st['why']
    except (OSError, ValueError) as exc:
        return False, str(exc)


def find_game():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
            roots.append(Path(winreg.QueryValueEx(key, 'SteamPath')[0]))
    except (ImportError, OSError):
        pass
    for root in list(roots):
        vf = root / 'steamapps/libraryfolders.vdf'
        if vf.is_file():
            roots.extend(Path(p.replace('\\\\', '\\')) for p in re.findall(r'"path"\s+"([^"]+)"', vf.read_text('utf-8', 'replace')))
    for root in roots:
        game = root / 'steamapps/common' / GAME_DIR
        if (game / 'Borderlands.exe').is_file():
            return str(game)
    return ''


def workarea(root):
    """작업 표시줄을 뺀 화면 영역(left, top, 너비, 높이). 배율 인식이 없는 창이라 Windows 가 배율로 나눈 값을 준다."""
    try:
        import ctypes
        from ctypes import wintypes
        rc = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):
            return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def fit(root, w, h):
    """처음 창 크기를 작업 영역 안으로 자르고(제목 표시줄·테두리 몫을 남긴다) 크기를 바꿀 수 있게 한다. 정한 높이를 돌려준다.
    화면 배율이 100%보다 크면 고정 창이 작업 영역을 넘어 아래 설치·제거 단추가 잘린다(README 작업 규칙 15)."""
    left, top, aw, ah = workarea(root)
    w = max(1, min(w, aw - 16))
    h = max(1, min(h, ah - 48))
    root.geometry(f'{w}x{h}+{left + max(0, (aw - w) // 2 - 8)}+{top + max(0, (ah - h) // 2 - 32)}')
    root.minsize(min(w, 520), min(h, 360))
    root.resizable(True, True)
    return h


def main():
    import tkinter as tk
    from tkinter import ttk, filedialog
    manifest = json.loads((HERE / 'manifest.json').read_text('utf-8'))
    root = tk.Tk()
    root.title('Tales from the Borderlands · 한글패치 설치 마법사')
    height = fit(root, 720, 610)
    bg = '#14100c'
    root.configure(bg=bg)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=bg, foreground='white', font=('맑은 고딕', 11))
    style.configure('TButton', background='#3a2a14', foreground='white', padding=(16, 8))
    style.map('TButton', background=[('active', '#b86a10')])
    style.configure('TEntry', fieldbackground='#eeeeee', foreground='#111111', padding=8)
    logo = tk.PhotoImage(file=str(HERE / 'theme/banner.png'))
    # 창이 낮으면 배너(660×140)를 절반으로, 더 낮으면 빼고 본문 위아래 여백을 줄인다. 단추 줄을 먼저(아래에) 놓아 모자라면 본문이 준다.
    banner = tk.Label(root, image=logo, bg=bg) if height >= 585 else None
    if banner is None and height >= 500:
        root.logo_small = logo.subsample(2)
        banner = tk.Label(root, image=root.logo_small, bg=bg)
    root.logo = logo
    body = ttk.Frame(root, padding=24 if banner is not None else (24, 12))
    foot = ttk.Frame(root, padding=(24, 12))
    foot.pack(fill='x', side='bottom')
    if banner is not None:
        banner.pack(pady=(24, 12) if height >= 585 else (12, 6))
    body.pack(fill='both', expand=True)
    path = tk.StringVar(value=sys.argv[1] if len(sys.argv) > 1 else find_game())
    events = queue.Queue()
    mode = {'restore': False}
    busy = {'value': False}

    def clear():
        for area in (body, foot):
            for child in area.winfo_children():
                child.destroy()

    def label(text, bold=False):
        ttk.Label(body, text=text, font=('맑은 고딕', 16 if bold else 11, 'bold' if bold else 'normal'),
                  wraplength=664, justify='left').pack(anchor='w', pady=(0, 14))

    def button(text, command):
        b = ttk.Button(foot, text=text, command=command)
        b.pack(side='right', padx=(10, 0))
        return b

    def intro():
        clear()
        label('Tales from the Borderlands 한글패치', True)
        stage = '초벌 번역' if manifest['tr_round'] == 0 else str(manifest['tr_round']) + '차 검수'
        label(stage + ' · ' + manifest['version'] + ' 패치버전\n게임 버전 ' + manifest['game_version'] + ' · 한글 번역 SummerSpring')
        label('설치할 게임 폴더를 확인한 뒤 한글패치를 적용합니다.\n게임 archives 폴더에 한글 파일 ' + str(len(manifest['files'])) +
              '개를 더하기만 하며, 원본 게임 파일과 세이브 파일은 변경하지 않습니다.')
        label('에피소드 1~5의 대사·선택지·메뉴를 한글화하고 한글 글꼴을 넣었습니다. 게임을 켜면 바로 한국어 자막으로 나옵니다.')
        button('다음 →', folder).focus_set()
        button('닫기', root.destroy)

    def folder():
        clear()
        label('게임 폴더 확인', True)
        label('Borderlands.exe 가 있는 폴더를 선택하세요.')
        ttk.Entry(body, textvariable=path, width=75).pack(fill='x', pady=(0, 12))
        ttk.Button(body, text='폴더 찾아보기', command=lambda: (path.set(filedialog.askdirectory() or path.get()), folder())).pack(anchor='w')
        ok, why = validate_game(path.get(), manifest)
        label('\n' + why)
        label('이 마법사로 설치한 한글패치는 [한글패치 제거]로 원본에 되돌릴 수 있습니다.')
        button('설치 내용 확인 →', review).focus_set()
        button('이전', intro)
        button('한글패치 제거', lambda: begin(True))

    def review():
        clear()
        label('설치 준비 완료', True)
        ok, why = validate_game(path.get(), manifest)
        label(why + '\n\n' + path.get())
        label('archives 폴더에 한글 묶음 ' + str(len(manifest['files']) - 1) + '개와 등록 파일 1개를 넣습니다.\n\n게임을 종료한 상태에서 설치해 주세요.')
        if ok:
            button('한글패치 설치', lambda: begin(False)).focus_set()
        button('이전', folder)

    class Writer(io.TextIOBase):
        def write(self, text):
            if text.strip():
                events.put(('log', text.strip()))
            return len(text)

        def flush(self):
            pass

    def begin(removing):
        clear()
        busy['value'] = True
        mode['restore'] = removing
        label('한글패치 제거 중' if removing else '한글패치 설치 중', True)
        bar = ttk.Progressbar(body, mode='indeterminate')
        bar.pack(fill='x', pady=(0, 12))
        bar.start()
        log = tk.Text(body, height=10, bg='#1e1812', fg='white', font=('맑은 고딕', 10), relief='flat')
        log.pack(fill='both', expand=True)

        def worker():
            try:
                with contextlib.redirect_stdout(Writer()):
                    if removing:
                        restore(path.get(), manifest)
                    else:
                        apply_patch(path.get(), HERE, manifest)
                events.put(('done', ''))
            except Exception as exc:
                events.put(('error', str(exc)))

        def pump():
            while not events.empty():
                kind, text = events.get()
                if kind == 'log':
                    log.insert('end', text + '\n')
                    log.see('end')
                else:
                    busy['value'] = False
                    bar.stop()
                    finish(kind == 'done', text)
                    return
            root.after(100, pump)
        threading.Thread(target=worker, daemon=True).start()
        root.after(100, pump)

    def finish(ok, error):
        clear()
        label(('제거 완료' if mode['restore'] else '설치 완료') if ok else ('제거하지 못했습니다' if mode['restore'] else '설치하지 못했습니다'), True)
        if ok:
            label('한글패치를 제거하고 원본 게임 상태로 되돌렸습니다.' if mode['restore'] else
                  '이제 평소처럼 Steam 에서 게임을 실행하세요.\n처음부터 한국어 자막으로 나옵니다. 자막이 보이지 않으면 설정 → 오디오/비디오 → 자막 표시를 [켬]으로 바꿔 주세요.')
            label('세이브 파일은 변경하지 않았습니다.')
        else:
            label(error)
        button('닫기', root.destroy).focus_set()
        button('처음으로', intro)

    root.protocol('WM_DELETE_WINDOW', lambda: None if busy['value'] else root.destroy())
    root.bind('<Return>', lambda event: root.focus_get().invoke() if isinstance(root.focus_get(), ttk.Button) else None)
    intro()
    root.mainloop()


if __name__ == '__main__':
    main()
