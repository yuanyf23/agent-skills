"""按公司归档图纸样式生成 A4 / A3 竖放图框模板与完整图纸（DXF，可编辑图元）。

参考：BRT-10 锁紧轴套图纸（示例科技有限公司），A4 竖放 210x297、1:1、
      文本风格"标准"（长仿宋工程字）、标注风格 GB_尺寸。
      左侧装订/会签竖栏 + 底部公司标题栏 + 右上张次/密级格 + 左下技术要求块。

同时输出：
    A4 / A3  ×  完整图纸（三视图 + 尺寸标注 + 技术要求） / 空白模板（仅图框）
视图几何由 PART 参数生成：120x30x30、槽口 59.88、槽底 18.88、槽深 20.5（由 45° 斜壁决定）、
2-φ9 通孔中心距 100，比例 1:1 不缩放。
尺寸标注统一保留一位小数；45° 角度以竖直基准线为基准画角度标注。
"""
import math
import os
import shutil
import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.math import Vec3

from patch_limits import patch as patch_limits

HERE = os.path.dirname(os.path.abspath(__file__))
# 工作目录：先出 DXF 再转 exb；交付目录：最终给用户的文件夹。
OUT = os.environ.get("CAXA_OUT") or os.path.join(os.path.dirname(HERE), "out")
DEST_DIR = os.environ.get("CAXA_DEST") or os.path.join(OUT, "交付")
os.makedirs(OUT, exist_ok=True)
os.makedirs(DEST_DIR, exist_ok=True)
# CAXA 能正确显示中文的 GBK/ANSI_936 底稿（图层与标注风格齐全，图元已被清空）。
# 必须基于它重建，否则 ezdxf 默认 cp1252 会让中文全变方块。
FIXED_BASE = os.path.join(os.path.dirname(HERE), "assets", "caxa_gbk_base.dxf")
if not os.path.exists(FIXED_BASE):
    raise SystemExit("缺少 GBK 底稿 assets/caxa_gbk_base.dxf")

LW, TH = 25.7, 58.0          # 左侧装订栏宽 / 标题栏高（两幅面保持绝对尺寸）
H_DIM, WIDTH_FAC = 3.0, 0.85  # 尺寸数字字高 / 长仿宋宽度系数
ARROW_L, ARROW_W = 3.0, 1.0
EXT_GAP, EXT_OVER = 2.0, 2.0

LAYERS = {
    "0_粗实线":     (7, "CONTINUOUS", 35),
    "1_细实线":     (7, "CONTINUOUS", 18),
    "2_中心线":     (1, "CENTER",     18),
    "3_虚线":       (7, "DASHED",     18),
    "4_尺寸标注":   (3, "CONTINUOUS", 18),
    "6_文字说明":   (7, "CONTINUOUS", 18),
    "7_图框标题栏": (7, "CONTINUOUS", 25),
}
C, THIN, CL, HID, DIM, TXT, FRM = list(LAYERS)

# ---------------- 零件参数（换零件只改这里 + 视图/标注段） ----------------
# 2026-11-16：探管夹持工装-2。工装置于下沉 60mm 的坑中使用，高度由 30 升到 110
# （+80，埋入 60、露出坑沿约 50）；其余（长 120、宽 30、梯形槽 59.88/18.88、
# 2-φ9 孔距 100、材料铝合金7075、图号 CLAMP-D48）与探管固定工装-1 相同。
PART = {
    "name":     "探管夹持工装-2",     # 标题栏零件名
    "dwg_no":   "CLAMP-D48",          # 标题栏图号
    "material": "铝合金7075",          # 标题栏材料
    "length":   120.0,                # 长度（主视图横向）
    "width":    30.0,                 # 宽度（梯形槽贯通方向，俯视图竖向）
    "thick":   110.0,                 # 高度（主视图竖向）：30 + 80，下沉 60mm 坑用
    "mouth_half":  29.941,            # 梯形槽槽口半宽（槽口 59.88）
    "bottom_half":  9.441,            # 梯形槽槽底半宽（槽底 18.88）
    "hole_d":       9.0,              # 通孔直径 2-φ9
    "hole_offset": 50.0,              # 通孔中心距一半（孔距 100）
}


def fmt(v):
    """尺寸标注统一保留一位小数（用户 2026-11-16 要求）。"""
    return "%.1f" % v



def X(v, W):
    """把 A4 基准横坐标映射到目标幅面（左栏宽固定，其余按右边界拉伸）。"""
    return v if v <= LW else LW + (v - LW) * (W - LW) / (210.0 - LW)


# 注意：这里**不要**再用"估算字宽倒推插入点"的办法做居中。
# 早期版本按 汉字 1.12×h / ASCII 0.51×h 估宽，实测偏差 3~5mm 且把公司名顶出格子，
# 原因是 CXGDT.ttf 只有 103 个字形，汉字实际由后备字体渲染，宽度随字号、字形变化。
# 现在统一用 center_text() 的 DXF 对齐码，交给 CAXA 自己按真实度量居中。


def build(paper, with_views, path):
    W, H = (210.0, 297.0) if paper == "A4" else (297.0, 420.0)
    doc = ezdxf.readfile(FIXED_BASE)
    msp = doc.modelspace()
    for e in list(msp):
        msp.delete_entity(e)                 # 清空底稿图元，保留编码/图层/样式
    doc.encoding = "gbk"
    doc.header["$DWGCODEPAGE"] = "ANSI_936"   # 关键：中文必须按 GBK 读写
    doc.header["$INSUNITS"] = 4
    # 图纸幅面/图限：让 CAXA 特性面板显示的幅面与实际图框一致（底稿原是 A3 横放）
    # 注意：点参数必须用 Vec3 赋值，传 tuple 会被静默忽略。
    doc.header["$LIMMIN"] = Vec3(0, 0, 0)
    doc.header["$LIMMAX"] = Vec3(W, H, 0)
    doc.header["$PLIMMIN"] = Vec3(0, 0, 0)
    doc.header["$PLIMMAX"] = Vec3(W, H, 0)
    for name, (color, ltype, lw) in LAYERS.items():
        if name not in doc.layers:
            doc.layers.add(name, color=color, linetype=ltype, lineweight=lw)
    # ---- 字体：CAXA 国标工程字 CXGDT.ttf，中英文共用一套 ----
    # 已实测：CXGDT.ttf 的数字为等粗单线国标字形（1 带斜帽无底衬线、4 开口、2 底横平），
    # 中文为长仿宋，与用户参考图纸的尺寸数字、技术要求字形完全一致。
    # 底稿残留样式引用本机不存在的 isocp.shx 会弹「指定形文件」，故只保留两个样式。
    for ds in doc.dimstyles:
        try:
            ds.dxf.dimtxsty = "Standard"
        except Exception:
            pass
    for s in list(doc.styles):
        if s.dxf.name not in ("标准", "Standard"):
            try:
                doc.styles.remove(s.dxf.name)
            except Exception:
                pass
    for nm in ("标准", "Standard"):
        if nm in doc.styles:
            s = doc.styles.get(nm)
            s.dxf.font, s.dxf.width = "CXGDT.ttf", 0.85
        else:
            doc.styles.new(nm, dxfattribs={"font": "CXGDT.ttf", "width": 0.85})

    def line(p1, p2, layer=C):
        msp.add_line(p1, p2, dxfattribs={"layer": layer})

    def poly(pts, close=False, layer=C):
        msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})

    def text(t, p, h=3.0, layer=TXT, rot=0, style="标准"):
        return msp.add_text(t, dxfattribs={
            "layer": layer, "height": h, "rotation": rot,
            "style": style, "insert": p,
        })

    def solid(pts, layer=DIM):
        msp.add_solid(pts, dxfattribs={"layer": layer})

    def f_line(x1, y1, x2, y2, layer=FRM):
        line((X(x1, W), y1), (X(x2, W), y2), layer)

    def f_text(t, x, y, h=3.0, layer=FRM, style="标准"):
        text(t, (X(x, W), y), h, layer, style=style)

    def center_text(t, x1, x2, y1, y2, h=3.0, layer=FRM):
        """在方格 (x1,x2)×(y1,y2) 内水平+垂直居中。

        用 DXF 对齐码（halign=居中 / valign=正中 + 对齐点），让 CAXA 自己按真实字形
        度量去居中；不要用估算字宽去倒推插入点——CXGDT.ttf 只含 103 个字形，
        汉字实际由后备字体渲染，宽度随字形变化，估出来的值一定偏。
        """
        cx = (X(x1, W) + X(x2, W)) / 2.0
        cy = (y1 + y2) / 2.0
        e = text(t, (cx, cy), h, layer)
        e.set_placement((cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)
        return e

    # ================= 1. 公司图框 =================
    poly([(0, 0), (W, 0), (W, H), (0, H)], close=True, layer=FRM)
    # 左侧栏右边界只画到标题栏上沿（y=TH）：画到底会把标题栏左下角那些格子
    # （旧底图登记号 / 标记 / 更改单号 …）从中间劈开，「标记」二字正好压在这条线上。
    f_line(LW, TH, LW, H)                                   # 左侧栏右边界

    # 左栏顶部 4 格（距顶固定）
    for d in (7.4, 14.5, 22.0, 29.0):
        f_line(0, H - d, LW, H - d)
    # 会签格 + 下方连续空格（格数随幅面高度增加，底边位置保持一致）
    sign_top = H - 102.0
    n_cells = 13 + int((H - 297.0) / 7.3)
    f_line(0, sign_top, LW, sign_top)
    for i in range(1, n_cells + 1):
        f_line(0, sign_top - i * 7.3, LW, sign_top - i * 7.3)

    # 右上"张次"格
    f_line(192.0, H - 5.0, 192.0, H)
    f_line(192.0, H - 5.0, 210.0, H - 5.0)
    # 密级格（标题栏上方右侧）
    f_line(153.7, TH + 10.3, 210.0, TH + 10.3)
    f_line(174.0, TH, 174.0, TH + 10.3)
    f_line(189.7, TH, 189.7, TH + 10.3)

    # 标题栏横线（y 相对底边固定，x 终点随幅面拉伸）
    rows = ((58.0, LW, 210.0), (51.0, LW, 97.3), (43.4, LW, 210.0),
            (36.3, 0.0, 97.3), (28.9, 0.0, 97.3), (21.9, 0.0, 210.0),
            (14.5, 0.0, 153.7), (10.8, 153.7, 210.0), (7.4, 0.0, 153.7))
    for y, x1, x2 in rows:
        f_line(x1, y, x2, y)
    # 标题栏竖线
    for x, y1, y2 in ((18.0, 0, 43.4), (33.7, 0, 58), (61.3, 0, 28.9), (69.7, 0, 58),
                      (97.3, 0, 58), (105.3, 7.4, 14.5), (113.7, 7.4, 14.5),
                      (122.0, 7.4, 14.5), (130.0, 7.4, 21.9), (142.0, 7.4, 21.9),
                      (153.7, 0, 68.3)):
        f_line(x, y1, x, y2)

    # ---------- 图框文字（全部在所在格内居中）----------
    center_text("介质编号", 0.0, LW, H - 7.4, H, 3.0)
    center_text("软件环境", 0.0, LW, H - 14.5, H - 7.4, 3.0)
    center_text("CAXA 2025", 0.0, LW, H - 22.0, H - 14.5, 2.5)
    center_text("会签", 0.0, LW, sign_top - 7.3, sign_top, 3.0)
    center_text("张次 1", 192.0, 210.0, H - 5.0, H, 2.2)
    center_text("密级", 174.0, 189.7, TH, TH + 10.3, 2.5)

    # 标题栏主字段：按各自方格居中（公司名 / 零件名 / 材料 / 图号）
    center_text("示例科技有限公司", 153.7, 210.0, 43.4, 58.0, 3.0)
    center_text(PART["dwg_no"], 97.3, 153.7, 43.4, 58.0, 4.5)
    center_text(PART["material"], 97.3, 153.7, 21.9, 43.4, 4.0)
    if with_views:
        # 零件名字高 4.6：CJK 实际字宽约 1.46×字高，"探管固定工装-1" 按 5.0 会挤到
        # 56.3mm 格子里只剩 2mm 边距，降到 4.6 后左右各留约 4.5mm。
        center_text(PART["name"], 153.7, 210.0, 21.9, 43.4, 4.6)
        center_text("1:1", 153.7, 210.0, 0.0, 10.8, 2.5)
    else:
        center_text("（零件名称）", 153.7, 210.0, 21.9, 43.4, 5.0)
        center_text("（比例）", 153.7, 210.0, 0.0, 10.8, 2.5)
    center_text("共 1 页 第 1 页", 97.3, 153.7, 0.0, 7.4, 2.5)

    # 左下签字/更改区标签：每格一格一标签，全部居中
    # 第 6 项是该格的字高：`旧底图登记号` 6 个字按 2.3 高会撑到 19.5mm，超出 18mm 的格子，
    # 所以含 5 字以上的窄格要单独降到 1.9。
    for t, x1, x2, y1, y2, hh in (
            ("旧底图登记号", 0.0, 18.0, 28.9, 36.3, 1.9),
            ("标记",        18.0, 33.7, 28.9, 36.3, 2.3),
            ("更改单号",    33.7, 69.7, 28.9, 36.3, 2.3),
            ("签字、日期",  69.7, 97.3, 28.9, 36.3, 2.3),
            ("底图登记号",  0.0, 18.0, 21.9, 28.9, 1.9),
            ("校对",        18.0, 33.7, 21.9, 28.9, 2.3),
            ("标审",        69.7, 97.3, 21.9, 28.9, 2.3),
            ("设计",        18.0, 33.7, 14.5, 21.9, 2.3),
            ("编制",        69.7, 97.3, 14.5, 21.9, 2.3),
            ("阶段标记",    97.3, 130.0, 14.5, 21.9, 2.3),
            ("重量",       130.0, 142.0, 14.5, 21.9, 2.3),
            ("比例",       142.0, 153.7, 14.5, 21.9, 2.3),
            ("审核",        18.0, 33.7, 7.4, 14.5, 2.3),
            ("工艺",        18.0, 33.7, 0.0, 7.4, 2.3),
            ("批准",        69.7, 97.3, 0.0, 7.4, 2.3)):
        center_text(t, x1, x2, y1, y2, hh)

    if not with_views:
        doc.saveas(path)
        patch_limits(path, W, H)      # ezdxf 落盘时会丢掉 LIMMAX/PLIMMAX 的修改
        return len(msp)

    # ================= 2. 三视图（1:1，第一角投影） =================
    # 几何全部取自 PART：L 长 × Wd 宽 × T 厚。梯形槽沿宽度方向贯通，两斜壁 45°，
    # 槽深 depth = 槽口半宽 − 槽底半宽（由 45° 决定，与厚度无关），
    # 所以厚度从 40 改到 30 只减少槽底到底面的余量，槽形本身不变。
    L, Wd, T = PART["length"], PART["width"], PART["thick"]
    a, b = PART["mouth_half"], PART["bottom_half"]
    depth = a - b                      # 20.5，45° 斜壁的必然结果
    zb = T - depth                     # 槽底高度（厚度 30 → 9.5；原 40 → 19.5）
    r = PART["hole_d"] / 2.0
    hx = PART["hole_offset"]

    if paper == "A4":
        # Y0 随厚度自适应：主视图顶上还要放 59.9/120.0 两道尺寸（共 30mm），
        # 厚件（如 110）必须下移，否则尺寸会顶出图框上边。258 = 297 - 30 - 9 余量。
        X0, nx = 40.0, 39.0
        Y0 = min(197.0, 258.0 - T)
    else:
        X0, Y0, nx = 80.0, min(240.0, 348.0 - T), 30.0
    GAPX, GAPY = 14.0, 10.0

    def fx(x):
        return X0 + x + L / 2.0

    def fz(z):
        return Y0 + z

    top_y0 = Y0 - GAPY - Wd
    top_y1 = top_y0 + Wd
    left_x0 = X0 + L + GAPX
    # 技术要求的纵位置随俯视图下移自适应：必须落在 100.0 孔距尺寸线之下、
    # 标题栏上沿（58）之上。厚件时俯视图整体下移，101.6 的旧位置会压到尺寸线。
    ny = min(101.6 if paper == "A4" else 128.0, top_y0 - 25.0)

    # ---- 主视图：长 × 厚，上方开梯形槽 ----
    poly([(fx(-L / 2), fz(0)), (fx(L / 2), fz(0)), (fx(L / 2), fz(T)),
          (fx(a), fz(T)), (fx(b), fz(zb)), (fx(-b), fz(zb)),
          (fx(-a), fz(T)), (fx(-L / 2), fz(T))], close=True, layer=C)
    for c in (-hx, hx):
        for d in (-r, r):
            line((fx(c + d), fz(0)), (fx(c + d), fz(T)), HID)
        line((fx(c), fz(0) - 5), (fx(c), fz(T) + 5), CL)
    line((fx(0), fz(0) - 5), (fx(0), fz(T) + 5), CL)

    # ---- 俯视图：长 × 宽（梯形槽贯通方向） ----
    poly([(fx(-L / 2), top_y0), (fx(L / 2), top_y0), (fx(L / 2), top_y1),
          (fx(-L / 2), top_y1)], close=True, layer=C)
    for x in (-a, a, -b, b):
        line((fx(x), top_y0), (fx(x), top_y1), C)
    for c in (-hx, hx):
        msp.add_circle((fx(c), (top_y0 + top_y1) / 2), r, dxfattribs={"layer": C})
    line((fx(-hx) - 6, (top_y0 + top_y1) / 2), (fx(hx) + 6, (top_y0 + top_y1) / 2), CL)
    for c in (-hx, hx, 0):
        line((fx(c), top_y0 - 3), (fx(c), top_y1 + 3), CL)

    # ---- 左视图：宽 × 厚（槽底可见为虚线） ----
    poly([(left_x0, Y0), (left_x0 + Wd, Y0), (left_x0 + Wd, Y0 + T),
          (left_x0, Y0 + T)], close=True, layer=C)
    line((left_x0, fz(zb)), (left_x0 + Wd, fz(zb)), HID)
    for d in (-r, r):
        line((left_x0 + Wd / 2 + d, Y0), (left_x0 + Wd / 2 + d, Y0 + T), HID)
    line((left_x0 + Wd / 2, Y0 - 5), (left_x0 + Wd / 2, Y0 + T + 5), CL)

    # ================= 3. 尺寸标注（一律一位小数） =================
    def arrow_h(x, y, d):
        solid([(x, y), (x + d * ARROW_L, y + ARROW_W), (x + d * ARROW_L, y - ARROW_W)])

    def arrow_v(x, y, d):
        solid([(x, y), (x + ARROW_W, y + d * ARROW_L), (x - ARROW_W, y + d * ARROW_L)])

    def dim_text_center(t, p, h=H_DIM, layer=DIM, rot=0):
        """尺寸数字按对齐码居中到 p（避免手工估字宽，长串也不偏）。"""
        e = text(t, p, h, layer, rot)
        e.set_placement(p, align=TextEntityAlignment.MIDDLE_CENTER)
        return e

    def dim_h(x1, x2, y_obj, y_dim, t):
        s = 1 if y_dim > y_obj else -1
        for x in (x1, x2):
            line((x, y_obj + s * EXT_GAP), (x, y_dim + s * EXT_OVER), DIM)
        line((x1, y_dim), (x2, y_dim), DIM)
        arrow_h(x1, y_dim, 1)
        arrow_h(x2, y_dim, -1)
        dim_text_center(t, ((x1 + x2) / 2, y_dim + 1.6))

    def dim_v(y1, y2, x_obj, x_dim, t, tcenter=None):
        s = 1 if x_dim > x_obj else -1
        for y in (y1, y2):
            line((x_obj + s * EXT_GAP, y), (x_dim + s * EXT_OVER, y), DIM)
        line((x_dim, y1), (x_dim, y2), DIM)
        arrow_v(x_dim, y1, 1)
        arrow_v(x_dim, y2, -1)
        cy = tcenter if tcenter is not None else (y1 + y2) / 2
        # 旋转 90° 的文字，其"高度"方向占横向：中心要再左移半个字高，
        # 否则字会被尺寸线从中间劈开（MIDDLE_CENTER 是绕文字包围盒中心对齐的）。
        dim_text_center(t, (x_dim - 1.2 - H_DIM / 2.0, cy), rot=90)

    # 主视图上方：小尺寸在内、大尺寸在外
    dim_h(fx(-a), fx(a), fz(T), fz(T) + 18.0, fmt(2 * a))       # 59.9
    dim_h(fx(-L / 2), fx(L / 2), fz(T), fz(T) + 30.0, fmt(L))   # 120.0
    # 左侧：所有尺寸线与数字都要落在图框内框线（左栏右边界 LW=25.7）以内，
    # 故尺寸线距零件仅 6.5mm。
    dim_v(Y0, fz(T), X0, X0 - 6.5, fmt(T))                      # 30.0（厚度）
    dim_v(top_y0, top_y1, X0, X0 - 6.5, fmt(Wd))                # 40.0（宽度）
    # 槽深 20.5：放在主视图与左视图之间的空档（视图间距 14mm，够放旋转数字）
    dim_v(fz(zb), fz(T), fx(L / 2), fx(L / 2) + 6.0, fmt(depth))
    # 俯视图下方：槽底宽、孔距
    dim_h(fx(-b), fx(b), top_y0, top_y0 - 10.0, fmt(2 * b))     # 18.9
    dim_h(fx(-hx), fx(hx), top_y0, top_y0 - 22.0, fmt(2 * hx))  # 100.0
    # 孔径引线（绝对位置，保持与旧版一致，避免贴到右图框线）
    line((fx(hx) + r * 0.707, (top_y0 + top_y1) / 2 + r * 0.707),
         (X0 + 135.0, top_y0 - 17.0), DIM)
    line((X0 + 135.0, top_y0 - 17.0), (X0 + 144.0, top_y0 - 17.0), DIM)
    dim_text_center("2-φ%s" % fmt(PART["hole_d"]), (X0 + 150.5, top_y0 - 17.0), 2.8)
    dim_text_center("通孔", (X0 + 163.0, top_y0 - 17.0), 2.8)

    # ---- 45° 角度标注：以槽底右角点为顶点，用竖直线作基准 ----
    # 用户要求角度标记必须有水平/竖直线条作基准，不能只拉一条引线写 45°。
    # 顶点取槽底右角 (b, zb)：竖直线向上穿过槽腔（空白区，不压轮廓），
    # 圆弧从竖直方向（90°）扫到斜壁方向（45°），弧端正好落在斜壁上。
    ang_r, ang_txt_r = 15.0, 18.6
    ang_arrow_l, ang_arrow_w = 2.6, 0.8
    vx, vy = fx(b), fz(zb)
    line((vx, vy), (vx, vy + ang_r + 6.0), DIM)                # 竖直基准线
    seg = 24
    pts = [(vx + ang_r * math.cos(math.radians(45 + i * 45.0 / seg)),
            vy + ang_r * math.sin(math.radians(45 + i * 45.0 / seg)))
           for i in range(seg + 1)]
    poly(pts, layer=DIM)                                       # 角度弧

    def arrow_ang(ang_deg, d):
        """弧端箭头：尖端落在弧上，沿切线指向弧内。"""
        ang = math.radians(ang_deg)
        ax, ay = math.cos(ang), math.sin(ang)
        tx, ty = -ay * d, ax * d
        tip = (vx + ang_r * ax, vy + ang_r * ay)
        base = (tip[0] + tx * ang_arrow_l, tip[1] + ty * ang_arrow_l)
        solid([tip, (base[0] - ty * ang_arrow_w, base[1] + tx * ang_arrow_w),
               (base[0] + ty * ang_arrow_w, base[1] - tx * ang_arrow_w)])

    arrow_ang(45.0, +1)                                       # 斜壁一端，指向弧内(角度增大)
    arrow_ang(90.0, -1)                                       # 基准线一端，指向弧内(角度减小)
    tx_ = vx + ang_txt_r * math.cos(math.radians(67.5))
    ty_ = vy + ang_txt_r * math.sin(math.radians(67.5))
    dim_text_center("45.0°", (tx_, ty_), 3.0)

    # ================= 4. 技术要求 =================
    notes = [
        "技术要求：",
        "1. 未注尺寸公差按 GB/T1804-m，未注形位公差按 GB/T1184-H；",
        "2. 锐边倒钝，去净毛刺；",
        "3. 未注表面粗糙度 Ra3.2；",
        "4. 梯形槽斜壁 45°，两件配对使用，贴合面留装配间隙。",
    ]
    for i, t in enumerate(notes):
        text(t, (nx, ny - i * 5.4), 3.2 if i == 0 else 2.8, TXT)

    doc.saveas(path)
    patch_limits(path, W, H)          # ezdxf 落盘时会丢掉 LIMMAX/PLIMMAX 的修改
    return len(msp)


# 只出 A4：用户 2026-11-13 明确「A3 不要了，以后都是 A4」。
# build() 仍保留 A3 分支，需要时把 ("A3", ...) 加回即可。
# 2026-11-16：厚度 30、名称 探管固定工装-1、材料 铝合金7075 —— 完整图纸换新文件名，
# 空白模板内容与 11-13 版一致，沿用原名直接覆盖。
jobs = [
    ("A4", True,  "%s-A4竖放-完整图纸-20261116.dxf" % PART["name"]),
    ("A4", False, "公司图框-A4竖放-空白模板-20261113.dxf"),
]
for paper, with_views, name in jobs:
    work = os.path.join(OUT, name)
    n = build(paper, with_views, work)
    dest = os.path.join(DEST_DIR, name)
    try:
        shutil.copyfile(work, dest)
        copied = "OK"
    except PermissionError:
        copied = "LOCKED by CAXA (work copy is fine)"
    d = ezdxf.readfile(work)
    xs, ys = [], []
    for e in d.modelspace():
        if e.dxftype() == "LINE":
            xs += [e.dxf.start.x, e.dxf.end.x]
            ys += [e.dxf.start.y, e.dxf.end.y]
        elif e.dxftype() == "LWPOLYLINE":
            xs += [p[0] for p in e.vertices()]
            ys += [p[1] for p in e.vertices()]
        elif e.dxftype() == "TEXT":
            q = e.dxf.insert
            xs.append(q.x)
            ys.append(q.y)
    W, H = (210, 297) if paper == "A4" else (297, 420)
    out_of_frame = sum(1 for x, y in zip(xs, ys) if x < -0.1 or x > W + 0.1 or y < -0.1 or y > H + 0.1)
    print("%-2s %-8s entities=%3d  X %.1f..%.1f / %d  Y %.1f..%.1f / %d  out=%d  %s"
          % (paper, "完整" if with_views else "空白", n,
             min(xs), max(xs), W, min(ys), max(ys), H, out_of_frame, name))
    print("      bytes=%d  copy=%s  -> %s" % (os.path.getsize(work), copied, dest))
