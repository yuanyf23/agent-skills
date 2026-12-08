# 04 · 机器人描述文件（URDF / SRDF / SDF）

覆盖三个 skill：**`urdf`**（物理结构唯一来源）、**`srdf`**（MoveIt 规划语义）、**`sdf`**（仿真世界语义）。

## 1. 三者分工与边界（硬规则）

| skill | 拥有什么 | 不拥有什么 |
|---|---|---|
| `urdf` | **物理机器人结构**：links / joints / geometry / inertials / limits / mimic / transmissions / ros2_control；`.urdf` 即 source of truth | 规划语义、仿真世界 |
| `srdf` | **MoveIt 语义**：virtual/passive joints、planning groups、group states、end effectors、disabled collision pairs | 几何 / 惯量 / joint origin / 物理 limits / transmissions / ros2_control |
| `sdf` | **仿真语义**：models / worlds / frames / poses / sensors / lights / physics / plugins / includes | planning groups / EE / ACM |

三条硬边界：
- **URDF 拥有物理结构，SRDF 拥有 MoveIt 语义，SDF 拥有仿真语义。**
- 三者**都没有生成器契约**：**不存在 `gen_urdf()` / `gen_srdf()` / `gen_sdf()`**；`.urdf`/`.srdf`/`.sdf` 本身就是手写源码，**禁止写 Python 生成管线**。
- **SDF 是 SDFormat，不是 signed-distance-field。** URDF 已存在时应 **"derive, don't re-author"**（推导，不重写）。

---

## 2. `urdf`：authoring contract

### 2.1 文件顺序（强制）

```
XML 声明
→ design-ledger 注释块
→ 单个 <robot name>
→ 全部 <link>      （root 先行，父先于子）
→ 全部 <joint>     （与子 link 同树序）
```

两空格缩进，**每行一个元素**。

### 2.2 命名约定

- 物理 link：`<part>_link`（`base_link`、`forearm_link`）。
- **frame-only link** 用裸描述名（`base_footprint`、`tool0`、`camera_optical_frame`）。
- joint：`<child-function>_joint` 或 `<parent>_to_<child>`，**每文件只用一种约定**。
- **改名必须同步 SRDF / controllers / TF。**

### 2.3 link / joint 字段规则

- link 子元素顺序：**`inertial` → `visual` → `collision`**；frame-only link 写成 `<link name="tool0" />` 且必须在 ledger 标注。
- joint 属性：`name`、`type`。**内置校验器拒绝 `floating` / `planar`**；允许 `fixed` / `revolute` / `continuous` / `prismatic`。
- joint 子元素顺序：`<parent>` → `<child>` → `<origin>` → `<axis>`（可动时）→ `<limit>`（revolute/prismatic）→ 可选 `<dynamics>` / `<mimic>` / `<calibration>` / `<safety_controller>`。

### 2.4 frame 语义（最容易写错的地方）

- `<origin>` = **父 link 系 → joint 系（零位）** 的变换。
- **child link 系与 joint 系重合。**
- `<axis>` 表达在 **joint(child) 系**；尽量写成沿主轴的**带符号单位向量**（`1 0 0`、`0 -1 0`）。
- `<visual>` / `<collision>` / `<inertial>` 的 origin **均在 link 系**，三者**互相独立**。

### 2.5 单位（REP-103）

**米 / 千克 / 弧度 / 秒**；右手系。
**不得在 URDF 里存"度"**——revolute 限位必须转弧度；`continuous` **不得给有限上下限**。

### 2.6 惯量（绝不臆造）

`<inertia>` 是**绕质心、表达在 inertial frame** 的 kg·m²。必须**复制源数据**或用闭式公式/脚本计算。

闭式公式：

| 形状 | 公式 |
|---|---|
| Box | `ixx = m(y²+z²)/12`（类推 iyy、izz） |
| Cylinder | `ixx = iyy = m(3r²+l²)/12`，`izz = mr²/2` |
| Sphere | `2mr²/5` |
| 细杆 | `ml²/12` |

mesh 路线（trimesh）：
```python
mesh.apply_scale(0.001); mesh.density = 1200.0
mesh.mass; mesh.center_mass; mesh.moment_inertia
```

**Sanity gates**：mass > 0；对角 > 0；三角不等式 `l1 + l2 ≥ l3`；量级 `~ m·d²/10`；COM 在包围盒内；非对角项小。

### 2.7 mesh

- **每个 link 一个 mesh**，导出在**该 link 自身 frame**（此时 visual origin 应为 identity）。
- mm 单位写 `scale="0.001 0.001 0.001"`（**STL 不含单位元数据**）。
- 引用形式：本地相对路径（如 `3MF/forearm_link.3mf`，校验器**验证文件存在**）或 `package://name/path`（**仅查语法并警告**）。
- **不可**多个 link 共用一个 assembly mesh 再靠 origin 补偿。

---

## 3. `urdf` 校验

```
cadgen urdf validate path/to/robot.urdf
cadgen urdf validate path/to/robot.urdf --strict
cadgen urdf validate path/to/robot.urdf --json
cadgen urdf validate path/to/robot.urdf --packages robot_description=/path/to/pkg
```

- 一次收集全部问题：结构 / 拓扑 / joint 语义 / 几何 / mesh / 材质 / 惯量 / 拼写。
- `--strict`：**警告即失败**。
- `--json` 输出：`{"ok", "path", "issues":[{severity, code, message, element, hint}], "summary"}`。
- 结构要求：**单 root**、**连通无环**、`links - 1` 个 joint、**每个 child ≤ 1 个 parent**。
- 惯量：对角 > 0；**PSD 为硬错**；三角不等式为 warn。
- 推荐配方：**bundled validator → `check_urdf robot.urdf`（可选）→ viewer sweep 每个可动 joint 对比 ledger 正运动 → consumer smoke test（RViz / robot_state_publisher / Gazebo / MoveIt）**。

---

## 4. `srdf`：MoveIt 规划语义

### 4.1 元素顺序

```
<virtual_joint> → <group> → <group_state> → <end_effector>
→ <passive_joint> → <disable_collisions>
```

### 4.2 配对机制（唯一）

**同目录 + 同 `<robot name>`**，SRDF 里**没有任何 link 元素**。同目录下该 robot name **必须唯一**（0 个或 >1 个都报错）。

### 4.3 元素规则

- **group**：串行臂优先单 `<chain base_link tip_link>`——**base→tip 必须是真实父→子路径**（校验器强制）；gripper 用 `<joint>` 成员；union 用子 `<group>`。
- **group_state**：每个 **movable 且非 mimic** 的 joint 给一个 `<joint name value>`，弧度/米，**必须在 URDF 限位内**；**不得**设置 fixed / mimic / passive joint。
- **end_effector**：`name parent_link group parent_group`；**EE group 不得与 parent group 共享 link**；parent_link 属于 parent group 或与 EE group 相邻。
- **disabled_collisions**：`link1 link2 reason`；两 link 必须存在、不同、reason 非空、无（反）重复。
  - reason 取值：**`Adjacent` / `Never` / `Always` / `Default` / `Manual: ...`**。
  - `Adjacent` 若不真相邻会 **warn**；手动 reason **≥ 25 对会 warn**。

MoveIt2 对应：SRDF 即 MoveIt Setup Assistant 的产物语义（groups / states / EE / ACM）。

### 4.4 校验

```
cadgen srdf validate path/to/robot.srdf [--strict|--json]
```

两阶段：**自身结构校验 → 对配对 URDF 的交叉校验**；**结构错会中断交叉阶段**。
检查项：配对 URDF 唯一且有效；所有名字存在；chain 是真实路径；子组无环；**≥ 1 个 group**；virtual type；passive 不被 group_state 设置；EE 无 link 重叠；group_state 属组且在限位内；disable 对（反）重复；`Adjacent` 真实性。
**非单根树会 warn 并跳过全部交叉检查。**

---

## 5. `sdf`：仿真语义

### 5.1 结构

- 根：`<sdf version="1.12">`（新输出默认 **1.12**；已知版本 **1.4–1.12**）。
- 三种形态**选一**：`<world>` / `<model>` / model-in-world。
- frame：`<pose relative_to="frame">x y z roll pitch yaw</pose>`（默认 `rotation_format="euler_rpy"`，**6 值**；`quat_xyzw` 为 **7 值**）。
  - `degrees="true"` 合法但**应避免**。
  - `<frame name attached_to>`：`attached_to`（**随谁动**）≠ `relative_to`（**数值表达系**）；嵌套用 `::`。
- joint：`<parent>` / `<child>`（**world 可作 parent，不可作 child**）；`<axis><xyz expressed_in>`；`axis2` 用于 `revolute2` / `universal`。
- joint 类型（SDF 1.12）：`continuous, revolute, gearbox, revolute2, prismatic, ball, screw, universal, fixed`。
- 物理/传感器/光照/插件：`physics`、`sensor`（type / update_rate）、`light`（point / directional / spot）、`plugin`（filename / name）。
- mesh URI 支持：relative / `file://` / `model://` / `package://` / `fuel://` / `http(s)://`。

### 5.2 Gazebo 对应

- `gz sdf --check path/to/model.sdf` —— target-consumer 校验。
- `gz sdf -p robot.urdf` —— **URDF → SDF 的单向起点**。

### 5.3 interoperability（URDF ↔ SDF）

- URDF joint `<origin>` → SDF `<pose relative_to="parent_link">`。
- child link 得 `<pose relative_to="joint_name">0 0 0 0 0 0</pose>`。
- **SDF 不应定义 planning groups / EE / ACM**（那是 SRDF 的活）。

### 5.4 校验

```
cadgen sdf validate path/to/model.sdf [--strict|--json]
cadgen sdf validate path/to/model.sdf --gz-check required|never
```

severity 三级：**error（阻断）/ warning（`--strict` 下阻断）/ info**。
检查项：root `<sdf>` + version；name/scope 唯一；pose 值个数；quaternion 归一；`degrees="true"` warn（`pose_uses_degrees`）；`relative_to`；frame 无环；joint 类型/轴归一；mesh scale 非零；惯量 PSD / 三角不等式；sensor/plugin 非空。
外部：`--gz-check auto|required|never`（**auto 为默认**，`gz` 在 PATH 时跑）。

smoke tests 配方：bundled → `gz sdf --check` → simulator load（不爆炸 / 不穿地 / 无 invalid inertia）→ joint 正运动 → sensor/plugin 启动。

---

## 6. design-ledger / planning-ledger

**URDF design-ledger**（`.urdf` 顶部注释块）
最小内容：robot name / consumers / units / frames(REP-103) / root / 尺寸来源 / meshes / inertials / assumptions。
完整版含：Robot Metadata、Link Ledger、Joint Ledger、Geometry Ledger、Inertial Ledger、Assumption Ledger。
**必须在同一次编辑内更新**——**过期的 ledger 比没有更糟。**
缺信息时五选一：保留原数据 / 显式假设占位 / 命名近似常量 / 询问 / 报告 provisional。

**SRDF planning-ledger**（`.srdf` 内注释块）
表项：URDF dependency、Planning task、Virtual joints、Passive joints、Planning groups、End effectors、Group states、Disabled collisions、MoveIt smoke tests、Assumptions。

**SDF design-ledger**（`.sdf` 顶部注释块）
表项：Document、Model/world scope、Frames、Links、Joints、Geometry、Inertials、Sensors and plugins、Mesh URI policy、Assumptions、Compact response template。

---

## 7. `llm-guardrails.md`：给 LLM 的硬约束（写角色时的核心依据）

**可以信任 agent 做**：组织结构、翻译意图、命名一致性、写小脚本算数、解释假设、沿用邻近范例。

**不可信其静默推断**（这是最关键的一句）：
- 精确 link pose / frame 变换 / joint origin；
- 从视觉主题推正轴方向；
- mesh 单位 / scale / 坐标系约定；
- 从渲染形状推 COM / 惯量；
- plugin 文件名 / 参数 / topic / namespace / sensor schema；
- 插件到底是**仿真插件**还是 **CAD Viewer 的可视化扩展**；
- 目标仿真器对某版本/扩展的支持；
- 碰撞几何是否稳定；
- 外部 URI 是否可解析。

**每个空间/物理/仿真值必须来自五源之一**：① 用户需求 ② 上游几何/机器人描述/mesh manifest ③ 目标仿真器文档 ④ 带方法说明的测量/计算 ⑤ 显式假设（记入 ledger 与最终报告）。**禁止把猜测藏在裸 XML 里。**

placeholder **仅在**用户要求 scaffold/draft/minimal example 时允许，且必须标记。
**禁止**：编造 plugin 文件名；往 SDF 里加 CAD Viewer-only 的 motion plugin；无警告的任意惯量；为好看猜 mesh scale；为匹配截图**静默翻转 joint 轴**。

正反例：
- ❌ `<pose>0.18 0 .12 0 -11.5 0</pose>`（无 frame、隐性度数）
- ✅ `<pose relative_to="base_link">0.18 0 0.12 0 -0.2 0</pose>`

**响应行为**：必须报 `.sdf` 路径、已跑检查及结果、跳过检查及原因、假设与 placeholder、需仿真验证的风险；**不得只说"文件有效"**，要说**哪个 validator / smoke test 通过**。

---

## 8. 命令清单（逐字）

三 skill 的 `requirements.txt` **均为同一行**：`cadgen[snapshot]==0.7.11`

```
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m cadgen.cli <verb>
cadgen doctor <skill-dir>
cadgen viewer --host 127.0.0.1 --json --detach

cadgen urdf validate path/to/robot.urdf [--strict|--json|--packages NAME=PATH]
cadgen urdf snapshot path/to/robot.urdf review.png
check_urdf robot.urdf

cadgen srdf validate path/to/robot.srdf [--strict|--json]
cadgen snapshot path/to/robot.srdf review.png

cadgen sdf validate path/to/model.sdf [--strict|--json|--gz-check auto|required|never]
cadgen sdf snapshot path/to/model.sdf review.png
gz sdf --check path/to/model.sdf
gz sdf -p robot.urdf

git lfs checkout <mesh dir>
```

通用 flag：`--joint-values`（`{joint: degrees}` JSON，packet 字段名 `"jointValues"`）、`--display render`、`--camera`。
语法：`cadgen <fmt> snapshot TARGET [OUT] [flags]`。
**校验只需 Python 标准库；snapshot 需浏览器。** helper 计算用 `trimesh`（**不在 requirements 里**）。

---

## 9. `models/` 里的真实机器人 fixture

| 目录 | 内容 | 要点 |
|---|---|---|
| `models/juno/` | `juno.urdf` + `juno.srdf` + README + `src/`（`juno.py` 装配 + **28 个 `<link>.py`** + `lib/` 10 文件） | **27-DOF 双足**：frame-only `base_footprint` + 28 物理 link + 27 revolute；3MF per-link mesh + bbox collision + CAD 惯量（假定 **35 kg**）。SRDF：groups `torso/head/left_leg/right_leg/left_arm/right_arm/left_hand/right_hand/whole_body`，5 个 whole_body group_state（`zero/athletic_ready/t_pose/wave_right/squat`），2 个 end_effector，21 个 disable_collisions。约定：**CAD mm、URDF m，+X 前 +Y 左 +Z 上** |
| `models/lyra/` | `lyra.urdf` + `lyra.srdf` + README + `src/`（`lyra.py` + **17 个 `<link>.py`** + `lib/` 5 文件） | **16-DOF 右手**：frame-only `wrist_mount` + 17 物理 link + 16 revolute；假定 **0.62 kg**。SRDF：groups `index/middle/ring/pinky/thumb/fingers/hand`，7 个 group_state（`zero/relaxed/fist/precision_pinch/tripod_pinch/point/ok_sign`），1 个 end_effector，17 个 disable_collisions |
| `models/tests/joint_playground/` | `joint_playground.urdf` | **每种 joint 的测试夹具**：`turntable`(continuous)、`shoulder/elbow/wrist_roll/skew`(revolute)、`lift/slide/finger`(prismatic)、`finger_right`(**mimic multiplier=-1**)、`wheel_*`(continuous)、`camera_mount`(fixed)；含 5 个 `<material>`，**纯 primitive 无 mesh** |

**重要事实**：`models/` 内**没有任何 `.sdf` fixture**（SDF skill 没有真实样例）；`.urdf/.srdf` fixture **只有 juno、lyra**（+测试用 joint_playground）。`models/README.md` 明言已无 IMPORTED robot-description fixture。

其余目录（**无 URDF/SRDF**）：`tendon_hand/`（腱驱研究手，24 joint DOF + 48 拮抗腱，source-only）、`radial/`（9 缸星型发动机）、`w16/`（W16 发动机）、`falcon_heavy/`、`motorbike/`（踏板摩托，typed mates）。

---

## 10. 关键路径（相对仓库根）

```
skills/urdf/SKILL.md ; requirements.txt
skills/urdf/references/{authoring-contract,design-ledger,frame-semantics,inertials,
                        meshes,urdf-workflow,validation}.md
skills/srdf/SKILL.md ; requirements.txt
skills/srdf/references/{authoring-contract,disabled-collisions,end-effectors,
                        planning-ledger,srdf-workflow,validation}.md
skills/sdf/SKILL.md ; requirements.txt
skills/sdf/references/{design-ledger,examples,frame-semantics,interoperability,
                       llm-guardrails,sdf-workflow,smoke-tests,validation}.md
models/README.md
models/juno/{juno.urdf, juno.srdf, README.md} ; models/juno/src/{juno.py, lib/*}
models/lyra/{lyra.urdf, lyra.srdf, README.md} ; models/lyra/src/{lyra.py, lib/*}
models/tests/joint_playground/joint_playground.urdf
```
