"""把生成的 DXF 光栅化为高分辨率 PNG 预览（不依赖 CAXA 界面）。

用法：CAXA_OUT=<工作目录> python render_preview.py [*.dxf ...]
不传参数时渲染 OUT 下默认的 A4 两份。
"""
import glob
import os
import math
import ezdxf
from PIL import Image, ImageDraw, ImageFont

_HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CAXA_OUT") or os.path.join(os.path.dirname(_HERE), "out")
DEST_DIR = os.environ.get("CAXA_DEST") or os.path.join(OUT, "交付")
FONT = r"C:/Windows/Fonts/simfang.ttf"   # 预览近似：仿宋（CXGDT.ttf 的 cmap PIL 读不出）
FONT_LATIN = FONT
FONTMAP = {"GB_数字": FONT_LATIN, "标准": FONT}
S = 4  # px per mm

COLORS = {
    "0_粗实线":     (25, 25, 25),
    "1_细实线":     (70, 70, 70),
    "2_中心线":     (210, 40, 40),
    "3_虚线":       (120, 120, 120),
    "4_尺寸标注":   (0, 150, 70),
    "6_文字说明":   (25, 25, 25),
    "7_图框标题栏": (25, 25, 25),
    "0":            (25, 25, 25),
}


def render(dxf, png):
    d = ezdxf.readfile(dxf)
    W = 210 * S if "A4" in os.path.basename(dxf) else 297 * S
    H = 297 * S if "A4" in os.path.basename(dxf) else 420 * S
    im = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(im)

    def P(x, y):
        return (x * S, (H / S - y) * S)

    def seg(p1, p2, color, layer, width=1):
        a, b = P(*p1), P(*p2)
        lt = d.layers.get(layer).dxf.linetype if layer in d.layers else "CONTINUOUS"
        if lt in ("DASHED", "CENTER"):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1:
                return
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            dash, gap = (9, 4) if lt == "DASHED" else (14, 3)
            t = 0.0
            while t < L:
                e = min(t + dash, L)
                dr.line([(a[0] + ux * t, a[1] + uy * t),
                         (a[0] + ux * e, a[1] + uy * e)], fill=color, width=width)
                t = e + gap
        else:
            dr.line([a, b], fill=color, width=width)

    for e in d.modelspace():
        layer = e.dxf.layer
        col = COLORS.get(layer, (25, 25, 25))
        t = e.dxftype()
        if t == "LINE":
            seg((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y),
                col, layer, 2 if layer in ("0_粗实线", "7_图框标题栏") else 1)
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.vertices()]
            if e.closed:
                pts.append(pts[0])
            for i in range(len(pts) - 1):
                seg(pts[i], pts[i + 1], col, layer,
                    2 if layer in ("0_粗实线", "7_图框标题栏") else 1)
        elif t == "CIRCLE":
            c = e.dxf.center
            r = e.dxf.radius
            dr.ellipse([P(c.x - r, c.y + r), P(c.x + r, c.y - r)],
                       outline=col, width=2)
        elif t == "SOLID":
            pts = [(v[0], v[1]) for v in e.vertices()]
            dr.polygon([P(*p) for p in pts], fill=col)
        elif t == "TEXT":
            q = e.dxf.insert
            h = e.dxf.height
            txt = e.dxf.text
            # 对齐码：halign 1=居中 2=右；valign 2=正中 3=顶。用了对齐码就得按对齐点画。
            ha = e.dxf.get("halign", 0)
            va = e.dxf.get("valign", 0)
            if ha or va:
                q = e.dxf.get("align_point", q)
            try:
                f = ImageFont.truetype(FONTMAP.get(e.dxf.style, FONT),
                                       max(6, int(h * S * 1.15)))
            except OSError:
                f = ImageFont.load_default()
            tmp = Image.new("RGBA", (900, 120), (0, 0, 0, 0))
            td = ImageDraw.Draw(tmp)
            td.text((0, 0), txt, font=f, fill=col + (255,))
            bbox = tmp.getbbox()
            if bbox:                      # 收紧到墨迹本身，否则居中会按 900x120 的空白画布算
                tmp = tmp.crop(bbox)
            dx = -tmp.width / 2 if ha == 1 else (-tmp.width if ha == 2 else 0)
            dy = -tmp.height / 2 if va == 2 else (-tmp.height if va == 3 else -h * S * 1.1)
            if abs(e.dxf.rotation - 90) < 1:
                tmp = tmp.rotate(90, expand=True)
                im.paste(tmp, (int(q.x * S), int((H / S - q.y) * S - tmp.height)), tmp)
            else:
                im.paste(tmp, (int(q.x * S + dx), int((H / S - q.y) * S + dy)), tmp)

    im.save(png)
    print(png, im.size, os.path.getsize(png), "bytes")


import sys

# 默认渲染 OUT 目录下所有由 make_company_templates.py 产出的 dxf（换零件名也不用改这里）；
# 也可显式传文件名或绝对路径。
_targets = sys.argv[1:]
if not _targets:
    _targets = sorted(f for f in os.listdir(OUT)
                      if f.lower().endswith(".dxf") and not f.startswith("caxa_gbk"))
for name in _targets:
    src = name if os.path.isabs(name) else os.path.join(OUT, name)
    if not os.path.exists(src):
        print("SKIP (missing):", src)
        continue
    render(src, src.replace(".dxf", "-预览.png"))
