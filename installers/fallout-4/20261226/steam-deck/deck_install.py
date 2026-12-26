"""폴아웃 4 한글패치 스팀덱 설치 스크립트 — tools/fallout4/installer/build.py 가 묶은 파일.
아래 SOURCES 는 PC 설치기와 같은 모듈의 원문이다."""
import sys
import types

SOURCES = {}
SOURCES['langgen'] = r'''"""폴아웃 4 한국어 파일을 '지금 깔린 게임' 에서 만들어 내는 핵심 (표준 라이브러리만 — PC 설치기·덱 스크립트 공용).
Claude Opus 5.6, 2026-12-23

게임 문자열 파일에는 번호와 글만 있다. 우리 번역을 통째로 넣으면 게임이 업데이트돼 번호가 늘었을 때
새 글이 'LOOKUP FAILED!' 로 나온다. 그래서 설치할 때 그 게임의 영어 파일을 읽어 한 줄씩 맞춘다.
  번호와 영어 원문이 모두 같다        → 한국어
  번호는 다르지만 같은 영어가 있다    → 그 영어의 한국어(뜻이 하나로만 옮겨진 것만)
  새 글·바뀐 글                       → 게임의 영어 그대로
사라진 번호는 되살리지 않는다. 우리 번역에 없는 플러그인(나중에 산 크리에이션 등)은 건드리지 않는다.
"""
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

KINDS = {"S": "STRINGS", "DL": "DLSTRINGS", "IL": "ILSTRINGS"}


# ── BA2 ──────────────────────────────────────────────────
def ba2_index(path):
    """GNRL 묶음의 {소문자 이름: (오프셋, 눌린 크기, 원래 크기)}. 텍스처 묶음은 빈 값."""
    with open(path, "rb") as f:
        head = f.read(24)
        if len(head) < 24 or head[:4] != b"BTDX":
            return {}
        _, _, kind, count, names = struct.unpack("<4sI4sIQ", head)
        if kind != b"GNRL":
            return {}
        raw = f.read(36 * count)
        f.seek(names)
        t, p, out = f.read(), 0, {}
    for i in range(count):
        off, packed, size = struct.unpack_from("<QII", raw, i * 36 + 16)
        n, = struct.unpack_from("<H", t, p)
        out[t[p + 2:p + 2 + n].decode("cp1252", "replace").replace("\\", "/").lower()] = (off, packed, size)
        p += 2 + n
    return out


def ba2_read(path, rec):
    off, packed, size = rec
    with open(path, "rb") as f:
        f.seek(off)
        b = f.read(packed or size)
    return zlib.decompress(b) if packed else b


# ── 문자열 파일 ──────────────────────────────────────────
def decode(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def unpack_strings(b, kind):
    """{번호: 원래 바이트}. 글을 풀지 않아 영어로 남길 줄은 한 바이트도 바뀌지 않는다."""
    n, _ = struct.unpack_from("<II", b)
    base, out = 8 + n * 8, {}
    for i in range(n):
        sid, off = struct.unpack_from("<II", b, 8 + i * 8)
        p = base + off
        if kind == "S":
            out[sid] = b[p:b.index(b"\0", p)]
        else:
            k, = struct.unpack_from("<I", b, p)
            out[sid] = b[p + 4:p + 4 + k].rstrip(b"\0")
    return out


def pack_strings(table, kind):
    data, where, head = bytearray(), {}, bytearray()
    for sid in sorted(table):
        raw = table[sid] + b"\0"
        if raw not in where:
            where[raw] = len(data)
            data += raw if kind == "S" else struct.pack("<I", len(raw)) + raw
        head += struct.pack("<II", sid, where[raw])
    return struct.pack("<II", len(table), len(data)) + bytes(head) + bytes(data)


def mark(text):
    """영어 원문 지문(앞 8바이트). 줄바꿈 꼴과 앞뒤 공백 차이는 같은 글로 본다."""
    return hashlib.sha256(re.sub(r"\r\n?", "\n", text).strip().encode("utf-8")).hexdigest()[:16]


# ── 번역 자료 ────────────────────────────────────────────
def make_payload(en, ko, ui_en):
    """빌드용: {플러그인: {종류: [[번호, 영어 지문, 한국어], …]}} + 화면 글"""
    out = {"strings": {}, "ui": {}}
    for plugin, kinds in en.items():
        for kind, table in kinds.items():
            rows = [[int(i), mark(t), ko[f"{plugin}:{kind}:{i}"]] for i, t in table.items() if f"{plugin}:{kind}:{i}" in ko]
            if rows:
                out["strings"].setdefault(plugin.rsplit(".", 1)[0], {})[kind] = sorted(rows)
    for k, t in ui_en.items():
        if "UI:" + k in ko:
            out["ui"][k] = [mark(t), ko["UI:" + k]]
    return out


def save_payload(p, path):
    Path(path).write_bytes(zlib.compress(json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9))


def load_payload(path):
    return json.loads(zlib.decompress(Path(path).read_bytes()))


# ── 만들기 ───────────────────────────────────────────────
class Game:
    def __init__(self, data):
        self.data = Path(data)
        self.where = {}                                      # 소문자 이름 → (묶음, 자리)
        for p in sorted(self.data.glob("*.ba2")):
            for n, rec in ba2_index(p).items():
                if n.startswith(("strings/", "interface/")):
                    self.where.setdefault(n, (p, rec))

    def read(self, name):
        hit = self.where.get(name.lower())
        return ba2_read(*hit) if hit else None


def build_strings(game, payload):
    """→ ({상대 경로: 바이트}, 통계)"""
    files, stat = {}, {}
    for stem, kinds in payload["strings"].items():
        for kind, ext in KINDS.items():
            b = game.read(f"strings/{stem}_en.{ext}")
            if b is None:
                continue                                    # 그 플러그인이 안 깔려 있다
            rows = kinds.get(kind, [])
            by_id = {i: (m, t) for i, m, t in rows}
            by_text = {}
            for _, m, t in rows:
                by_text.setdefault(m, set()).add(t)
            table, st = {}, {"ko": 0, "moved": 0, "en": 0, "empty": 0}
            for sid, raw in unpack_strings(b, kind).items():
                text = decode(raw)
                if not text.strip():
                    table[sid] = raw
                    st["empty"] += 1
                    continue
                m, hit = mark(text), None
                if sid in by_id and by_id[sid][0] == m:
                    hit = by_id[sid][1]
                    st["ko"] += 1
                elif len(by_text.get(m, ())) == 1:
                    hit = next(iter(by_text[m]))
                    st["moved"] += 1
                else:
                    st["en"] += 1
                table[sid] = raw if hit is None else hit.encode("utf-8")
            files[f"Strings/{stem}_en.{ext}"] = pack_strings(table, kind)
            stat[f"{stem}.{ext}"] = st
    return files, stat


def build_ui(game, payload):
    b = game.read("interface/translate_en.txt")
    if b is None:
        return {}, {"ko": 0, "en": 0}
    st, lines = {"ko": 0, "en": 0}, []
    for ln in b.decode("utf-16").split("\r\n"):
        if "\t" in ln:
            k, en = ln.split("\t", 1)
            hit = payload["ui"].get(k)
            if hit and hit[0] == mark(en):
                ln = f"{k}\t{hit[1]}"
                st["ko"] += 1
            else:
                st["en"] += 1
        lines.append(ln)
    return {"Interface/Translate_en.txt": b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")}, st


# ── 화면 SWF ─────────────────────────────────────────────
def patch_edit(t, rename):
    """DefineEditText 한 개. rename: {옛 글꼴 이름: 새 이름, "=박힌 글": 한국어} → (새 바이트, 한 일 목록)"""
    p = 2 + (5 + (t[2] >> 3) * 4 + 7) // 8
    a, b = t[p], t[p + 1]
    q = p + 2 + (2 if a & 1 else 0)
    done = []
    for o, n in rename.items():                              # 화면 파일에 박힌 영어(번역표에 키가 없는 것)
        if o[0] == "=" and t.count(f">{o[1:]}<".encode()) == 1:
            t = t.replace(f">{o[1:]}<".encode(), f">{n}<".encode())
            done.append([o, n])
    if not b & 0x80:
        return t, done
    e = t.index(b"\0", q)
    old = t[q:e].decode("utf-8", "replace")
    if old not in rename:
        return t, done
    tail = t[e:]
    for o, n in rename.items():
        if o[0] != "=":
            tail = tail.replace(f'face="{o}"'.encode(), f'face="{n}"'.encode())
    return t[:q] + rename[old].encode() + tail, done + [[old, rename[old]]]


def patch_abc(t, rename):
    """DoABC 한 개. 상수표의 문자열이 rename 의 열쇠와 똑같으면 바꾼다(번역표 열쇠를 다른 화면과 함께 쓰는데 뜻이 다른 자리) → (새 바이트, 한 일 목록)"""
    def u30(p):
        v = s = 0
        while True:
            v |= (t[p] & 127) << s
            s += 7
            p += 1
            if not t[p - 1] & 128:
                return v, p

    def put(v):
        o = bytearray()
        while v > 127:
            o.append(v & 127 | 128)
            v >>= 7
        return bytes(o + bytes([v]))
    p = t.index(b"\0", 4) + 1 + 4                            # 깃발 · 이름 · 판 번호
    for _ in range(2):                                       # 정수 · 부호 없는 정수
        n, p = u30(p)
        for _ in range(n - 1):
            _, p = u30(p)
    n, p = u30(p)                                            # 실수
    p += 8 * max(n - 1, 0)
    n, p = u30(p)
    out, done, s = bytearray(t[:p]), [], p
    for _ in range(n - 1):
        q = p
        k, p = u30(p)
        x = t[p:p + k]
        p += k
        ko = rename.get(x.decode("utf-8", "replace"))
        if ko is not None:
            out += t[s:q] + put(len(ko.encode())) + ko.encode()
            s = p
            done.append([x.decode(), ko])
    return bytes(out + t[s:]), done


def patch_motd(t, table):
    """DoABC 한 개. 메인 화면 공지(베데스다 서버가 보내는 글)를 받는 SetMotd 맨 앞에 "글에 이 영어가 들어 있으면 이 한국어로" 를 끼운다 → (새 바이트, 한 일 목록)
    표에 없는 공지는 받은 그대로 나온다. 함수 꼴이 달라졌으면 손대지 않는다."""
    def u30(p):
        v = s = 0
        while True:
            v |= (t[p] & 127) << s
            s += 7
            p += 1
            if not t[p - 1] & 128:
                return v, p

    def put(v):
        o = bytearray()
        while v > 127:
            o.append(v & 127 | 128)
            v >>= 7
        return bytes(o + bytes([v]))
    p = t.index(b"\0", 4) + 1 + 4
    for _ in range(2):
        n, p = u30(p)
        for _ in range(n - 1):
            _, p = u30(p)
    n, p = u30(p)
    p += 8 * max(n - 1, 0)
    s0 = p                                                   # 문자열
    n, p = u30(p)
    s1, text = p, [b""]
    for _ in range(n - 1):
        k, p = u30(p)
        text.append(t[p:p + k])
        p += k
    n0 = p                                                   # 이름 공간
    n, p = u30(p)
    n1, spaces = p, [(0, 0)]
    for _ in range(n - 1):
        k = t[p]
        v, p = u30(p + 1)
        spaces.append((k, v))
    x0 = p                                                   # 이름 공간 묶음
    n, p = u30(p)
    for _ in range(n - 1):
        k, p = u30(p)
        for _ in range(k):
            _, p = u30(p)
    m0 = p                                                   # 이름
    n, p = u30(p)
    m1, names = p, [b""]
    for _ in range(n - 1):
        k = t[p]
        p += 1
        name = b""
        if k in (7, 13):
            _, p = u30(p)
            v, p = u30(p)
            name = text[v]
        elif k in (9, 14):
            v, p = u30(p)
            _, p = u30(p)
            name = text[v]
        elif k in (15, 16, 27, 28):
            _, p = u30(p)
        elif k == 29:
            _, p = u30(p)
            c, p = u30(p)
            for _ in range(c):
                _, p = u30(p)
        elif k not in (17, 18):
            return t, []
        names.append(name)
    e = p

    def any_of(name):
        return b"(?:" + b"|".join(re.escape(put(i)) for i, x in enumerate(names) if x == name) + b")"
    if not {b"GlobalFunc", b"Motd_tf", b"SetText"} <= set(names):
        return t, []
    at = [m.start() for m in re.finditer(b"\xd0\x30\x60" + any_of(b"GlobalFunc") + b"\xd0\x66" + any_of(b"Motd_tf") + b"\xd1\x27\x4f" + any_of(b"SetText") + b"\x03", t[e:], re.S)]
    if len(at) != 1:
        return t, []
    a = e + at[0]                                            # 함수 코드의 시작
    for k in (1, 2, 3):                                      # 바로 앞이 코드 길이
        size, q = u30(a - k)
        if q == a and t[a + size - 1:a + size + 2] == b"\x47\0\0":
            break
    else:
        return t, []
    ns = next((i for i, (k, v) in enumerate(spaces) if k == 8 and text[v] == b"http://adobe.com/AS3/2006/builtin"), None)
    if ns is None:
        return t, []
    add = [b"indexOf"] + [x.encode() for pair in table for x in pair]
    base, call = len(text), put(len(names))
    code = b""
    for i in range(len(table) - 1, -1, -1):                  # 뒤에서부터 쌓는다
        body = b"\x2c" + put(base + 2 + 2 * i) + b"\xd5"     # pushstring 한국어 · setlocal1
        code = b"\xd1\x2c" + put(base + 1 + 2 * i) + b"\x46" + call + b"\x01\x24\0\x15" + struct.pack("<I", len(body))[:3] + body + code
    code = b"\xd1\x12" + struct.pack("<I", len(code))[:3] + code    # 글이 비었으면 건너뜀
    return bytes(t[:s0] + put(base + len(add)) + t[s1:n0] + b"".join(put(len(x)) + x for x in add) + t[n0:m0]
                 + put(len(names) + 1) + t[m1:e] + b"\x07" + put(ns) + put(base)
                 + t[e:a - k] + put(size + len(code)) + t[a:a + 2] + code + t[a + 2:]), [list(x) for x in table]


def patch_swf(raw, plan):
    """글자 칸의 글꼴 이름을 갈래 이름으로, 박힌 영어를 한국어로 바꾼다. plan: {'*'|글자 칸 번호: {…}, 'abc': {스크립트 문자열: 새 글}, 'motd': [[공지에 든 영어, 새 글], …]} → (바이트, [[번호, 옛것, 새것], …])
    게임이 업데이트돼 칸 번호나 글이 달라졌으면 그 칸은 그대로 둔다."""
    if raw[:3] not in (b"CWS", b"FWS"):
        return raw, []
    abc, motd = plan.get("abc"), plan.get("motd")
    plan = {k if k == "*" else int(k): v for k, v in plan.items() if k not in ("abc", "motd")}
    d = zlib.decompress(raw[8:]) if raw[:3] == b"CWS" else raw[8:]
    p = (5 + (d[0] >> 3) * 4 + 7) // 8 + 4
    out, done = bytearray(d[:p]), []
    while p < len(d):
        s = p
        h, = struct.unpack_from("<H", d, p)
        p += 2
        c, k = h >> 6, h & 63
        if k == 63:
            k, = struct.unpack_from("<I", d, p)
            p += 4
        t = d[p:p + k]
        p += k
        if c == 37:
            i, = struct.unpack_from("<H", t)
            ren = plan.get(i) or plan.get("*")
            if ren:
                nt, did = patch_edit(t, ren)
                if did:
                    out += struct.pack("<HI", (37 << 6) | 63, len(nt)) + nt
                    done += [[i, *x] for x in did]
                    continue
        if c == 82 and (abc or motd):
            nt, did = patch_abc(t, abc) if abc else (t, [])
            did = [["abc", *x] for x in did]
            if motd:
                nt, more = patch_motd(nt, motd)
                did += [["motd", *x] for x in more]
            if did:
                out += struct.pack("<HI", (82 << 6) | 63, len(nt)) + nt
                done += did
                continue
        out += d[s:p]
        if c == 0:
            break
    body = zlib.compress(bytes(out), 9) if raw[:3] == b"CWS" else bytes(out)
    return raw[:4] + struct.pack("<I", len(out) + 8) + body, done


def build_swf(game, plan):
    files, stat = {}, {}
    for name, fields in plan["files"].items():
        raw = game.read("interface/" + name)
        if raw is None:
            continue
        try:
            b, done = patch_swf(raw, fields)
        except (struct.error, zlib.error, IndexError, ValueError):   # 게임이 업데이트돼 꼴이 달라졌다
            b, done = raw, []
        if done:
            files["Interface/" + name] = b
        stat[name] = len(done)
    return files, stat
'''
SOURCES['imgpatch'] = r'''"""한글 그림 넣기 — 게임 텍스처에서 글자가 바뀐 4x4 칸만 갈아 끼운다 (표준 라이브러리만, PC 설치기·덱 스크립트 공용).
Claude Opus 5.6, 2026-12-24 (imggen.py 에서 만들 때만 쓰는 부분을 빼고 떼어 냄)

- 조각(patch.bin)에는 바뀐 칸의 새 값과 자리만 들어 있다. 게임 그림은 사용자의 설치본에서 읽는다.
- 설치본의 원본 그림이 만들 때와 다르면(게임 업데이트) 그 그림만 건너뛰고 원문을 남긴다.
"""
import hashlib
import json
import struct
import zlib
from pathlib import Path

BPB = {71: 8, 77: 16, 83: 16}
FOURCC = {71: b'DXT1', 77: b'DXT5', 83: b'ATI2'}


def norm(s):
    return s.replace('\\', '/').lower().strip('/')


def dx10_index(path):
    """{이름: (w, h, 형식, 조각들)}"""
    with open(path, 'rb') as f:
        magic, _, kind, count, names = struct.unpack('<4sI4sIQ', f.read(24))
        if magic != b'BTDX' or kind != b'DX10':
            return {}
        recs = []
        for _ in range(count):
            cnt, sz, h, w, lv, fmt = struct.unpack('<13xBHHHBB2x', f.read(24))
            recs.append((w, h, fmt, lv, [struct.unpack('<QIIHHI', f.read(sz)) for _ in range(cnt)]))
        f.seek(names)
        return {norm(f.read(struct.unpack('<H', f.read(2))[0]).decode('cp1252')): r for r in recs}


def raw(path, rec):
    """그림 하나의 모든 밉(압축 푼 값)"""
    b = b''
    with open(path, 'rb') as f:
        for off, packed, size, s, e, _ in rec[4]:
            f.seek(off)
            x = f.read(packed or size)
            b += zlib.decompress(x) if packed else x
    return b


def mips(w, h, fmt, lv):
    """[(시작, 길이, 칸 가로 수, 칸 세로 수, w, h)]"""
    out, p = [], 0
    for i in range(lv):
        a, b = max(1, w >> i), max(1, h >> i)
        x, y = (a + 3) // 4, (b + 3) // 4
        n = x * y * BPB[fmt]
        out.append((p, n, x, y, a, b))
        p += n
    return out


def header(w, h, fmt, lv):
    first = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * BPB[fmt]
    pf = struct.pack('<II4s5I', 32, 4, FOURCC[fmt], 0, 0, 0, 0, 0)
    return (b'DDS ' + struct.pack('<7I', 124, 0x000A1007, h, w, first, 0, lv) + b'\0' * 44 + pf
            + struct.pack('<5I', 0x401008 if lv > 1 else 0x1000, 0, 0, 0, 0))


def load(path):
    b = Path(path).read_bytes()
    if b[:4] != b'HPI1':
        raise ValueError('그림 조각 파일이 아님')
    n, m = struct.unpack_from('<II', b, 4)
    return json.loads(b[12:12 + n]), zlib.decompress(b[12 + n:12 + n + m])


def make(data, out, patch, each=None):
    """설치본의 BA2 + 조각 → 낱개 DDS. 돌려주는 것: (만든 이름, 건너뛴 [이름, 까닭])"""
    idx, blob = load(patch)
    data, out = Path(data), Path(out)
    where = {}
    done, skip = [], []
    for i, m in enumerate(idx):
        if each:
            each(i, len(idx))
        a = data / m['archive']
        if m['archive'] not in where:
            try:
                where[m['archive']] = dx10_index(a) if a.exists() else {}
            except (OSError, struct.error, UnicodeDecodeError):
                where[m['archive']] = {}
        rec = where[m['archive']].get(m['name'])
        if not rec:
            skip.append([m['name'], '원본 없음'])
            continue
        try:
            full = bytearray(raw(a, rec))
        except (OSError, zlib.error):
            skip.append([m['name'], '원본을 읽지 못함'])
            continue
        if tuple(rec[:4]) != (m['w'], m['h'], m['fmt'], m['lv']) or hashlib.sha256(full).hexdigest() != m['sha']:
            skip.append([m['name'], '원본이 바뀜'])
            continue
        n = BPB[m['fmt']]
        for (s, ln, *_), (o, li, le) in zip(mips(m['w'], m['h'], m['fmt'], m['lv']), m['mips']):
            e = memoryview(blob)[o + li:o + li + le]
            for k, (i,) in enumerate(struct.iter_unpack('<I', blob[o:o + li])):
                full[s + i * n:s + i * n + n] = e[k * n:k * n + n]
        p = out / m['name']
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(header(m['w'], m['h'], m['fmt'], m['lv']) + full)
        done.append(m['name'])
    return done, skip
'''
SOURCES['engine'] = r'''"""폴아웃 4 한글패치 설치 엔진 (표준 라이브러리만 — PC 설치 마법사와 스팀덱 스크립트가 함께 쓴다).
Claude Opus 5.6, 2026-12-24

- 게임 원본 파일은 바꾸지 않는다. 지금 깔린 게임을 읽어 한국어 파일을 만들고 Data 폴더에 낱개로 더한다.
- 같은 자리에 다른 모드의 파일이 있으면 보관해 두고 한글패치 파일을 놓는다. 제거하면 되돌린다.
- 글꼴과 낱개 파일을 읽게 하는 설정 세 줄은 문서 폴더의 Fallout4Custom.ini 에 넣는다. 제거하면 원래 값으로 되돌린다.
- 게임 버전이 달라도 막지 않는다. 원문이 같은 줄만 한국어로 쓰고 나머지는 영어로 둔다.
- 도중에 끊겨도 기록이 남아 있어 다시 설치하거나 제거할 수 있다.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

import imgpatch
import langgen

APPID = 377160
EXE = "Fallout4.exe"
EXES = ("fallout4.exe", "fallout4launcher.exe")
STATE = ".hps-fallout4"
RECORD = STATE + "/installed.json"
ORIGINAL = STATE + "/original"
STAGE = STATE + "/stage"
ASSETS = {"strings.bin", "images.bin", "swf_plan.json", "plate.bin", "FontConfig_ko.txt", "fonts_ko.swf", "fonts_ko2.swf"}
FONTS = ("FontConfig_ko.txt", "fonts_ko.swf", "fonts_ko2.swf")
SETTINGS = (("Archive", "bInvalidateOlderFiles", "1"), ("Archive", "sResourceDataDirsFinal", ""),
            ("Fonts", "sFontConfigFile", "Interface\\FontConfig_ko.txt"))
LOGO = bytes.fromhex("66000100860606010065000040000000")     # 메인 화면의 로고 묶음(명판을 여기에 더한다)


class Problem(ValueError):
    """사용자에게 그대로 보여 줄 문장"""


# ── 경로 ─────────────────────────────────────────────────
def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def actual(base, rel):
    """base 아래의 실제 경로. 덱(리눅스)에서는 대소문자가 다른 기존 폴더·파일을 찾아 쓴다."""
    name = PurePosixPath(rel)
    if not name.parts or name.is_absolute() or ".." in name.parts or ":" in rel or "\\" in rel:
        raise Problem("설치 자료의 파일 경로가 올바르지 않습니다. " + rel)
    p = Path(base)
    for part in name.parts:
        q = p / part
        if os.name != "nt" and not q.exists() and p.is_dir():
            q = next((x for x in sorted(p.iterdir()) if x.name.casefold() == part.casefold()), q)
        p = q
    return p


def is_game(game):
    game = Path(game)
    return (game / EXE).is_file() and (game / "Data").is_dir() and any((game / "Data").glob("Fallout4 - Interface.ba2"))


def is_store(game):
    """Xbox 앱(PC 게임패스)판이나 그 DLC 폴더인지"""
    try:
        return b"BethesdaSoftworks.Fallout4" in (Path(game) / "MicrosoftGame.Config").read_bytes()
    except OSError:
        return False


def settings_dir(game):
    """Fallout4Custom.ini 가 있는 폴더"""
    name = "Fallout4 MS" if is_store(game) else "Fallout4"
    if os.name == "nt":
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf):
            raise Problem("문서 폴더를 찾지 못했습니다.")
        return Path(buf.value) / "My Games" / name
    game = Path(game)
    if game.parent.name != "common":
        raise Problem("스팀 라이브러리 안의 게임 폴더가 아닙니다.")
    home = game.parents[1] / f"compatdata/{APPID}/pfx/drive_c/users/steamuser"
    docs = next((home / n for n in ("Documents", "My Documents") if (home / n).is_dir()), home / "Documents")
    return actual(docs, "My Games/" + name)


def running(game):
    game = Path(game)
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, creationflags=0x08000000).stdout.lower()
        return any(b'"' + n.encode() + b'"' in out for n in EXES)
    for f in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if any(a.replace(b"\\", b"/").rsplit(b"/", 1)[-1].lower().decode("latin-1") in EXES for a in f.read_bytes().split(b"\0")):
                return True
        except OSError:
            continue
    return False


@contextmanager
def exclusive(game):
    game = Path(game)
    if not is_game(game):
        raise Problem("Fallout4.exe가 있는 게임 폴더를 선택해 주세요.")
    if running(game):
        raise Problem("폴아웃 4와 런처를 끈 뒤 다시 시도해 주세요.")
    state = game / STATE
    state.mkdir(exist_ok=True)
    lock = state / "lock"
    handle = open(lock, "a+b")
    try:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Problem("다른 설치 작업이 진행 중입니다.") from None
        yield
    finally:
        handle.close()
        try:
            lock.unlink()
            state.rmdir()                                    # 비었을 때만 지워진다
        except OSError:
            pass


def discover():
    """이 PC에 깔린 폴아웃 4 폴더들(스팀판 먼저, Xbox 앱판 다음)"""
    if os.name != "nt":
        return []
    import ctypes
    import winreg
    roots = []
    for hive, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(hive, key) as k:
                roots.append(Path(winreg.QueryValueEx(k, name)[0]))
        except OSError:
            pass
    libs = list(roots)
    for root in roots:
        try:
            text = (root / "steamapps/libraryfolders.vdf").read_text("utf-8", "replace")
        except OSError:
            continue
        libs += [Path(x.replace("\\\\", "\\")) for x in re.findall(r'"path"\s+"([^"]+)"', text)]
    found = [x / "steamapps/common/Fallout 4" for x in libs]
    drives = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        drive = Path(f"{chr(65 + i)}:/")
        if not drives >> i & 1 or ctypes.windll.kernel32.GetDriveTypeW(str(drive)) != 3:
            continue
        name = "XboxGames"
        try:
            b = (drive / ".GamingRoot").read_bytes()
            if b[:4] == b"RGBX":
                name = b[8:].decode("utf-16-le").split("\0")[0].strip("\\/") or name
        except (OSError, UnicodeError):
            pass
        found += sorted((drive / name).glob("*/Content"))
    out = []
    for g in found:
        try:
            if is_game(g) and g.resolve() not in out:
                out.append(g.resolve())
        except OSError:
            continue
    return out


# ── 설치 기록 ────────────────────────────────────────────
def read_record(game):
    p = Path(game) / RECORD
    if not p.is_file():
        return None
    r = json.loads(p.read_text("utf-8"))
    if r.get("appid") != APPID:
        raise Problem("설치 기록이 이 게임의 기록이 아닙니다.")
    for rel, x in r["files"].items():
        actual(game, rel)
        if not rel.casefold().startswith("data/") or not all(re.fullmatch("[0-9a-f]{64}", h) for h in x["sha"]):
            raise Problem("설치 기록이 손상되었습니다.")
    return r


def write_record(game, r):
    p = Path(game) / RECORD
    p.parent.mkdir(exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf-8")
    os.replace(t, p)


def kept_path(rel):
    """다른 모드의 파일을 보관하는 자리"""
    return ORIGINAL + "/" + hashlib.sha256(rel.casefold().encode()).hexdigest()[:32]


# ── 설정 파일 ────────────────────────────────────────────
def ini_get(text, section, key):
    """(값 | None, 그 줄의 자리)"""
    now, at = None, None
    lines = text.splitlines(keepends=True)
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("[") and "]" in s:
            now = s[1:s.index("]")].strip().casefold()
        elif now == section.casefold() and "=" in s and not s.startswith((";", "#")) and s.split("=", 1)[0].strip().casefold() == key.casefold():
            return s.split("=", 1)[1].strip(), i
    return None, at


def ini_set(text, section, key, value):
    """값을 넣거나(value=None 이면 그 줄을 뺀다) 바꾼다. 나머지 줄은 그대로 둔다."""
    nl = "\r\n" if "\r\n" in text or not text else "\n"
    old, i = ini_get(text, section, key)
    lines = text.splitlines(keepends=True)
    if i is not None:
        if value is None:
            del lines[i]
        else:
            lines[i] = lines[i][:len(lines[i]) - len(lines[i].lstrip())] + f"{key}={value}" + nl
        return "".join(lines)
    if value is None:
        return text
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("[") and "]" in s and s[1:s.index("]")].strip().casefold() == section.casefold():
            if not ln.endswith("\n"):
                lines[i] = ln + nl
            lines.insert(i + 1, f"{key}={value}{nl}")
            return "".join(lines)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += nl
    if lines and lines[-1].strip():
        lines.append(nl)
    return "".join(lines + [f"[{section}]{nl}", f"{key}={value}{nl}"])


def write_settings(path, text):
    """읽기 전용으로 잠가 둔 설정 파일도 바꾸고, 잠금은 그대로 돌려 놓는다."""
    data = text.encode("latin-1")
    mode = path.stat().st_mode if path.exists() else None
    if mode is not None and not mode & stat.S_IWRITE:
        path.chmod(mode | stat.S_IWRITE)
    fd, name = tempfile.mkstemp(prefix=".hps-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if mode is not None:
            os.chmod(name, mode)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def apply_settings(game, old):
    folder = settings_dir(game)
    p = actual(folder, "Fallout4Custom.ini")
    made = []
    for q in reversed([folder, *folder.parents]):
        if not q.exists():
            q.mkdir()
            made.append(str(q))
    text = p.read_bytes().decode("latin-1") if p.exists() else ""
    before = {(s, k): v for s, k, v in (old or {}).get("before", [])}
    rec = {"path": str(p), "created": (old or {}).get("created", not p.exists()), "folders": (old or {}).get("folders", []) + made, "before": []}
    for s, k, v in SETTINGS:
        now, _ = ini_get(text, s, k)
        # 업데이트할 때는 처음 설치하기 전 값을 이어 간다. 그사이 사용자가 바꿨으면 그 값을 새로 적는다.
        rec["before"].append([s, k, before[s, k] if (s, k) in before and now == v else now])
        if now != v:
            text = ini_set(text, s, k, v)
    write_settings(p, text)
    return rec


def restore_settings(game, rec, log):
    p = Path(rec["path"])
    if p.is_file():
        text = p.read_bytes().decode("latin-1")
        loose = any(s == "Archive" and v is None for s, _, v in rec["before"]) and loose_mods(game)
        for s, k, v in rec["before"]:
            want = next(x[2] for x in SETTINGS if x[:2] == (s, k))
            if ini_get(text, s, k)[0] != want or v == want:
                continue                                     # 사용자가 바꿨거나 원래 그 값이었다
            if s != "Archive" or v is not None or not loose:
                text = ini_set(text, s, k, v)
        if loose:
            log("다른 모드의 낱개 파일이 있어, 낱개 파일을 읽는 설정은 남겨 두었습니다.")
        # 게임이 창 위치 두 줄을 이 파일에 스스로 적는다. 우리가 만든 파일에 그것만 남았으면 파일째 지운다.
        body = [ln for ln in text.splitlines() if ln.strip() and not re.match(r"(?i)\s*(\[|ilocation [xy]\s*=)", ln)]
        if rec["created"] and not body:
            p.unlink()
        else:
            for s in {x[0] for x in SETTINGS}:               # 우리가 만든 빈 칸 제목은 치운다
                text = re.sub(rf"(?im)(?:^[ \t]*\r?\n)?^\[{s}\][ \t]*\r?\n(?=\s*(?:\[|\Z))", "", text)
            write_settings(p, text)
    for q in reversed(rec["folders"]):
        try:
            Path(q).rmdir()
        except OSError:
            pass


def loose_mods(game):
    """우리 파일을 뺀 뒤에도 Data 에 낱개 파일이 남아 있는지"""
    data = Path(game) / "Data"
    for d in data.iterdir():
        if d.is_dir() and d.name.casefold() in ("textures", "meshes", "materials", "interface", "sound", "music", "scripts", "strings", "vis", "programs"):
            if any(x.is_file() for x in d.rglob("*")):
                return True
    return False


# ── 메인 화면 명판 ───────────────────────────────────────
def swf_tags(d, p):
    while p < len(d):
        s = p
        h, = struct.unpack_from("<H", d, p)
        p += 2
        c, k = h >> 6, h & 63
        if k == 63:
            k, = struct.unpack_from("<I", d, p)
            p += 4
        yield c, s, p, p + k
        p += k
        if c == 0:
            return


def add_plate(raw, plate):
    """메인 화면 로고 묶음에 명판을 더한다. 메뉴 구조가 달라졌으면 그대로 돌려준다 → (바이트, 넣었나)"""
    if raw[:3] != b"CWS":
        return raw, False
    d = zlib.decompress(raw[8:])
    first = (5 + (d[0] >> 3) * 4 + 7) // 8 + 4
    n, = struct.unpack_from("<I", plate)
    define, place = plate[4:4 + n], plate[4 + n:]
    mine = {struct.unpack_from("<H", define, p)[0] for _, _, p, _ in swf_tags(define, 0)}
    logo, used = [], set()
    for c, s, p, e in swf_tags(d, first):
        if c in (2, 6, 7, 10, 11, 14, 20, 21, 22, 32, 33, 34, 35, 36, 37, 39, 46, 48, 60, 75, 83, 84, 87, 90, 91):
            used.add(struct.unpack_from("<H", d, p)[0])
        if c == 39 and d[p:e] == LOGO:
            logo.append((s, e))
    if len(logo) != 1 or used & mine:
        return raw, False
    (s, e), body = logo[0], LOGO[:-4] + place + LOGO[-4:]
    sprite = struct.pack("<H", 39 << 6 | min(len(body), 63)) + (struct.pack("<I", len(body)) if len(body) > 62 else b"") + body
    new = d[:s] + define + sprite + d[e:]
    return raw[:4] + struct.pack("<I", len(new) + 8) + zlib.compress(new, 9), True


# ── 한국어 파일 만들기 ───────────────────────────────────
def data_folders(game):
    """본편과 DLC 의 Data 폴더. Xbox 앱판은 DLC 가 따로 깔린다."""
    game = Path(game)
    out = [game / "Data"]
    if is_store(game):
        out += [p / "Data" for p in sorted(game.parents[1].glob("*/Content")) if p != game and is_store(p) and (p / "Data").is_dir()]
    return out


def load_assets(payload):
    with zipfile.ZipFile(payload) as z:
        man = json.loads(z.read("manifest.json"))
        if man.get("appid") != APPID or set(z.namelist()) != {"manifest.json", *ASSETS} or set(man["files"]) != ASSETS:
            raise Problem("설치 자료의 파일 목록이 맞지 않습니다. 배포물을 다시 내려받아 주세요.")
        got = {n: z.read(n) for n in ASSETS}
    if any(hashlib.sha256(b).hexdigest() != man["files"][n] for n, b in got.items()):
        raise Problem("설치 자료가 손상되었습니다. 배포물을 다시 내려받아 주세요.")
    return man, got


def generate(game, got, stage, step):
    """지금 깔린 게임을 읽어 stage 에 파일을 만든다 → (상대 경로 목록, 통계)"""
    made, stat = [], {}

    def put(rel, b):
        p = stage / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        made.append(rel)
    step(8, "게임 글 읽는 중")
    folders = data_folders(game)
    src = langgen.Game(folders[0])
    for extra in folders[1:]:
        for k, v in langgen.Game(extra).where.items():
            src.where.setdefault(k, v)
    pay = json.loads(zlib.decompress(got["strings.bin"]))
    files, st = langgen.build_strings(src, pay)
    if not files:
        raise Problem("게임에서 영어 글 파일을 찾지 못했습니다. 스팀에서 게임 언어를 영어로 두고 파일 무결성을 확인해 주세요.")
    ui, st_ui = langgen.build_ui(src, pay)
    step(30, "한국어 글 만드는 중")
    swf, st_swf = langgen.build_swf(src, json.loads(got["swf_plan.json"]))
    if "Interface/MainMenu.swf" in swf:
        swf["Interface/MainMenu.swf"], stat["plate"] = add_plate(swf["Interface/MainMenu.swf"], got["plate.bin"])
    for rel, b in {**files, **ui, **swf, **{"Interface/" + n: got[n] for n in FONTS}}.items():
        put(rel, b)
    stat["strings"] = {k: sum(x[k] for x in st.values()) for k in ("ko", "moved", "en", "empty")}
    base = [x for k, x in st.items() if k.startswith("Fallout4.")]
    stat["base"] = {k: sum(x[k] for x in base) for k in ("ko", "moved", "en")}
    stat["ui"], stat["swf"] = st_ui, st_swf
    step(40, "한글 그림 만드는 중")
    with tempfile.NamedTemporaryFile(prefix="hps-", dir=stage, delete=False) as f:
        f.write(got["images.bin"])
    try:
        done, skip = imgpatch.make(folders[0], stage, f.name, lambda i, n: step(40 + 30 * i // n, "한글 그림 만드는 중"))
    finally:
        Path(f.name).unlink()
    made += done
    stat["images"] = {"ko": len(done), "en": len(skip)}
    return made, stat


def source_mark(game):
    """게임이 업데이트됐는지 견줄 값(글이 든 묶음의 크기와 고친 시각)"""
    h = hashlib.sha256()
    for d in data_folders(game):
        for p in sorted(d.glob("*.ba2")):
            if re.fullmatch(r"(?i)(fallout4 - (interface|startup)|dlc.* - main|cc.* - main)\.ba2", p.name):
                s = p.stat()
                h.update(f"{p.name.casefold()}|{s.st_size}|{int(s.st_mtime)}\n".encode())
    return h.hexdigest()


# ── 설치 · 제거 ──────────────────────────────────────────
def install(game, payload, log=print, step=lambda n, t: None, fail_after=None):
    game = Path(game).resolve()
    with exclusive(game):
        man, got = load_assets(payload)
        first = read_record(game)
        old = first or {"files": {}, "dirs": []}
        stage = game / STAGE
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        try:
            if shutil.disk_usage(game).free < man["space"]:
                raise Problem(f"저장 공간이 모자랍니다. {man['space'] // 1_000_000}MB 이상 비워 주세요.")
            made, stat = generate(game, got, stage, step)
            step(72, "파일 확인 중")
            plan = {}
            for r in made:
                rel = "Data/" + r
                dest = actual(game, rel)
                rel = dest.relative_to(game).as_posix()
                new, prev = sha_file(stage / r), old["files"].get(rel)
                now = sha_file(dest) if dest.is_file() else None
                other = now is not None and now != new and now not in (prev or {}).get("sha", [])
                plan[rel] = {"from": r, "new": new, "now": now, "other": now if other else None, "prev": prev}
            # 먼저 무엇을 놓을지 적는다. 여기서 끊겨도 제거하거나 다시 설치하면 된다.
            rec = {"appid": APPID, "version": man["version"], "stage": man["stage"], "variant": man["variant"], "complete": False,
                   "files": {}, "dirs": list(old["dirs"]), "settings": old.get("settings"), "stat": stat, "source": source_mark(game)}
            for rel, x in plan.items():
                prev = x["prev"] or {}
                rec["files"][rel] = {"sha": sorted({x["new"], *prev.get("sha", [])}), "kept": x["other"] or prev.get("kept")}
            gone = {rel: x for rel, x in old["files"].items() if rel not in plan}
            rec["files"].update(gone)
            for rel in plan:
                for q in reversed(PurePosixPath(rel).parents):
                    if q.parts and not (game / q).exists() and q.as_posix() not in rec["dirs"]:
                        rec["dirs"].append(q.as_posix())
            write_record(game, rec)
            moved = 0
            for i, (rel, x) in enumerate(plan.items()):
                dest = game / rel
                if x["other"]:
                    keep = game / kept_path(rel)
                    keep.parent.mkdir(exist_ok=True)
                    os.replace(dest, keep)
                    moved += 1
                if x["now"] != x["new"]:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(stage / x["from"], dest)
                if fail_after == i:
                    raise OSError("모의 쓰기 오류")
                if not i % 20:
                    step(75 + 18 * i // len(plan), "게임에 넣는 중")
            for rel, x in gone.items():                      # 이번 버전에 없는 옛 파일
                put_back(game, rel, x)
                del rec["files"][rel]
            for rel, x in plan.items():
                rec["files"][rel]["sha"] = [x["new"]]
            step(95, "설정 넣는 중")
            rec["settings"] = apply_settings(game, old.get("settings"))
            rec["complete"] = True
            write_record(game, rec)
        except BaseException:
            shutil.rmtree(stage, ignore_errors=True)
            if first is None and (rec := read_record(game)):
                remove(game, rec, log, step)                 # 처음 설치하다 실패하면 설치 전으로 되돌린다
            raise
        shutil.rmtree(stage, ignore_errors=True)
        if moved:
            log(f"다른 모드의 파일 {moved}개를 보관하고 한글패치 파일로 바꿨습니다. 제거하면 되돌립니다.")
        for t in notices(rec):
            log(t)
        step(100, "설치 완료")
        log("한글패치를 설치했습니다.")
        return rec


def notices(rec):
    """설치 결과에서 사용자가 알아야 할 것"""
    s, out = rec["stat"], []
    base = s["base"]
    hit = base["ko"] + base["moved"]
    if hit < base["en"]:
        out.append("게임의 글이 영어 원본과 많이 달라 한국어가 거의 들어가지 않았습니다. 다른 한글패치를 쓰고 있다면 제거하고, "
                   "스팀에서 게임 파일 무결성을 확인한 뒤 다시 설치해 주세요.")
    elif s["strings"]["en"]:
        out.append(f"게임이 업데이트되어 새로 생긴 글 {s['strings']['en']:,}줄은 영어로 나옵니다.")
    if s["images"]["en"]:
        out.append(f"게임에서 바뀐 그림 {s['images']['en']}장은 원래 그림으로 나옵니다.")
    return out


def put_back(game, rel, x):
    """우리 파일을 빼고 보관한 것을 되돌린다 → 사용자가 바꾼 파일이라 남겼으면 True"""
    dest, keep = Path(game) / rel, Path(game) / kept_path(rel)
    if dest.is_file() and sha_file(dest) not in x["sha"]:
        keep.unlink(missing_ok=True)
        return True
    if x["kept"] and keep.is_file():
        os.replace(keep, dest)
    else:
        dest.unlink(missing_ok=True)
    return False


def remove(game, rec, log, step):
    left = []
    for i, (rel, x) in enumerate(rec["files"].items()):
        if put_back(game, rel, x):
            left.append(rel)
        if not i % 20:
            step(5 + 85 * i // len(rec["files"]), "제거하는 중")
    for d in sorted(rec["dirs"], key=len, reverse=True):
        try:
            (game / d).rmdir()                               # 비었을 때만
        except OSError:
            pass
    if rec.get("settings"):
        restore_settings(game, rec["settings"], log)
    shutil.rmtree(game / STAGE, ignore_errors=True)
    try:
        (game / ORIGINAL).rmdir()
    except OSError:
        pass
    (game / RECORD).unlink()
    return left


def uninstall(game, log=print, step=lambda n, t: None):
    """→ 남겨 둔 파일 목록 | None(설치되어 있지 않음)"""
    game = Path(game).resolve()
    with exclusive(game):
        rec = read_record(game)
        if rec is None:
            log("설치된 한글패치가 없습니다.")
            return None
        left = remove(game, rec, log, step)
        if left:
            log(f"설치한 뒤 바뀐 파일 {len(left)}개는 지우지 않았습니다.")
        step(100, "제거 완료")
        log("한글패치를 제거했습니다.")
        return left


def state(game):
    """→ {'installed', 'version', 'complete', 'stale'}. stale: 설치한 뒤 게임이 업데이트됨"""
    rec = read_record(game)
    if rec is None:
        return {"installed": False, "version": "", "complete": False, "stale": False}
    return {"installed": True, "version": rec["version"], "complete": rec["complete"], "stale": rec["source"] != source_mark(game)}
'''
for name, text in SOURCES.items():
    m = sys.modules[name] = types.ModuleType(name)
    m.__file__ = __file__
    exec(compile(text, name + '.py', 'exec'), m.__dict__)

"""스팀덱 설치 스크립트의 본문. build.py 가 엔진과 한 파일(deck_install.py)로 묶는다. 규약: deck/CONTRACT_DECK_SCRIPT.md
Claude Opus 5.6, 2026-12-24"""
import argparse
import json
from pathlib import Path

import engine as E


def main():
    ap = argparse.ArgumentParser()
    act = ap.add_mutually_exclusive_group(required=True)
    for a in ("status", "install", "uninstall"):
        act.add_argument("--" + a, action="store_true")
    ap.add_argument("--game", required=True)
    ap.add_argument("--steam-root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--yes", action="store_true")
    a, _ = ap.parse_known_args()
    game = Path(a.game).resolve()

    def step(n, t):
        print(f"@hps progress {n} {t}", flush=True)
    try:
        if a.status:
            blocked = ""
            if not E.is_game(game):
                blocked = "폴아웃 4 설치 폴더를 확인해 주세요."
            elif E.running(game):
                blocked = "폴아웃 4를 끈 뒤 다시 시도해 주세요."
            s = E.state(game) if not blocked or (game / E.RECORD).is_file() else {"installed": False, "version": "", "stale": False, "complete": False}
            notes = []
            if s["installed"] and s["stale"]:
                notes.append("한글패치를 설치한 뒤 게임이 업데이트되었습니다. 한글패치를 다시 설치해 주세요.")
            elif s["installed"] and not s["complete"]:
                notes.append("설치가 도중에 끊겼습니다. 다시 설치해 주세요.")
            out = {"ok": True, "installed": s["installed"], "version": s["version"], "blocked": blocked, "code": "", "notes": notes}
        elif not a.yes:
            raise E.Problem("설치와 제거에는 --yes 가 필요합니다.")
        elif a.install:
            here = Path(__file__).resolve().parent
            man = json.loads((here / "manifest.json").read_text("utf-8"))
            pay = here / "payload.zip"
            if not pay.is_file() or E.sha_file(pay) != man["payload_sha256"]:
                raise E.Problem("설치 자료가 손상되었습니다. 배포물을 다시 내려받아 주세요.")
            rec = E.install(game, pay, step=step)
            files = [{"path": rel, "before": x["kept"], "after": x["sha"][0], "on_change": "keep",
                      **({"backup": E.kept_path(rel)} if x["kept"] else {})} for rel, x in rec["files"].items()]
            out = {"ok": True, "version": rec["version"], "launch_line": "",
                   "notes": ["게임이 업데이트되면 한글패치를 다시 설치해 주세요.", *E.notices(rec)][:6],
                   "warnings": ["게임의 문서 폴더에 있는 Fallout4Custom.ini에 설정 세 줄을 넣었습니다. 제거하면 되돌립니다."],
                   "receipt": {"markers": [E.RECORD], "files": files, "cleanup": [E.RECORD]}}
        else:
            left = E.uninstall(game, step=step)
            out = {"ok": True, "warnings": [], "notes": [f"설치한 뒤 바뀐 파일 {len(left)}개는 지우지 않았습니다."] if left else []}
    except (OSError, ValueError, KeyError) as e:
        out = {"ok": False, "error": str(e), "code": "install_failed"}
    print(json.dumps(out, ensure_ascii=False, separators=(",", ":")), flush=True)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
