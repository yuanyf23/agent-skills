"""
生成 D48 圆柱夹持工装（两半对合式）的 STEP 文件。
一次输出两套做对照: GAP=0 (两半贴合) 与 GAP=4 (两半留 4 mm 间隙, 推荐)。

坐标系 / 单件（下半块）:
    X: -60 .. 60   (长度 120, 槽与孔关于 X=0 对称)
    Y: -20 .. 20   (宽度 40, 圆柱轴线沿 Y)
    Z:  0 .. 40    (高度 40, 下工装顶面 Z=40)

夹持原理:
    两件完全相同的工装, 一件绕分界面上的 X 轴翻转 180 度后上下叠放。
        下工装顶面 Z = 40, 上工装底面 Z = 40 + GAP
        圆柱中心 Z = 40 + GAP/2
    GAP=4 时两半不接触: 槽口按此间隙反推收小, 45 deg 斜壁恰好与圆柱相切,
    贴合面(|X| > a)仍留 4 mm 缝, 螺栓预紧力全部作用在圆柱上, 不会出现
    "两半先贴合、圆柱反而夹不紧"的过约束。GAP=0 则是贴合时恰好相切,
    无夹紧余量, 仅供对照。
    槽底留避空, 保证四点(线)接触定心。
    两端 X=+-50 处各一个 phi9 竖直通孔(孔距 100), 用 M8 螺栓夹紧。

尺寸推导 (45 deg 斜壁, 圆心到下斜壁距离 = (a + GAP/2)/sqrt(2) = R):
    a = R*sqrt(2) - GAP/2
    d = 28 (槽深), b = a - d  (斜壁 45 deg: a - b = d)
    圆柱最低点 Z = 40+GAP/2-24, 槽底 Z = 12 -> 避空 = d + GAP/2 - R
"""
import math
import os
import cadquery as cq

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

L, W, H = 120.0, 40.0, 40.0
R = 24.0                       # 圆柱直径 48
d = 28.0                       # 槽深
HOLE_R = 4.5                   # M8 间隙孔 phi9
HOLE_X = 50.0                  # 孔中心 X = +-50 -> 孔距 100


def build(gap, suffix):
    a = R * math.sqrt(2.0) - gap / 2.0   # 槽口半宽
    b = a - d                             # 槽底半宽

    base = cq.Workplane("XY").box(L, W, H, centered=(True, True, False))

    # 梯形槽: XZ 截面等腰梯形, 沿 Y 双向拉伸切穿
    groove = (
        cq.Workplane("XZ")
        .polyline([(-a, H), (a, H), (b, H - d), (-b, H - d)])
        .close()
        .extrude(W, both=True)
    )

    # 两个竖直通孔
    holes = (
        cq.Workplane("XY")
        .pushPoints([(-HOLE_X, 0.0), (HOLE_X, 0.0)])
        .circle(HOLE_R)
        .extrude(H, both=True)
    )

    jaw = base.cut(groove).cut(holes)

    # 注意: rotate 的两个参数都是轴上的点, 第二个不是方向向量
    upper = jaw.rotate((0, 0, H), (1, 0, H), 180).translate((0, 0, gap))
    cylinder = cq.Solid.makeCylinder(
        R, 80.0, cq.Vector(0, -40.0, H + gap / 2.0), cq.Vector(0, 1, 0)
    )
    assy = cq.Compound.makeCompound([jaw.val(), upper.val(), cylinder])

    single = os.path.join(OUT_DIR, "clamp_jaw_120x40x40_D48%s.step" % suffix)
    assembly = os.path.join(OUT_DIR, "assembly_two_jaws_clamp_D48%s.step" % suffix)
    cq.exporters.export(jaw, single, exportType="STEP")
    cq.exporters.export(assy, assembly, exportType="STEP")

    # --- 校验 ---
    vol_expected = L * W * H - (a + b) * d * W - 2 * math.pi * HOLE_R**2 * H
    gap_real = upper.val().BoundingBox().zmin - jaw.val().BoundingBox().zmax
    int_lower = jaw.val().intersect(cylinder).Volume()
    int_upper = upper.val().intersect(cylinder).Volume()
    int_jaws = jaw.val().intersect(upper.val()).Volume()

    print("=== GAP = %.1f mm  %s ===" % (gap, suffix or "(贴合版)"))
    print("  files           : %s | %s" % (
        os.path.basename(single), os.path.basename(assembly)))
    print("  solids          : jaw %d, assembly %d" % (
        len(jaw.solids().vals()), len(assy.Solids())))
    print("  volume          : %.3f / theory %.3f mm^3" % (
        jaw.val().Volume(), vol_expected))
    print("  bbox jaw        : %.1f x %.1f x %.1f" % (
        jaw.val().BoundingBox().xlen, jaw.val().BoundingBox().ylen,
        jaw.val().BoundingBox().zlen))
    print("  GAP real        : %.2f mm (design %.2f)" % (gap_real, gap))
    print("  groove          : mouth %.4f, bottom %.4f, depth %.1f, 45 deg" % (
        2 * a, 2 * b, d))
    print("  bottom clearance: %.2f mm" % (d + gap / 2 - R))
    print("  tangent         : %.6f mm (R = %.1f)" % (
        (a + gap / 2) / math.sqrt(2), R))
    print("  interference    : cyl/lower %.6f, cyl/upper %.6f, jaw/jaw %.6f mm^3"
          % (int_lower, int_upper, int_jaws))
    assert abs(jaw.val().Volume() - vol_expected) < 0.01
    assert abs(gap_real - gap) < 0.01
    assert max(int_lower, int_upper, int_jaws) < 0.01, "存在实体干涉!"
    return single, assembly


build(0.0, "")
build(4.0, "_gap4")
print("\n两版均无干涉, 校验通过。")
