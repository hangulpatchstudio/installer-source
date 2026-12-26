"""폴아웃 4 한국어 파일을 '지금 깔린 게임' 에서 만들어 내는 핵심 (표준 라이브러리만 — PC 설치기·덱 스크립트 공용).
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
