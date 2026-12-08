# 02 · 参数化建模与工程制图

覆盖三个 skill：**`cad`**（3D 参数化建模与导出）、**`engineering-drawing`**（2D 工程图 PDF）、**`dxf`**（2D 切割用 DXF）。

## 0. 三者边界（先分清归属）

| skill | 一句话定位 | 唯一/主要产物 | 什么时候用 | 什么时候**不**用 |
|---|---|---|---|---|
| `cad` | 创建/编辑参数化 CAD 模型、组织 CAD 项目、导出 STEP/STL/3MF/GLB、解析 prompt 引用、测量几何、在查看器里审查 | `STEP/<stem>.step`（+ STL/3MF/GLB） | 任何 3D 实体零件、装配、机构 | 只要一张 2D 图 → 用 `engineering-drawing` / `dxf` |
| `engineering-drawing` | 把零件投影成**一张 PDF** 工程图（正交视图 + 隐藏线 + 中心标记 + 真实尺寸 + 孔标注 + 标题栏，ISO 图纸） | **只有 PDF** | 需要给人看/送厂的技术图纸 | 需要 DXF 或 3D 模型 |
| `dxf` | 从 build123d 源生成/再生/校验 **2D DXF**（激光/等离子/水刀/CNC 切割布局、垫片、面板、展开图） | `DXF/<stem>.dxf` | 平板切割、钣金展开 | 3D 零件本体归 `cad`；PDF 图归 `engineering-drawing` |

一句话判据：**要体积 → `cad`；要一张纸 → `engineering-drawing`；要一条切割轮廓 → `dxf`。**

---

## 1. `cad`：参数化建模

### 1.1 六阶段工作流

| 阶段 | 做什么 | 关键点 |
|---|---|---|
| ① 读需求 | `cad-brief`：从文字/图片/图纸提取尺寸与假设 | **无强制模板**，但要显式列出假设 |
| ② 写/改模型脚本 | 一个 `@step` 等装饰函数即一个模型；普通工厂函数放 `lib/` | 脚本即"源码"，产物由它生成 |
| ③ 构建 | `python <model>.py` | **没有生成 CLI**：`__main__` 被调用即构建 |
| ④ 校验 | 用 Python 脚本 `read_scene` / `read_step` 测量几何 | 见 1.7 判定标准 |
| ⑤ 快照自审 | `cadgen step snapshot ...` 出 PNG | 每个新建/可见变更的零件至少 1 张 |
| ⑥ 展示 | `cad_show` 或 `cadgen viewer` | 渲染路径**不读源码、不重建** |

### 1.2 模型脚本契约（硬规则）

- **一个入口文件 = 一个无参装饰模型**；脚本文件名（stem）就是输出名 stem：`src/chassis/frame.py` → `STEP/chassis/frame.step`。
- **装饰器只声明，不执行**：`@step` / `@stl` / `@threemf` / `@glb` 是声明，构建发生在 `__main__`。
- **模型脚本模块顶层必须 kernel-free**：顶层不得触发 OCP/build123d 内核调用（否则导入即建几何）。
- 注解用 `from __future__ import annotations`。
- 导入 build123d 必须走惰性 re-export：`from cadgen import build123d as bd`，**不要裸 `import build123d`**。
- 依赖追踪三律：**models by result（模型按结果追踪）、constants by value（常量按值）、functions by reach（函数按可达）**。
- 运行根即整构建：`python src/assembly.py` 会把所有 stale 子件一并建出来；**改了子件必须重跑父件**。

### 1.3 build123d / OCP 用法约束

| 项 | 要求 |
|---|---|
| cadgen 版本 | **`cadgen==0.7.11`**（skill 的 `requirements.txt` 钉死；`cadgen[snapshot]==0.7.11`） |
| build123d | **`>=0.11.1,<0.12`**（上限是刻意的，见 01 篇铁律） |
| OCP | **`cadquery-ocp-novtk>=7.9,<8`**（不带 VTK） |
| Python | **`>=3.11`**（分类器 3.11 / 3.12） |
| 放置几何 | 用 `.moved()` 或 `Location * shape`（**保留共享几何**） |
| **禁止** | **`.located()` 用于放置子模型**——它会深拷贝并丢掉 child link |
| 颜色 | `cadgen.srgb("#RRGGBB", opacity)`；**原生 Color 是线性 RGB**；颜色设在**叶节点** |

**已知坑（写代码时直接规避）**
- build123d 0.11.1 的 `moved` compound 调用 `intersect()` 时可能遍历**未移动**的 `.children`。
- build123d 0.10 / OCP 7.9 下，密集周期样条在 taper、向内偏置、共面融合时失败。
- `Shape.is_valid` 在 **0.11.1 是属性**，在 **0.10 是方法**——按版本写。

### 1.4 产物格式与容差（数字必须逐字对）

| 格式 | 语义 | 声明方式 | 备注 |
|---|---|---|---|
| **STEP** | 默认产物，`<stem>.step` | `@step` | **只有 STEP 编译拓扑/选择/测量** |
| **STL** | 三角网格 | `@stl`（叠加） | 可无 `@step`（mesh-only 模型仍完整） |
| **3MF** | 三角网格 | `@threemf`（叠加） | 同上 |
| **GLB** | glTF 2.0 二进制，**Y-up**，每个不同零件/面颜色一个材质 | `@glb`（叠加） | **唯一能承载动画的 mesh** |

- 单位默认 **mm**，坐标 **XY 平面 / +Z 向上**。
- `--mesh-tolerance` 默认 **1.5e-3**，是**相对各组件包围盒对角线**的比例（**不是绝对 mm**），上限 **0.05**。
- `--mesh-angular-tolerance` 默认 **0.35 弧度**。
- 换算：绝对弦差 X mm ÷ 对角线 D mm = 传值。例：200 mm 的件上要 0.1 mm → 传 `5e-4`。
- 覆盖优先级：**flag > declaration > `@step` > default**。
- GLB 动画：`fps` 默认 **30**（范围 1..120），`fps × seconds` 上限 **7200**；`deformTolerance` 默认 **1.0**（0.01..10）；morph 内存上限 **512 MiB**。

### 1.5 装配、运动学与干涉

- 运动学：`--kinematics '{"curl":60}'`（或 `--kinematics <preset-name>`）在快照/构建时驱动关节。
- 干涉：`overlap_volume(a, b)` 返回 mm³，**接触 = 0**；示例阈值 `max_overlap_mm3 = 0.01`（阈值由设计自己定）。
- 间隙：`closest_points(a, b).distance`。
- 质量/惯量：`mass_properties([(solid, density_kg_per_mm3)])`；常用密度 **铝 2.70e-6**、**钢 7.85e-6** kg/mm³。

### 1.6 校验与修复循环（判定标准）

- 通过阶梯：`shape.is_valid`（BRepCheck）→ `is_sound(shape)`（BRepAlgoAPI_Check，布尔操作数门槛，**昂贵**）。
- 附加检查：`topology_errors`、`boundary_edges`、`self_intersections`（**昂贵**）。
- **逐实体检查带符号体积**——聚合体积会抵消负体积，别用总量判断。
- 修复循环：定位失败命令/几何 → 改源 → 重跑失败项及受影响检查；**必须保留指定特征尺寸**，偏离要在报告里披露。
- 纪律：**失败的计算 ≠ 通过**；**没测过的关系没有结论**。
- **无 inspect CLI**：`cadgen step inspect` 已移除。
- 迁移：`cadgen doctor <skill-dir>`；边车 schema 不匹配时用 `python <model>.py` 或 `cadgen step build` 重建，**禁止手改 `schemaVersion`**。

### 1.7 快照审查（snapshot）

- 策略：每个**新建**或**可见变更**的零件至少出 **1 张 PNG** 自审。
- 允许跳过的仅 4 种：纯格式转换、不改可见几何、纯测量、生成失败且无有效产物。
- 参数：`sizeProfile` 默认 **diagnostic 1600×1200**；`--width/--height` 范围 **1..8192**；padding **0..0.15**；renderScale **1..3**。
- 可选模式：`--display render|display.json`、`--camera <name>`、`--mode section --section XZ:12.5`、`--kinematics`、`--animation <clip> --time 2.0`、`--video '{"fps":30}'`。
- **STEP 文件本身不含 cadgen 元数据**，边车（`<name>.step.json`）独立存在。

### 1.8 项目目录约定

```
<project>/
  src/            README.md(模型目录)  plate.py  plate_drawing.py  assembly.py
                  chassis/{__init__.py, frame.py, strut.py}
                  purchased/servo.py
                  lib/{__init__.py, holes.py}
  STEP/           plate.step   chassis/frame.step   imported/      (含 <name>.step.json 边车)
  DXF/  STL/  GLB/  3MF/  checks/  tmp/
```

命名规则：
- 脚本 stem 必须是**可导入标识符**，且**保留在输出名里**（`src/chassis/frame.py` → `STEP/chassis/frame.step`）。
- **一入口一模型**；工程图是**独立模型**（`plate_drawing.py` → `DXF/plate_drawing.dxf`）。
- 多网格密度用**变体子目录**：`STL/draft/`、`STL/print/`。
- 导入的外部源**保留原名**，放 `<format>/imported/`。

### 1.9 store 与构建守护进程

| 命令 | 作用 |
|---|---|
| `cadgen store why <model>.py` | 解释某源文件为何/如何被追踪 |
| `cadgen store forget <model>.py` | 从 store 摘除 |
| `cadgen store gc` | 垃圾回收 |
| `cadgen store info` | 查看 store 状态 |
| `cadgen daemon status` | 构建守护进程状态 |

环境变量：`CADGEN_DAEMON`（`CADGEN_DAEMON=0 python part.py` 关闭）、`CADGEN_CACHE_DIR`、`CADGEN_STORE_MAX`（默认 **20 GB**）、`CADGEN_FFMPEG`、`MPLCONFIGDIR`、`PYTHONPATH`。

---

## 2. `engineering-drawing`：工程图 PDF

### 2.1 视图能力

- 正交视图：**top / front / right**，默认**第三角投影**，可选 `FIRST ANGLE`。
- `iso=True` 追加**等轴测视图**（此时 `three_views` 返回**第 4 个**视图）。
- **没有**剖视图 / 局部视图 / 辅助视图。
- 隐藏线由内核生成；**隐藏的 TANGENT 过渡不画**。

### 2.2 标注 API

| 调用 | 说明 |
|---|---|
| `view.overall()` | 总尺寸 |
| `view.dim(p1, p2, offset=None, text=None, orientation=None, tol=None, fit=None)` | 线性尺寸；`tol` 可为数值或 `(上限, 下限)` 对；`fit` 如 `"H7"`；`text` 里 `"<>"` 插入测量值 |
| `view.hole(center, diameter, depth=None, thru=False, cbore=(dia,depth), csk=(dia,angle), thread=None, count=None, angle=45, tol=None, fit=None, label=None)` | 孔标注（含沉孔/锥沉/螺纹/计数） |
| `view.diameter` / `view.radius` | 直径/半径 |
| `view.angle(vertex, p1, p2, offset=14)` | 角度 |
| `view.note(text, at, offset=(10,10))` | 注释 |

### 2.3 Sheet（图框）与标题栏

```python
Sheet(size="A3", scale=1.0, title, part_number="", material="", revision="A",
      author="", units="mm", projection="THIRD ANGLE", notes=(),
      ink="mono", text_height=3.5, general_tolerance="", revisions=())
```

- 图幅：**A4 / A3 / A2 / A1 / A0 横版**（A3 = 420×297，A4 = 297×210）。
- 视图：`three_views(shape, gap=None, iso=False)`；`view(shape, name, at=(x,y), label=None, hidden=True, centre_marks=True, scale=None)`。
- 标题栏字段：title、part number、material、author、scale、units、projection、revision、`SHEET n OF m`、绘制函数名。
- `general_tolerance="ISO 2768-m"` 会写成**注 1**。
- `revisions=[("A", "2026-09-01", "INITIAL RELEASE")]` 生成**右上修订表**。

### 2.4 图层与线宽

| 图层 | 线宽 |
|---|---|
| SHEET | 0.35 |
| TITLE | 0.25 |
| VISIBLE | 0.50 |
| HIDDEN | 0.25（DASHED） |
| CENTER | 0.18 |
| DIM | 0.18 |
| NOTES | 0.25 |

### 2.5 输出

- 声明式：`@eng_drawing(out="../PDF/xxx_drawing.pdf")`，**`out=` 必填且必须以 `.pdf` 结尾**，导入时即校验。
- **没有 CLI**，唯一入口是 `python <name>_drawing.py`。
- **PDF 字节是内容的函数**（不含创建时间戳，可复现）。

---

## 3. `dxf`：2D 切割 DXF

### 3.1 能生成什么

- build123d 2D sketch（`Rectangle` / `Circle` / `Text` 等）。
- 返回形态三种：
  1. **裸 shape** → 落到 `CUT` 层；
  2. **`{layer: shape}`** 字典 → 层名取 `CUT` / `ENGRAVE` / `SCORE`；
  3. **Compound**（所有 children 都已标注层）。
- 文本用 `bd.Text(...)` **刻线**表达；**禁止 DXF TEXT 实体**。

### 3.2 生成器模板（三类）

1. **从零起草**（直接画 2D）。
2. **生成 STEP 零件的展开图**（import 模型后调用，按结果追踪）。
3. **导入 STEP 的展开图**（`read_step`）。

### 3.3 单位与平面（硬约束）

- 单位固定 **mm**（**引擎设置，脚本不声明**）。
- 几何**必须在 XY 平面 1:1**；**离面会被拒**——用 `flatten.flatten_face` 或 `bd.Location((0,0,-z)) * face` 归位。

### 3.4 展平 API（`flatten`）

| 函数 | 用途 |
|---|---|
| `flatten.planar_faces(part, normal_axis, normal_sign, coordinate_axis, coordinate)` | 选平面面 |
| `flatten.flatten_face` / `flatten.flatten_faces` | 展平 |
| `flatten.union_faces` | 合并 |
| `flatten.flat_pattern(part, coordinate=3.0, kerf=KERF)` | 出展开图（含**切口补偿 kerf**，示例 **0.15**） |
| `flatten.offset_profile(shape, amount)` | 轮廓偏置（**正扩负缩**） |

曲线**保持曲线**（ARC/CIRCLE），不会被采样成 LINE。

### 3.5 快照与校验

- 快照：`cadgen dxf snapshot TARGET [OUT] [flags]`
  - flags：`--appearance light|dark`、`--size-profile`、`--width/--height`、`--job`、`--debug`、`--json`
  - **按名拒绝**：`--camera` / `--display` / `--mode` / `--view-labels` / `--kinematics`
  - 默认笔 **ACI 7**，随外观翻转。
- 生成时**内联跑检查**：CUT 层轮廓须闭合；零长/退化实体、精确重复几何、无单位文档、空模型空间 → 全部报错。
- 事后校验：`from cadgen.drawing_checks import validate_dxf_file`。
- **层意图判定**：`cut` / `bend` / `engrave` / `reference`，**整 token 匹配**——`PREFORM` ≠ `ref`、`KEYNOTES` ≠ `note`；含 `SECTION`/`HIDDEN`/`CENTER`/`TITLE`/`DIM` 等图纸家具层算 **reference**（**允许开放几何**）；`CUT_SECTION` 这类含 `cut` token 的**胜出**。
- **`cadgen dxf build` 不存在**（exit 2，stderr `unknown dxf command 'build'`）。

---

## 4. 命令清单（逐字）

**安装与环境**
```
python -m pip install -r /path/to/installed/cad/requirements.txt
python -m playwright install chromium
cadgen doctor <skill-dir>
python -m cadgen.cli <verb>            # 等价于 cadgen
```

**构建模型**
```
python src/bracket.py
python bracket.py --force --json
python <model>.py --help
PYTHONPATH=src python src/chassis/frame.py
PYTHONPATH=src python -m chassis.frame
python -m pkg.stack
```

**格式转换 / 导出**
```
cadgen stl build STEP/bracket.step STL/bracket.stl          # 3mf / glb 同形
cadgen glb build STEP/model.step meshes/model.glb --animation demo
cadgen glb build STEP/model.step meshes/model.glb --animation '{"clip":"demo","fps":30,"seconds":24,"start":0}'
cadgen step build IN OUT
cadgen step build vendor/hinge.step STEP/hinge.step --kinematics '...'   # --materials/--animation 同
```

**快照**
```
cadgen stl snapshot STL/bracket.stl tmp/mesh.png            # 3mf / glb 同形
cadgen step snapshot STEP/bracket.step tmp/review.png
cadgen step snapshot STEP/part.step tmp/review.png --display render
cadgen step snapshot STEP/part.step tmp/review.png --display display.json --camera front
cadgen step snapshot STEP/housing.step tmp/cut.png --mode section --section XZ:12.5
cadgen step snapshot STEP/arm.step tmp/bent.png --kinematics '{"curl":60}'   # 或 --kinematics bent
cadgen step snapshot STEP/arm.step tmp/demo_t2.png --animation demo --time 2.0
cadgen step snapshot STEP/arm.step tmp/demo.mp4 --animation demo --video '{"fps":30}'
```

**store / 守护进程 / 查看器**
```
cadgen store why src/frame.py
cadgen store forget <model>.py
cadgen store gc
cadgen store info
cadgen daemon status
CADGEN_DAEMON=0 python part.py
cd /absolute/path/to/model-workspace && cadgen viewer --host 127.0.0.1 --json --detach
cadgen viewer list
```

**工程图 / DXF**
```
python <name>_drawing.py
python <drawing>.py
python <drawing>.py --force
cadgen dxf snapshot <drawing.dxf> <file.png>
cadgen dxf snapshot path/to/drawing.dxf review.png --appearance dark
cadgen store why <drawing>.py
```

---

## 5. 关键路径（相对仓库根）

```
skills/cad/SKILL.md
skills/cad/requirements.txt                      # cadgen[snapshot]==0.7.11
skills/cad/references/{animation-deformation,build123d-modeling,cad-brief,
  inspection-and-validation,kinematics,migrations,positioning,project-layout,
  project-template,repair-loop,snapshot-review,step-generation,supported-exports}.md
skills/engineering-drawing/SKILL.md
skills/engineering-drawing/references/sheet-api.md
skills/dxf/SKILL.md
skills/dxf/references/generator-templates.md
tests/python/skills/cad/{test_documented_models.py,test_documented_project.py}
tests/python/skills/dxf/{test_documented_commands.py,test_drawing_checks.py,
  test_snapshot_cli.py,test_snapshot_render.py,test_standalone_source.py}
packages/cadgen/pyproject.toml                   # 版本钉的唯一来源
```

> 测试文件本身就是**命令契约的活文档**：文档里的代码块会被真实执行并构建。
