"""한글 그림 넣기 — 게임 텍스처에서 글자가 바뀐 4x4 칸만 갈아 끼운다 (표준 라이브러리만, PC 설치기·덱 스크립트 공용).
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
