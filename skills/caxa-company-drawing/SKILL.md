---
name: caxa-company-drawing
description: 按企业自定制式生成 CAXA 电子图板工程图（DXF → 原生 exb）：A4 竖放公司图框/标题栏（含会签栏、密级格、技术要求块）、三视图 + 国标尺寸标注，字体为 CAXA 自带 CXGDT 国标长仿宋，标题栏文字逐格居中，尺寸一位小数，角度以竖直基准线标注。当用户提到 CAXA/电子图板/exb、公司图框模板、标题栏、三视图加标注、国标工程字，或要求"按上次那种风格再出一张图"时使用。
---

# CAXA 公司制式工程图生成

流水线：**参数化画 DXF（全可编辑图元）→ 转 CAXA 原生 `.exb` → 抓窗口量像素/目检 → 交付**。
**换零件只改 `PART` 参数与视图/标注段落，图框、标题栏、字体、排版一律照本文件执行。**

## 零、环境前提（踩过的坑，先看这一条）

- **必须用装了 `ezdxf` 的那个解释器**：系统自带的 `python` 里往往没有 ezdxf，
  请先 `pip install ezdxf`，并确认 `python -c "import ezdxf; print(ezdxf.__version__)"` 能打印版本号。
  实测可用组合：CPython 3.12 + ezdxf 1.4.x。下面所有命令都用 `PY` 代替该解释器。
- exb 转换需本机装 **CAXA CAD 2025**（`D:\Program Files\CAXA\CAXA CAD\2025\Bin\CDRAFT_M.exe`）。
- 所有脚本都要**在脚本所在目录下运行**（它们 `import win_grab / caxa_saveas` 等同级模块）。

## 一、硬性要求（多轮确认后定版，不得擅自更改）

- **幅面只做 A4 竖放 210×297、比例 1:1。A3 已明确废弃**，任何时候都不要再生成 A3 文件。
- **字体必须是 `CXGDT.ttf`**（`D:\Program Files\CAXA\CAXA CAD\2025\Font\CXGDT.ttf`）：
  样式名 `标准` 与 `Standard`，宽度系数 0.85，中英文共用同一套样式。
  禁用 Times / 仿宋 / `isocp.shx`（数字字形不对，引用缺失形文件还会弹「指定形文件」）。
- **编码必须 GBK / `ANSI_936`**：`ezdxf.new()` 默认 cp1252 会让中文全变方块，
  必须以 `assets/caxa_gbk_base.dxf` 为底稿重建（清空图元，保留图层/样式/编码）。
- **交付物是原生 `.exb`**（OLE 复合文档，文件头 `d0cf11e0a1b11ae1`），不是 DXF 改后缀；同时保留同名 `.dxf` 作可编辑源。
- **图框里所有文字都必须在各自格子内水平+垂直居中**。
  **做法只有一个：写 DXF 对齐码（`halign=1`、`valign=2` + 对齐点），让 CAXA 按真实字形自己居中。**
  **绝不要"估算字宽倒推插入点"**——早期按 汉字 1.12×字高 / ASCII 0.51×字高 估宽，
  实测偏 3~5mm，公司名直接被顶出格子；原因是 `CXGDT.ttf` 只有 103 个字形，汉字由后备字体渲染。
- **尺寸标注统一保留一位小数**（`fmt()`：`120.0`、`59.9`、`18.9`、`20.5`、`2-φ9.0`、`45.0°`）。
- **角度标注必须以水平或竖直线为基准**，画成"基准线 + 圆弧 + 两端箭头 + 角度数字"，
  不能只拉一条引线写 `45°`。当前做法：以槽底右角点为顶点，向槽腔内画竖直基准线，
  圆弧从 90° 扫到斜壁的 45°（弧端正好落在斜壁上），半径 15、箭头 2.6×0.8。
- **所有标注必须落在图框最内层线条以内**：左侧不越过约 28mm（装订栏右边界 25.7）；
  小尺寸在内、大尺寸在外；不压标题栏、不压视图轮廓、不压相邻视图。
- **窄格长标签单独降字高**：`旧底图登记号`（6 字）在 18mm 格里用 1.9 高（2.3 会溢到 19.5mm）。
  CJK 实测字宽约 **1.46×字高**，据此估算：56.3mm 的零件名格放 7 个字时字高取 4.6 才留得住边距。
- **会签栏右边线只画到标题栏上沿（y=58）**：画到底会把标题栏左下角格子从中间劈开，`标记` 二字正好压线。
- **视图间距 14mm**（`GAPX=14`）：留 8mm 时旋转 90° 的尺寸数字会被尺寸线劈开。
- **交付目录**：`<OUTPUT_DIR>\`，命名
  `公司图框-A4竖放-空白模板-<日期>.exb`、`<零件名>-A4竖放-完整图纸-<日期>.exb`；
  不留 `.bak`、`_tmp.exb`。

## 二、零件参数（改这里就能换零件）

`make_company_templates.py` 顶部的 `PART` 字典是唯一数据源，视图与标注全部由它推导：

```python
PART = {
    "name":     "探管固定工装-1",   # 标题栏零件名
    "dwg_no":   "CLAMP-D48",       # 标题栏图号
    "material": "铝合金7075",       # 标题栏材料
    "length":   120.0,             # 长度（主视图横向）
    "width":    30.0,              # 宽度（梯形槽贯通方向，俯视图竖向）
    "thick":    30.0,              # 厚度（主视图竖向）
    "mouth_half":  29.941,         # 梯形槽槽口半宽（槽口 59.88）
    "bottom_half":  9.441,         # 梯形槽槽底半宽（槽底 18.88）
    "hole_d":       9.0,           # 通孔 2-φ9
    "hole_offset": 50.0,           # 孔距一半（孔距 100）
}
```

派生量：`depth = mouth_half - bottom_half = 20.5`（45° 斜壁的必然结果，**槽深不随厚度变**）、
`zb = thick - depth`（槽底高度：厚 30 → 9.5，厚 40 → 19.5）。

当前定版零件：**探管固定工装-1，120×30×30，材料铝合金7075**，图号沿用 `CLAMP-D48`。
（历史版本 `φ48圆柱夹块 120×40×40` 的图纸仍在交付目录，未删除。）

## 三、执行步骤（照抄即可）

```bash
PY="python"
SK="<SKILL_DIR>"
WORK="D:/workbuddy1/2026-11-13-16-24-13"                  # 中间文件
DELIVER="<OUTPUT_DIR>"          # 交付目录
cd "$SK/scripts"

# 1) 生成 DXF（完整图纸 + 空白模板）
CAXA_OUT="$WORK" CAXA_DEST="$DELIVER" "$PY" make_company_templates.py

# 2) PNG 预览自查版式（PIL 近似仿宋，只看位置不看字形）
CAXA_OUT="$WORK" "$PY" render_preview.py

# 3) DXF → 原生 exb（自动起停 CAXA、Ctrl+Shift+S、校验 OLE 头、原子改名）
#    只转某一个文件就带上文件名：exbify.py "<文件名>.dxf"
CAXA_DEST="$DELIVER" "$PY" exbify.py
```

**出图到第 3 步就结束。** 用户 2026-11-16 明确：不需要截图目检，`out=0` + `ole=True` + 无 `_tmp.exb` 即可交付。
`check_drawing.py` / `verify_drawing.py` / `zoom_grab.py` 只在用户要求复核、或改版式后自己怀疑排版时用。

### 判定通过的标准

1. 步骤 1 每份都打印 `out=0`（图元全在 0..210 × 0..297 内）；实体数随内容变，`out=0` 才是硬指标。
2. 步骤 3 打印 `ole=True` + `-> written:`，且目录里不残留 `_tmp.exb`。
3. 交付目录里 `.exb` 与同名 `.dxf` 成对存在。

### 需要复核"是否居中"时（可选，不要靠眼看）

`check_drawing.py` 已封装，原理与注意点：

1. `PrintWindow(PW_RENDERFULLCONTENT)` 抓整窗位图（不抢焦点）。
2. **先找图框左右边**：绘图区里最长的竖线（阈值取 `0.85×该方向最长线的长度`，不要用"占画布百分比"）。
3. **再以其宽度为基准找上下边**：横线长度 ≈ 图框宽度。⚠️ 图框顶部可能被功能区挡住，
   此时只有底边可靠，顶部用 `B - 297×ppm` 反推。
4. 用 mm 坐标换算像素范围，内缩 1.6mm 避开框线，量左右留白求偏心。
5. 缩放（滚轮）必须**先点一下画布**再滚，否则窗口没焦点、滚轮无效；
   放大后图框上下边会出画面，所以默认不缩放，靠放大裁图看字形。

## 四、脚本与资源

| 文件 | 作用 |
|---|---|
| `scripts/make_company_templates.py` | **核心**：`PART` 参数化生成图框+标题栏+三视图+标注（含角度标注） |
| `scripts/patch_limits.py` | 字节级改写 `$LIMMAX/$PLIMMAX`（ezdxf 落盘会丢弃这两个头变量） |
| `scripts/render_preview.py` | PIL 光栅化 DXF 出预览 PNG（支持 halign/valign；默认渲染 OUT 下全部 dxf） |
| `scripts/exbify.py` | DXF→exb：关旧实例→打开→另存→**关 CAXA 释放句柄**→校验 OLE→`os.replace` 改名 |
| `scripts/caxa_saveas.py` | CAXA「另存文件」对话框：AttachThreadInput 抢前台 + **先点画布**再发快捷键；文件名框填**绝对路径** |
| `scripts/check_drawing.py` | **验收**：开图→定位图框→量居中→裁标题栏/主视图 |
| `scripts/verify_drawing.py` | 开图→整窗截图→关图（粗略目检） |
| `scripts/zoom_grab.py` | 移到指定点滚轮缩放后截图 |
| `scripts/caxa_cmd.py` | 把命令真敲进 CAXA 命令行（含回车），先点画布抢焦点 |
| `scripts/win_grab.py` / `scripts/list_wins.py` | PrintWindow 抓窗口 / 枚举窗口 |
| `scripts/make_clamp_step.py` | cadquery 参数化建夹块 STEP（改间隙时用） |
| `assets/caxa_gbk_base.dxf` | GBK 底稿，**不可替换**，中文正确显示的前提 |
| `references/drawing-spec.md` | 图框/标题栏逐格坐标表、标注坐标、技术要求原文 |
| `references/caxa-pitfalls.md` | 已踩的坑与修法（编码、字体、OLE、进程、GUI 自动化） |

## 五、改需求时的入口

- **换零件/换尺寸** → 只改 `PART`；若外形不是"长方体+梯形槽"，再改 `build()` 的三视图与标注段落。
- **改零件名/材料/图号** → 只改 `PART` 的 `name`/`material`/`dwg_no`，字高按 1.46×字高的字宽规律复核是否出格。
- 调图框版式 → 改 `rows`（标题栏横线）、竖线元组、`center_text` 的格子坐标；改完跑预览。
- 格子太挤 → 给该格单独传 `h`（见左下标签循环里 `旧底图登记号` 用 1.9、零件名用 4.6）。
- 再加 A3 → `build()` 的 A3 分支仍在，`jobs` 里加回 `("A3", ...)`；当前明确不要，必须先问用户。
