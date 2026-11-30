"""적용 로직 (RPG Maker). HangulPatchStudio 없이, 표준 라이브러리만으로 돈다.

하는 일 세 가지:
  1. hangulpatch/HangulPatch.js → <게임>/js/plugins/HangulPatch.js
  2. hangulpatch/HangulPatch.ttf → <게임>/fonts/HangulPatch.ttf
  3. <게임>/js/plugins.js 맨 끝에 {"name":"HangulPatch", ...} 한 줄 등록 (원본은 patch_backup 에)
넣은 파일 목록은 patch_backup/hangulpatch_added.txt 에 적어 두어 restore.py 가 지울 수 있게 한다.
"""
import json
import re
import shutil
from pathlib import Path

PLUGIN_NAME = "HangulPatch"
ADDED_LIST = "hangulpatch_added.txt"
_ENTRY_RE = re.compile(r'"name"\s*:\s*"' + PLUGIN_NAME + r'"')


def find_base(game):
    """data/ 와 js/ 가 있는 기준 폴더. MZ 는 게임 루트, MV 는 www/ 인 경우가 많다.

    NW.js 를 한 겹 더 감싼 배포(야리모노)는 `<게임>/data/www/` 에 들어 있다.
    """
    for base in (game, game / "www", game / "data" / "www"):
        if (base / "data" / "System.json").is_file() and (base / "js").is_dir():
            return base
    return None


def register(text, description):
    """맨 뒤에 한 줄 등록. 줄바꿈은 파일이 쓰던 것(CRLF/LF)을 따른다."""
    if _ENTRY_RE.search(text):
        return text, False
    idx = text.rfind("]")
    if idx < 0:
        raise ValueError("plugins.js 에서 플러그인 배열의 끝(`]`)을 찾지 못했습니다")
    nl = "\r\n" if "\r\n" in text else "\n"
    head = text[:idx].rstrip()
    sep = nl if head.endswith(("[", ",")) else "," + nl
    entry = {"name": PLUGIN_NAME, "status": True, "description": description, "parameters": {}}
    line = json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
    return head + sep + line + nl + text[idx:], True


def _backup(game, rel, backup_dir):
    dst = backup_dir / rel
    if dst.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(game / rel, dst)


def apply_patch(game, here, manifest):
    game = Path(game)
    here = Path(here)
    rm = manifest.get("rpgmaker") or {}
    base = find_base(game)
    if base is None:
        print("게임 구조가 예상과 다릅니다 — data/System.json 과 js/ 폴더가 있는 게임 폴더를 고르세요.")
        return 1
    plugins_js = base / "js" / "plugins.js"
    if not plugins_js.is_file():
        print(f"플러그인 목록이 없습니다: {plugins_js}")
        return 1
    plugin_src = here / (rm.get("plugin") or "hangulpatch/HangulPatch.js")
    if not plugin_src.is_file():
        print(f"배포물에 플러그인이 없습니다: {plugin_src.name}")
        return 1

    backup_dir = game / "patch_backup"
    added = []

    plugins_dir = base / "js" / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    dst = plugins_dir / plugin_src.name
    shutil.copy2(str(plugin_src), str(dst))
    added.append(dst.relative_to(game).as_posix())
    print(f"  번역 {int(manifest.get('count') or 0):,}개 — 플러그인을 넣었습니다 ({dst.relative_to(game).as_posix()})")

    font_rel = rm.get("font") or ""
    if font_rel:
        font_src = here / font_rel
        if font_src.is_file():
            fonts_dir = base / "fonts"
            fonts_dir.mkdir(parents=True, exist_ok=True)
            fdst = fonts_dir / font_src.name
            shutil.copy2(str(font_src), str(fdst))
            added.append(fdst.relative_to(game).as_posix())
            print(f"  한글 글꼴을 넣었습니다 ({fdst.relative_to(game).as_posix()})")
        else:
            print(f"  [!] 배포물에 글꼴이 없어 건너뜁니다: {font_rel}")

    raw = plugins_js.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = (raw[3:] if bom else raw).decode("utf-8")
    new, changed = register(text, "%s 한글패치 (HangulPatchStudio)" % (manifest.get("game") or ""))
    if changed:
        _backup(game, plugins_js.relative_to(game), backup_dir)
        tmp = plugins_js.with_name(plugins_js.name + ".hangulpatch.tmp")
        tmp.write_bytes((b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8"))
        tmp.replace(plugins_js)
        print("  plugins.js 에 플러그인을 등록했습니다")
    else:
        print("  plugins.js 에 이미 등록돼 있어 그대로 둡니다")

    backup_dir.mkdir(parents=True, exist_ok=True)
    (backup_dir / ADDED_LIST).write_text("\n".join(added) + "\n", encoding="utf-8")
    print(f"  원본 백업: {backup_dir}")
    return 0
