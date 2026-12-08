"""修正 DXF 文件头里的图纸图限 $LIMMAX/$PLIMMAX（字节级改写，不涉及编码）。
ezdxf 对这几个点变量赋值后保存不生效，故直接在文本层改写。
用法: python patch_limits.py <dxf> <w> <h>
"""
import sys


def patch(path, w, h):
    with open(path, "rb") as f:
        data = f.read()
    lines = data.split(b"\n")
    hit = 0
    for i, raw in enumerate(lines):
        if raw.strip() in (b"$LIMMAX", b"$PLIMMAX"):
            j = i + 1
            while j < len(lines) - 1 and lines[j].strip() != b"10":
                j += 1
            if j + 1 < len(lines):
                lines[j + 1] = b"%.1f" % w
            while j < len(lines) - 1 and lines[j].strip() != b"20":
                j += 1
            if j + 1 < len(lines):
                lines[j + 1] = b"%.1f" % h
                hit += 1
    with open(path, "wb") as f:
        f.write(b"\n".join(lines))
    return hit


if __name__ == "__main__":
    p, w, h = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    print("patched pairs:", patch(p, w, h), "->", w, h)
