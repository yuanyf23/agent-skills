# 03 · 可制造性、切片与标准件

覆盖六个 skill：**`dfm`**（减材工艺审查）、**`dfam-check`**（增材打印可行性）、**`sendcutsend`**（板材下单预检）、**`gcode`**（无头切片）、**`bambu-labs`**（打印下发）、**`step-parts`**（标准件检索）。

## 0. 六个 skill 的边界

| skill | 一句话定位 | 关键边界 |
|---|---|---|
| `dfm` | 钣金 / CNC / 注塑三类**减材**工艺的 DFM **引导式评审** | **不是**自动特征识别，**不是**认证引擎 |
| `dfam-check` | 对 mesh 做**增材**打印可行性测量（FDM / SLS / SLA / DLP / 金属 PBF / MJF） | **不切片、不上传** |
| `sendcutsend` | **仅针对 SendCutSend.com** 的 DXF/STEP 下单预检报告 | 只服务这一家供应商 |
| `gcode` | 用 **OrcaSlicer 无头**切片成 `.gcode` / `.gcode.3mf` | **绝不连接打印机** |
| `bambu-labs` | 把切片文件经 **Bambu Connect** 或 **Bambu Studio** 交给 Bambu Lab 打印机 | agent **只打开文件**，用户自己选机开打 |
| `step-parts` | 检索并下载 **step.parts** 目录里的标准件/外购件 STEP | 只做检索与下载 |

---

## 1. `dfm`：减材工艺 DFM 评审

### 1.1 最重要的一条：**dfm 刻意不给硬阈值**

三个 reference（`cnc.md` / `injection-molding.md` / `sheet-metal.md`）里的数字全部标注为 **"illustrative inputs, not default process limits"**（示例输入，不是默认工艺限值）。

评审规则：
1. **优先用用户/供应商自己的规范**；
2. 没有时用两条 **fallback 源**（下节 URL）；
3. 每条引用必须记录 **URL / 版本 / 访问日期 / 章节 / 单位 / 材料条件**；
4. 结论不确定是否跨阈值时，判 **`unverified`**。

### 1.2 三类工艺的判定项

**钣金（sheet-metal.md）**
- 唯一公式：**`BA = θ × (内半径 + K × 厚度)`**，θ 单位**弧度**（折弯余量 bend allowance）。
- 判定项：等厚板；内/外表面配对；**内/外半径必须区分**；半径 / 翻边长 / 让位 / **孔到折弯距离**（须声明基准：折弯切线 / 中心线 / 边）；闭合轮廓；重复相交曲线；**投影图 ≠ 展开图**。
- 示例：孔距折弯切线 3 mm vs 规范 5 mm → 差 **2 mm**。

**CNC（cnc.md）**
- 判定项：型腔 / 内角半径 / 孔 / 薄壁 / 进刀方向；**实际内半径 vs 刀具半径**；型腔深 / 孔深径比 / 壁高厚**分开报**；车削的轴 / 孔 / 台阶 / 槽；装夹与碰撞。
- 示例：**2 mm 内圆角无法用 Ø6 端铣刀（半径 3 mm）加工**。

**注塑（injection-molding.md）**
- 判定项：壁厚与过渡；**拔模**（相对**已确认的拔模方向**；零拔模 = 平行于拔模方向）；**倒扣候选**；加强筋 / 凸台 / 圆角 / 关料 / 顶出；熔接线 / 缩痕 / 翘曲（定性）。
- 示例：侧壁实测 **0.5°** vs 纹理要求 **2°** → 报缺口；**未确认拔模方向则报 `unverified`**。

### 1.3 fallback 源（原文 URL）

| 工艺 | 源 1 | 源 2 |
|---|---|---|
| CNC | `hubs.com/knowledge-base/how-design-parts-cnc-machining/` | `protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/` |
| 注塑 | `hubs.com/guides/injection-molding/` | `protolabs.com/services/injection-molding/plastic-injection-molding/design-guidelines/` |
| 钣金 | `hubs.com/guides/sheet-metal-fabrication/` | `protolabs.com/services/sheet-metal-fabrication/design-guidelines/` |

### 1.4 finding 证据格式

表格列：**Part/feature | Evidence | Applicable rule | Result | Suggested action**

`Result` 取值：**`pass` / `fail` / `review` / `unverified`**；每条须含**单位**、**测量不确定度**、**来源章节/表**。

### 1.5 `mold_tool.py`（注塑事实测量）

- 定位：**只报事实，不给 pass/fail**（判定属工作流，不属工具）。
- 入口：`main(argv) -> int`。
- 子命令：`measure`（draft / undercuts / projection 三族，**单拔模轴**）、`pulls`（x/y/z + 主惯性轴）。

```
measure <mesh> --pull z [--units mm] [--wall-limit 45] [--zero-tol 0.05]
pulls   <mesh>        [--units mm] [--wall-limit 45] [--zero-tol 0.05]
```

- `--pull` 支持轴名（`z` / `-y` / `--pull=-z`）或 `x,y,z` 分量。
- `--units` 取值：`mm | cm | m | in | ft`。
- 依赖：`trimesh, numpy, rtree(射线), scipy, networkx, lxml(.3mf)`。

**内部常量（调参/解读时用）**

| 常量 | 值 |
|---|---|
| `_BINS_DEG` | `[0, 0.25, 0.5, 1, 2, 3, 5, 10]` |
| `_UNITS_MM` | `{mm:1, cm:10, m:1000, in:25.4, ft:304.8}` |
| `_PROBE_EDGE_FRACTION` | `1/150` |
| `_PROBE_FACE_BUDGET` | `200000` |
| `_RASTER_CELLS_ACROSS` | `2000` |
| `_RASTER_ROW_CELLS` | `250000` |
| `min_wall_draft` 面积地板 | `max(1.0, 0.001 × 表面积)`（即 0.1%） |
| 曲面积分读数 | **5th 百分位 + `spread_deg`** |
| `scale.units_suspect` 触发 | bbox 对角线 **< 10** 或 **> 2000** |

- 退出码：**0** 完整 / **2** 部分（`partial:true` + `partial_sections`）/ **1** 加载失败或非有限数。
- 输入：`.stl / .obj / .ply / .3mf`；**STEP 先用 参数化建模模块 导 STL**（建议 5 万–20 万三角面）。
- **网格伪影警告**：同一个 3° 锥面在不同网格上读数 **0.46 / 0.68 / 1.91**，按曲面池化后为 **2.98**；球面切向带 **261 mm²（粗）/ 67 mm²（细）**，随网格缩放属**伪影**。

---

## 2. `dfam-check`：增材 DfAM

### 2.1 唯一硬阈值表（`references/process-limits.md`，源 ISO/ASTM 52910、52911-1）

| 指标 | FDM/FFF | SLS(PA12) | SLA/DLP | PBF-LB 金属 | MJF |
|---|---|---|---|---|---|
| 最小**受支撑**壁厚 mm | 1.2 | 0.7 | 0.5 | 0.4 | 0.5 |
| 最小**无支撑**壁厚 mm | 1.6 | 0.7 | 1.0 | 0.5 | 0.5 |
| 自支撑角（水平起算 deg） | 45 | n/a（粉末支撑） | 30 | 45 | n/a |
| 最小孔径 mm | 2.0 | 1.5 | 0.5 | 1.5 | 1.0 |
| 最小正特征 mm | 0.8 | 0.8 | 0.2 | 0.4 | 0.5 |
| 最大无支撑桥 mm | 10 | n/a | 5 | 2 | n/a |

### 2.2 解读规则

- `p05_mm` **低于限值即强违规**（`min_mm` 可能是离群值）。
- **粉末工艺（SLS/MJF）不适用悬垂/支撑判定**，改看**封闭腔粉末逃逸**（工具未测 → 报 `need more info`）。
- **支撑体积比 > ~30%** 通常需要重定向或改设计。
- **水密性 false 会阻断所有工艺的切片**，必须**最先报**。
- `orientation` 只给 **6 个轴对齐旋转**候选。

### 2.3 `dfam_tool.py`

- 入口：`main()`。
- 子命令：`measure`（mesh / scale / overhangs / wall_thickness / support_volume 五族）、`orientations`（scale / orientations）。

```
measure <mesh> [--samples 2000] [--angle-limit 45]
orientations <mesh> [--angle-limit 45]
```

- 依赖：`trimesh, numpy, rtree, scipy, networkx, lxml`。
- **壁厚按连通体分别测**（装配体给 `body_count` + `per_body`，避免把**配合间隙当壁**）。
- `scale.units_suspect` 触发：bbox 对角线 **< 1.0 mm**。
- `support_volume` 是**棱柱上界估计**。
- 退出码同 `mold_tool`（0 / 2 / 1）；**STEP 输入会报 `failed to load mesh` 并退 1**。

### 2.4 finding 格式

- 每条须引 **limit 源**（`process-limits` 的行，或用户数据表字段）+ **实测事实**（JSON 字段路径）。
- 标签：**✅ pass / ❌ fail / ❓ need more info**。
- 每条 ❌ fail 必须给**带目标数值的具体重构指令**，例：*"把 `[12.4, 3.0, 8.1]` 处 0.6 mm 的壁加厚到 ≥ 1.2 mm"*。

---

## 3. `sendcutsend`：板材下单预检

### 3.1 检查项

**DXF 侧**：单一可上传；**1:1**；单位（`$INSUNITS` **仅接受 1 = inch / 4 = mm**）；闭合轮廓；退化/零面积/两点闭合线；重复相交几何；**不支持标注 / 文字 / 图层**；折弯线分段与共轴；折弯两侧局部翻边深；最近切边距离；折弯跨距覆盖；模具区与折弯邻接的切割交叉。

**STEP 侧**：可读性 + 实体；单位 / 包围盒 / 厚度；折弯半径 vs SKU 的 `bending_specs.effective_bend_radius | bend_radius`；锐内角 / 小孔 / 薄壁 / 深腔 / 刀具可达。

### 3.2 报告模板（顺序固定，测试会断言）

```
# 标题
## Context
## Sources Checked
## Geometry Facts
## Findings      ← 表头：Status | Check | Evidence | Rule source | Recommendation
## Verdict
```

`Verdict` 三选一：**Ready to upload for this assumed context** / **Needs edits before upload** / **Insufficient context to validate**。

### 3.3 官方来源与优先级

```
https://cdn.sendcutsend.com/specs/sendcutsend-ordering-guide.md
https://cdn.sendcutsend.com/specs/sendcutsend-catalog.json
https://cdn.sendcutsend.com/specs/sendcutsend-specs.json
```

优先级：**配置器/报价 > specs JSON SKU > catalog JSON SKU > ordering guide > 一般网页**。

字段路径示例：`materials[sku=ALU-063].cutting_specs.min_hole_size`、`bending_specs.min_flange_length_before_bend | after_bend`。

无外部规则可引时，`Rule source` 写 **`Direct file inspection`**。

---

## 4. `gcode`：OrcaSlicer 无头切片

**核心顺序**：先 `orca_presets.py` 生成**完整预设**，再切片——**Orca 命令行不会自动补父级设置**。

### 4.1 预设结构

- 三类 JSON：**machine / process / filament**。
- 输出：`presets/printer.json`、`presets/process.json`、`presets/filament-N.json`。
- **`process` 与 `filament` 必须写 `compatible_printers=[printer_system]`**。

### 4.2 `orca_presets.py` CLI

```
--list {machine,process,filament}
--match TEXT
--printer NAME
--process NAME
--filament NAME      (可重复)
--profiles DIR       (可重复)
--out DIR            (默认 presets)
```

纯标准库，**无依赖**。

### 4.3 切片命令

```
<orca> model.stl --load-settings "presets/process.json;presets/printer.json" \
       --load-filaments presets/filament-1.json \
       --arrange 1 --slice 0 --outputdir /absolute/path --export-3mf model.gcode.3mf
```

产物：**`plate_1.gcode` + `model.gcode.3mf`**。

- 单参数覆盖：`--<setting>=<value>`，**下划线转连字符**，例 `--layer-height=0.16`。
- 查尺寸：`<orca> model.stl --info`。
- 可执行路径：macOS `/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer`；Windows/Linux `orca-slicer`。
- 可读：`.stl / .3mf / .obj / .amf`；**STEP 先用 参数化建模模块 转**。

---

## 5. `bambu-labs`：打印下发

**前提**：Bambu Connect（Win10+ / macOS13+）已按官方说明与打印机配好、打印机在同一局域网；Linux 用 Bambu Studio。**agent 不控制打印机，也不要访问码。**

### 5.1 Bambu Connect 导入 URI

```
bambu-connect://import-file?path=<percent-encoded绝对路径>&name=<名称>&version=1.0.0
```

percent-encoding 等价 JS `encodeURIComponent` / Python `urllib.parse.quote(v, safe="")`。

打开方式：macOS `open "<link>"`；Windows PowerShell `Start-Process "<link>"`。

### 5.2 Bambu Studio

macOS `open -a BambuStudio <file>`（有的机器叫 `Bambu Studio`）；Windows `Start-Process <file>`；Linux `bambu-studio <file>`。

### 5.3 handoff 表

| 文件状态 | 交给谁 |
|---|---|
| 已切片 `.gcode.3mf` | Bambu Connect |
| 本机 profile 切的 `.gcode` | Bambu Connect（**被拒则用 Studio 重切**） |
| 未切片 `.3mf` / `.stl` / `.step` | Bambu Studio |

---

## 6. `step-parts`：标准件检索与下载

- API origin：**`https://api.step.parts`**（站点 `https://www.step.parts`）。
- 端点：`/v1/parts`、`/v1/parts/{id}`、`/v1/catalog/schema`、`/v1/catalog/parts.index.json`、`/v1/openapi.json`、`https://www.step.parts/llms.txt`。

### 6.1 `/v1/parts` 查询参数

| 参数 | 语义 |
|---|---|
| `q` | 全字段分词检索，**AND** |
| `tag` / `category` / `family` / `standard` | 可重复、可逗号；**同类 OR，跨类 AND** |
| `page` | **1-based** |
| `pageSize` | 默认 **100**，最大 **500** |

返回：`catalog / items / page / pageSize / total / totalPages / hasNextPage / hasPreviousPage / facets / filters`。
记录字段：`id / name / description / category / family / tags / aliases / standard{body,number,designation} / attributes / stepUrl / glbUrl / pngUrl / byteSize / sha256`。
资产 URL 模式：`https://www.step.parts/step/{id}.step`、`https://www.step.parts/parts/{id}`。

### 6.2 `download_step_part.py` CLI

```
python scripts/download_step_part.py <query> [--id ID] [--origin https://api.step.parts]
   [--download] [--all] [--out-dir DIR] [--filename NAME] [--overwrite]
   [--limit 10] [--page N] [--tag T] [--category C] [--family F] [--standard S] [--timeout 30]
```

- `--filename` 与 `--all` **互斥**；`--limit` 默认 **10**、上限 **500**；`--out-dir` 默认系统 temp。
- 纯标准库；下载后**校验 sha256**。
- 类别覆盖：紧固件、轴承、电机、舵机、执行器、电子板、连接器、垫圈、隔离柱等。

示例：
```
python scripts/download_step_part.py "M3 socket head 12" --download
python scripts/download_step_part.py --id iso4762_socket_head_cap_screw_m3x12 --download
python scripts/download_step_part.py "bearing 608zz" --limit 5
```

---

## 7. 关键路径（相对仓库根）

```
skills/dfm/{SKILL.md, requirements.txt,
            references/{cnc.md, injection-molding.md, sheet-metal.md},
            scripts/mold_tool.py}
skills/dfam-check/{SKILL.md, requirements.txt,
            references/process-limits.md, scripts/dfam_tool.py}
skills/sendcutsend/{SKILL.md, references/{official-sources.md, report-template.md}}
skills/gcode/{SKILL.md, scripts/orca_presets.py}          # 无 requirements.txt
skills/bambu-labs/SKILL.md
skills/step-parts/{SKILL.md, references/step-parts-api.md,
            scripts/download_step_part.py}                # 无 requirements.txt
tests/python/skills/dfam-check/test_dfam_tool.py
tests/python/skills/dfm/test_mold_tool.py
tests/python/skills/gcode/test_orca_presets.py
tests/python/skills/sendcutsend/{test_report_template.py, test_skill_structure.py}
tests/python/skills/step-parts/{test_search_cli.py, test_skill_structure.py}
```
