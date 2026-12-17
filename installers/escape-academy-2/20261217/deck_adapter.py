
# ---- 스팀덱 규약 어댑터 (deck/CONTRACT_DECK_SCRIPT.md) — 위 엔진과 한 파일로 묶여 deck_install.py 가 된다.
# 표준 라이브러리만 쓴다. 플러그인이 --status / --install --yes / --uninstall --yes 를 --json --game <폴더> 와 함께 부른다.
import sys


def deck_main(argv):
    def opt(n):
        return argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else None
    g = Path(opt('--game') or '').resolve(); rp = g / STATE / RECORD

    def emit(v):
        print(json.dumps(v, ensure_ascii=False), flush=True)
        return 0 if v.get('ok') else 1
    try:
        if '--install' in argv:
            install(g, Path(__file__).resolve().parent / 'runtime_payload.zip',
                    progress=lambda a, b: print('@hps progress %d 한글 대사·메뉴·그림 설치 중' % min(99, 100 * a / max(1, b)), flush=True))
            rec = read(rp); files = []
            for rel, v in rec['files'].items():
                if v.get('restore'):
                    files.append({'path': rel, 'before': v['restore_sha256'], 'after': v['sha256'], 'backup': STATE + '/' + v['restore'], 'on_change': 'keep'})
                elif v.get('owned'):
                    files.append({'path': rel, 'before': None, 'after': v['sha256'], 'on_change': 'keep'})
            return emit({'ok': True, 'launch_line': 'WINEDLLOVERRIDES="winhttp=n,b" %command%',
                         'notes': ['설치 후 Steam 에서 실행하면 처음부터 한국어로 나옵니다.'], 'warnings': [],
                         'receipt': {'markers': [STATE + '/' + RECORD], 'files': files, 'cleanup': [STATE + '/' + RECORD, LOG_NAME]}})
        if '--uninstall' in argv:
            result = uninstall(g) if rp.exists() else {'removed': 0}
            return emit({'ok': True, **result, 'notes': [], 'warnings': []})
        rec = read(rp) if rp.exists() else {}
        blocked = '게임을 완전히 종료해 주세요.' if running() else ''
        if not (g / EXE).exists():
            blocked = f'Proton 으로 실행하는 {GAME_NAME} 폴더를 골라 주세요.'
        return emit({'ok': True, 'installed': bool(rec), 'version': rec.get('version', ''), 'blocked': blocked, 'notes': []})
    except Exception as e:
        return emit({'ok': False, 'error': str(e)})


if __name__ == '__main__':
    sys.exit(deck_main(sys.argv[1:]))
