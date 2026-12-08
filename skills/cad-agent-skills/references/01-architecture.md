# 01 · 总体架构与设计铁律

> 适用角色：**CAD 技能体系总架构师**（编排角色）；其余成员按需引用本文件的分层与铁律章节。

---

## 1. 仓库定位

参考实现是一个 **monorepo 工作台**，把 CAD 相关的 agent 能力做成一套可安装、可发布、可独立演进的技能体系。它自己给出的定位是两句话：

- `skills/` 是**产品**，`models/` 是**共享的样例与产物区**。
- 给智能体装上一整套本地 CAD 工作流：把自然语言/图片变成 3D 模型，导出 STEP/GLB/STL/3MF，做可制造性检查，生成工程图纸，并连到常见的 3D 打印、钣金与 CNC 加工服务。

它**不是**一个 CAD 软件，也不是一个 CAD 内核。CAD 内核是外部依赖（OpenCASCADE 的 Python 绑定 `OCP`，经 `build123d` 使用）；这个仓库做的是**把内核包成智能体能安全调用的、有新鲜度门与产物契约的工作流**。

---

## 2. 规模口径（权威口径，可复核）

**口径声明**：下表同时给出「归档口径」与「权威树口径」。两者**完全一致**（2,858 = 2,858），因为该仓库没有 `.gitattributes`，**不存在 `export-ignore` 剥离**——这一点与很多上游仓库不同，不要假设有开发面被裁掉。

- 归档口径：下载的 `zip`/`tar.gz` 解包后 `os.walk` 计数 = **2,858** 个文件。
- 权威树口径：用仓库托管平台的 tree API（`recursive=1`，`main` 分支）取 `tree[]` 中 `type=="blob"` 的条目数 = **2,858**（未截断）；`tree[]` 总条目 3,179（含目录节点）。
- 复核命令：对 `tree[]` 数 `blob`，与归档 `os.walk` 文件数比对，两数相等即口径一致。

| 分区 | 文件数 | 说明 |
|---|---:|---|
| `packages/` | 1,135 | `cadgen` 228、`core` 319、`ui` 587 |
| `models/` | 1,127 | 样例/夹具语料，18 个顶层目录 |
| `tests/` | 266 | `python` 264、`browser` 1、`fixtures` 1 |
| `apps/` | 147 | `docs` 65、`web` 56、`mcp` 26 |
| `skills/` | 94 | 13 个 skill |
| `scripts/` | 61 | 按用途分组 |
| `.github/` | 7 | 4 个 workflow + dependabot + release 配置 + 1 个 composite action |
| `.claude-plugin/` `.codex-plugin/` `.cursor-plugin/` | 6 | 三个宿主的插件清单与图标 |
| 根文件 | 13 | 见下 |
| `docs/` | 1 | `docs/migrations/migrating-0.4-to-0.5.md` |

**根文件清单**：`AGENTS.md`、`CONTRIBUTING.md`、`LICENSE`、`README.md`、`SECURITY.md`、`VERSION`、`package.json`、`package-lock.json`、`requirements-dev.txt`、`skills.sh.json`、`claude.mcp.json`、`codex.mcp.json`、`.gitignore`。

**语言构成**：`.py` 1,418 · `.js` 622 · `.md` 170 · `.json` 141 · `.mjs` 97 · `.tsx` 94 · `.ts` 76 · `.jsx` 73 · `.sh` 28 · `.surf` 16 · `.yaml`/`.yml` 20 · `.css` 7。

**代码量（已复核，非空行另计）**：

| 目录 | 文件数 | 总行数 | 非空行 |
|---|---:|---:|---:|
| `packages/cadgen`（`.py`） | 217 | 63,003 | 54,075 |
| `tests/python`（`.py`） | 260 | 66,376 | 56,073 |
| `skills`（`.py`，薄入口脚本） | 4 | 1,773 | 1,547 |
| `scripts`（`.py`） | 7 | 1,327 | 1,156 |
| `packages/core`（JS/TS，含测试） | 303 | 81,086 | — |
| `packages/ui`（JS/TS，含测试） | 533 | 69,922 | — |
| `apps/web`（JS/TS） | 40 | 3,312 | — |
| `apps/mcp`（JS/TS） | 21 | 1,986 | — |
| `apps/docs`（JS/TS） | 35 | 3,029 | — |

> **口径陷阱**：「`packages/ui` 有多少源文件」按「递归全部文件」与「仅 `.ts/.tsx` 代码文件」统计可差约 40%。引用任何 per-dir 文件数时必须写明口径。上表口径 = 递归全部文件、按扩展名过滤。

---

## 3. 分层与依赖方向

```
        ┌──────────────────────────────────────────────────────────┐
        │  skills/  (13 个 skill)                                  │
        │  只依赖「已安装的 cadgen 分发」，不依赖兄弟 skill、不依赖仓库根 │
        └───────────────────────────┬──────────────────────────────┘
                                    │  以 cadgen==<VERSION> 固定版本依赖
                                    ▼
        ┌──────────────────────────────────────────────────────────┐
        │  packages/cadgen  —— 唯一共享运行时（PyPI 分发）           │
        │  Python 引擎 + 打包进去的 JS 运行时 + 原生文件追踪器        │
        │  自身可独立工作：仓库没了它照样跑（ships-alone law）        │
        └───────────────────────────┬──────────────────────────────┘
                                    │
        ┌───────────────────────────▼──────────────────────────────┐
        │  packages/core  —— @cad-core，非 React 的共享 CAD/运行时/客户端代码 │
        └───────────────────────────┬──────────────────────────────┘
                                    │
        ┌───────────────────────────▼──────────────────────────────┐
        │  packages/ui  —— @cad-ui，共享 FileViewer / 渲染器 / 控件 / 样式 │
        └───────────────────────────┬──────────────────────────────┘
                                    │
        ┌───────────────────────────▼──────────────────────────────┐
        │  apps/web · apps/mcp · apps/docs  —— 应用层               │
        │  app 之间互不 import                                       │
        └──────────────────────────────────────────────────────────┘
```

**方向铁律**：

1. **skill 之间互不依赖**。一个 skill 不得 import 另一个 skill、不得 import `skills/` 根模块、不得 import 仓库根模块；也不得把 `skills/`、仓库根、兄弟 skill 目录加进 `sys.path` / `PYTHONPATH` / `NODE_PATH` 或任何运行时查找路径。
2. **共享运行时只有一个**：`cadgen` 分发。skill 不 vendor 它——skill 里的脚本是**薄入口**，真正的解析器与行为在 `cadgen.cli` 里；cadgen 缺失时脚本以 `pip install -r requirements.txt` 提示失败。
3. **`packages/core` 保持非 React**。共享的 FileViewer/渲染器属于 `packages/ui`；宿主工作流状态属于 app。
4. **app 之间互不 import**；共享包不 import app。
5. **`packages/cadgen` 独立可用**（ships-alone）。它的 markdown 不得引用包外任何东西——由 `tests/python/global/test_package_boundaries.py` 强制。给仓库开发者看的说明写在 `CONTRIBUTING.md`，不写在包内。
6. **不是每个 skill 都需要 cadgen**。以下 7 个 skill 是 **cadgen-free**：`bambu-labs`、`cad-mcp-setup`、`dfam-check`、`dfm`、`gcode`、`sendcutsend`、`step-parts`。不要给从不调用它的 skill 加这个依赖。

---

## 4. cadgen 的 18 条设计铁律（LAWS）

这些是**法律**，不是约定：违反它的改动即使能跑也是错的。每条自带一个「压力测试」。

### 1. 生成文件与其源码完全独立
生成文件（STEP/DXF/STL/GLB/3MF）及其边车 `<name>.step.json` **永久独立存在**。
- **压力测试**：只读生成文件 + 边车 + store 的产物侧，就能完整渲染/快照/`read_scene`。**绝不读源码**。删掉项目里所有 `.py` 不得改变渲染结果。
- 推论：渲染器读的东西不引用源码树；边车里的运动学是解析后的数字与标签；动画是自包含的 ES 模块；树与组件不带路径/脚本/记录键（`STORE.md` §2「两侧法」）。
- 门（door）**从不拒绝文档、从不自动重建**；一个文档是否落后于脚本，是模型记录的职责，由 `cadgen store why` 与构建树回答，**永远不由渲染路径回答**。
- **源码脚本是程序**：执行它，不把它传给 CLI，不让渲染器解析它。

### 2. store 只放派生结果
`~/.cache/cadgen` 是 store：内容寻址对象（模型的 result tree 及其组件）+ 输入寻址索引项（per-model record、document→tree 映射、bounds 与 tessellation 项）——**只能是从源码与文档可导出的数据**。
- **压力测试**：store 里每样东西都满足 (a) 是某源码/文档的纯函数，(b) 随时可安全删除，(c) 重跑模型即可重建。若丢一条 store 记录会丢信息，那信息放错地方了。
- **一句话**：store 是源码**蕴含**的；边车是作者**意图**的。
- 大小上限：`CADGEN_STORE_MAX`，默认 **20 GB**。守护进程空闲时按「最近写入最旧优先」驱逐派生项（mesh、surface、component、bounds、drawing）并清扫无人可达者；遇到旧版 cadgen 留下的索引类型（`index/op`）见到即退役。**记录、文档项、输出项永不驱逐**。`cadgen store gc` 手工做同样的事。
- 一个 cadgen **从不评判它读不懂的东西**：30 天内被更新版 cadgen 写过的 store 留给那个 cadgen；不认识的目录永不触碰。
- **读永不写 store**；写时若发现字节已存在则认领之，因此删除无需协调。
- store 正确性**不需要锁协议**：原子写 + pin + 发布规则（`STORE.md` §5、§7）决定并发结果。

### 3. 每产物一份边车，且只属于该产物
`part.step` 对应 `part.step.json`——按 schema 版本分节（kinematics / appearance / animation）。**新能力 = 新增一节 + schema 升版，绝不新增第二个边车文件**。
- 边车描述**声明它的那个模型**，绝不属于父、也不属于子。
- 父组合子时只接收几何与内在外观（树、标签、颜色、PBR 值、放置、精确形状）；**子的运动学属于子自己的边车**；需要关系的装配体在装配体上声明该关系。
- **压力测试**：建一个声明了 `kinematics=` 的子模型，再建一个组合它的父模型。父的运动学节只含它自己的声明，子的边车不因父的构建而改变。

### 4. 写入产物零元数据
STEP 或 DXF 是**纯几何**。来源、运动学、上下文都走边车；产物单独拿出来就是一个普通的、可 import 的文件。

### 5. 字节确定性是写入者的承诺，不是内核的
cadgen 的写入者是纯的：同样的形状给出同样的字节，跨所有格式（STEP 用规范化 NAUO id 与 presentation-style 排序；mesh 用唯一确定性细分器；DXF 用按几何排序的发射器）。**几何内核不做这个承诺**——同一模型两次运行可能在末位数字或布尔返回的分片顺序上不同，cadgen 既不掩盖也不依赖这一点。
- 相等字节意味着复用；不同字节只意味着一次重算（re-mesh、父重组合），**永不是一个错答案**。
- **比对两次构建要比几何（带容差），绝不比文件哈希**。

### 6. 一个面，三张脸
**装饰器**在模型上声明能力，**公开函数**（`cadgen.<format>.<verb>`）执行它，**CLI**（`cadgen <format> <verb>`）由函数签名**生成**（`_internal/cli_from_function.py`）——绝不手写，且有结构级同步测试。
- **压力测试**：对任一选项问「另外两张脸上它叫什么」，必须同名且载荷由角色决定。例：`kinematics` 在**声明面**（装饰器、`step build`）是**空间**（`{mates, couplings, poses}`）；在**消费面**（snapshot）是**该空间中的一个点**（预设名或 `{dof: value}`）。mesh 的 `build` 门**不接受** `kinematics`。一名、一验证器、无同义词。
- 几何查询是**独立的 Python 库面**，与文档格式动词分开：`read_step(path)` 返回 build123d 几何；`read_scene(path)` 返回按修订作用域划分的 occurrence/selector 视图（世界几何由调用者拥有）；`cadgen.geometry` 提供 `closest_points`、`overlap_volume`、`is_sound`、`topology_errors`、`boundary_edges`、`self_intersections`、`mass_properties`。这些操作接受原生几何、返回**事实**；选择、单位、阈值、排除与判定属于调用者的脚本。
- **唯一例外**：`@eng_drawing` **没有公开函数、没有 CLI**。它是在**文档**（而非模型）上声明能力：消费的是作者在 Python 里组合的 `Sheet`（视图、放置、点间尺寸），参数列表承载不了。装饰器就是整个面，脚本就是程序，输出是一份 PDF。

### 7. 只有文档进 CLI；脚本是程序
`python model.py` 是**唯一的源码门**：它过门、构建、写出装饰器声明的每个输出（`.step`、mesh、边车——STEP 只是一种输出类型，不是必需），并重写漂移了的声明导出。
- 每个 CLI 只接受**文档**，按字节解析它，并从这些字节把缺失的树作为构建池里的一个 job 编译——**绝不从脚本**。
- 脚本是程序，cadgen 在它所在的任何位置运行它。构建内的 import 路径**就是 `python script.py` 的路径**：先是脚本自己的目录，然后是调用者的 `PYTHONPATH`，cadgen 不添加也不从目录名推断任何东西。
- 项目布局（`src/`、`lib/`、格式目录）是 **skill 的约定**，绝不是 cadgen 知道的事实；想要脚本目录之外的 import 根，就按标准 Python 方式声明（`PYTHONPATH=src`）。
- **压力测试**：把项目目录挪来挪去再重建；cadgen 必须不在乎，只有项目的 import 会在乎。

### 8. 不做向后兼容
**硬切换**。每个退役的面都用一个**教学式错误**大声失败并点名其替代品——绝不是别名、绝不是 shim。
- 唯一明示例外：`cadgen.assembly.AssemblyHelper` 软弃用且仍可用。构造时发出可见的 `FutureWarning` 指向原生 build123d 的 compound/label/transform/joint。import 它是安静的。

### 9. 封闭词汇表
每个声明面都有**封闭的键/种类集合**。未知键是教学式错误，绝不静默忽略。

### 10. 要么大声失败，要么正确输出，中间没有东西
**头号大罪是 exit 0 的貌似正确的输出**。没有静默回退、没有 glob、没有猜测；一次失败的渲染**在请求路径上不留下任何文件**。

### 11–14. 运行时铁律（与打包进去的 JS 运行时共享）
- **11**：运动学是纯数据，编排是纯 JS，二者完全独立。
- **12**：客户端只从「文件 + 边车 + store 产物侧」渲染，**绝不读源码、不读记录、不触发源码构建**。
- **13**：正确性**绝不依赖 store 命中**。
- **14**：组合语义——**import 绑定，调用链接**。父依赖子靠其**结果**（被 pin 的树）和 import 它在父进程里跑的东西（模块体与模型头，绝不是模型体）；依赖常量靠其**值**；依赖 helper 靠其**可达范围**（脚本与该构建执行过的每个文件所能运行的部分，静态闭包；分析看不到的地方就退化为整个文件/整个闭包）；依赖数据文件靠其**字节**（构建打开过的每个文件，无论谁打开的）。**模型绝不可 `read_step` 自己的输出**。

### 15. 包独立发布（ships-alone）
已安装的分发**就是全世界**：Python 引擎、打包的 `_runtime/`、以及这份文档。它在被构建它的仓库消失后依然工作——**它的 markdown 也必须读起来如此**，不引用包外任何东西。
- **压力测试**：包内 markdown 的每一句，对「只跑过 `pip install cadgen` 的人」都必须为真且可操作。点名打包进来的东西（"构建时打包的 JavaScript 运行时"）通过；指向其源码的仓库路径、仓库脚本、仓库 workflow 不通过。

### 16. 装饰器入参绝不改变几何
`@step` / `@dxf` / `@stl` / `@glb` / `@threemf` 装饰器的参数**绝不改变模型产生的几何**。它们只决定文件落在哪（`out=`）、怎么写（mesh 容差）、以及边车声明什么（`kinematics=`、`materials=`、`animation=`）。**几何就是函数的返回值，别的什么都不是**。
- 因为不能改几何，字面量 `kinematics=` / `materials=` / `animation=` 值可以被刷新到缓存的基线上而**无需执行模型**——这是一条窄快路径，其前提与回退见 `STORE.md` §3。
- **因此被删除的两个特性**（作为反面教材）：运动学烘焙点 `kinematics={..., "at": pose}`（它会在写树前通过 mates 变换树）；`kind="part"|"assembly"`（唯一效果是操纵构建把返回值打包成一个组件还是 occurrences）。
- **压力测试**：只改 `materials=` 或 `animation=` 再重建；组件身份与 STEP 字节必须不变。

### 17. 只在严格必要时才写边车
**除非产物旁边有东西必须读它，否则永不写 JSON 边车。** 运动学、具名内在材质、动画需要持久的产物注解；一个都不声明的模型**不写边车**。重建会移除模型不再声明的节，并删除空边车。
- schema 9 边车只含 `schemaVersion`、所存 STEP 的 `documentHash`、以及可选的 `kinematics` / `appearance` / `animation` 节。
- 旧 schema 或 digest 不匹配必须重建或重新注解，**绝不静默套用**。编译一个导入的 STEP 会保留其作者写的边车字节。
- **压力测试**：建一个声明了 mesh 但没有 kinematics/materials/animation 的零件；旁边**不得出现** `.step.json`。

### 18. 缓存围在模型运行之外，绝不进到里面
门决定一个模型是否运行（`STORE.md` §4），store 从这次运行写出的字节派生一切渲染侧的东西（铁律 2）。**在一次运行内部，每个建模操作都真正执行**：cadgen 绝不重放已存结果、绝不用副本替换某操作返回的东西、绝不改变 build123d 的 `==` 与 `is_same` 给出的答案。因此**脚本在 cadgen 里和在裸 Python 下行为一致**。
- 仅存的钩子都不改结果：`determinism.py` 固定 build123d 去重的迭代顺序；惰性子节点把子几何推迟到被读取时（`STORE.md` §9a）；文件追踪只观察这次运行打开的东西（`STORE.md` §5）。
- 昂贵或独立编辑的零件靠**自己成为一个模型**提速，绝不靠模型内部的缓存。
- **压力测试**：在裸 Python 下和在 cadgen 构建里调用同一模型函数；返回的几何、以及沿途每个 `==` 与 `is_same` 的答案都相同。

---

## 5. 仓库级规则（非 cadgen 包内）

这些是**仓库开发面**的规则，与上面 18 条并列：

| 规则 | 内容 | 强制方式 |
|---|---|---|
| 分支 | `main` 是唯一长期分支，也是源码树、安装器克隆的对象、发布切出的对象。从 `main` 分支、向 `main` 提 PR，**绝不直接推**。 | — |
| `plugin` 分支 | 只由 `Publish Release` 写；插件目录跟随它。**绝不提交到它**。 | `tests/python/global/test_plugin_branch.py` |
| 版本 | `VERSION` 是唯一权威版本号。正常开发不 bump；`Test` workflow 拒绝任何非 `release/*` 分支改 `VERSION` 的 PR。 | `scripts/release/check-version.sh`、`check-pr-version.sh` |
| 版本同步 | 每个 skill 的 `requirements.txt` 固定 `cadgen==<VERSION>`，由 `scripts/release/pin-cadgen-requirements.sh` 盖章。 | `tests/python/global/test_pin_cadgen_requirements.py`、`test_release_version_sync.py` |
| 交付契约 | 无被跟踪的符号链接；无 `.gitattributes` 规则在 checkout 时重写文件或改变归档（**因此没有 Git LFS**）；每个被跟踪文件 < 5 MiB；没有 skill 伸手进仓库根。 | `scripts/github-workflows/check-builds.sh` |
| 测试自包含 | 自动化测试**不得**读取/枚举/构建/import `models/` 里的样例语料；必须自建小型夹具、自己的 cache store 并清理。 | `tests/python/global/test_tests_are_self_contained.py` |
| 每个测试都进 CI | 每个测试文件都被 `scripts/test/` 下的某个 runner 触达，每个 runner 都被 `test.yml` 的某个 job 在能破坏它的变更上调用；一个什么都没找到的收集器**让运行失败**而不是报告"这组没跑"。**没有手工专用测试门**。 | `tests/python/global/test_ci_workspace_selection.py` |
| 测试风格 | 测试要短。测契约、用户流或已修 bug，**只测一次**，在能走真实路径的最便宜层级：先单元或 jsdom，只有需要 WebGL 才用真浏览器。**等条件，绝不等固定 sleep 或墙钟**；flaky 测试修掉或删掉，**绝不重试**。CI 时间是预算：`web` job 控制在 **7 分钟**内，任何让 job 变长的改动要在 PR 里说明代价。 | — |
| Python 地板 | 唯一声明处是 `packages/cadgen/pyproject.toml` 的 `requires-python`。每个 cadgen 源文件都按这个地板解析语法，比它新的语法在这里就失败，而不是在用户解释器的 `pip install` 时失败。 | `tests/python/global/test_cadgen_python_floor_syntax.py` |
| `scripts/` 用途 | 只放**持久的仓库命令**。临时、一次性、本地专用脚本放 `tmp/` 或 `/tmp`。 | `tests/python/global/test_documented_commands.py` |
| 符号链接 | 绝不让符号链接进入发布树。Agent 安装器对符号链接的处理不一致，且有一个会**静默丢数据**（有的会解引用，有的保留，有的无错丢弃）。 | `check-builds.sh` |
| 文档纪律 | 行为/命令/布局变了就更新相关 markdown，但**不要膨胀 `AGENTS.md`**；它只放持久的仓库级规则与指针。**README 持有法律，每条法律约束的机制在一条链接之外，README 点名那条链接——读 README，然后跟着那一条链接走，不要遍历树。** | — |
| 搜索纪律 | 用路径定向的搜索、校验与 `git status`；除非任务需要，避免对生成的 CAD 产物做大范围扫描。 | — |

**关键文档指针**（「读 README，再跟一条链接」）：

| 包 | README 之后的下一跳 |
|---|---|
| `packages/cadgen/` | `STORE.md`（store 契约，分节带目录）、`SNAPSHOTS.md`（快照 `--debug` 计时） |
| `packages/core/docs/` | `render-pipeline.md`、`resource-ownership.md`、`tube-deformation.md`、`workspace-resources.md` |
| `packages/ui/docs/` | `settings-ui.md`（任何设置控件的 **BINDING**）、`render-types.md`、`render-mode.md`、`lod.md`、`storage.md`、`backend.md`、`viewer-host.md`、`cad-renderer.md`、`drawing.md`、`feature-detection.md`、`file-viewer.md`、`renderers.md`、`view-updates.md` |
| `apps/web/docs/` | `backend.md`、`shell.md`、`storage.md` |

---

## 6. 环境与依赖

- **Python 地板**：3.11+（`packages/cadgen/pyproject.toml` 的 `requires-python`）。README 徽章写 Python 3.11+。
- **Node.js**：20+（README 徽章）；CONTRIBUTING 建议开发装 Node.js 22。
- **CAD 内核**：`build123d` **0.11**（徽章标注 0.11）+ `cadquery-ocp-novtk`（OpenCASCADE **7.9** 绑定）。
- **cadgen 自身运行时依赖**：`build123d`、`cadquery-ocp-novtk`、`ezdxf`、`shapely`。
- **开发依赖**（`requirements-dev.txt`）：`--editable ./packages/cadgen`、`ziglang==0.16.0`（编译原生文件追踪器）、`playwright`（快照 extra）、`rtree`+`scipy`（`skills/dfam-check/requirements.txt` 用）、`networkx`、`lxml`、`pytest`、`trimesh`。
- **开发安装顺序很关键**：先装 `requirements-dev.txt`，**绝不要单独装某个 skill 的 `requirements.txt`**——那会从 PyPI 拉上一个发布版而不是 checkout。装完 dev 后**必须跑一次 `scripts/bundle/bundle.sh`**，否则 mesh 导出、DXF 预览、快照与打包版查看器没有可执行的运行时。
- **Windows 11 Smart App Control 陷阱**：`cad`/`dxf`/`urdf`/`srdf`/`sdf` 背后的 CAD 内核是 `OCP`（OpenCascade 的 Python 绑定），其 wheel 带一个**未签名原生模块**。Windows 11 的 Smart App Control 会阻止未签名原生代码，于是每个 `cadgen` 命令与 `import build123d` 都失败于 `ImportError: DLL load failed while importing OCP`，事件查看器在 `CodeIntegrity › Operational` 记 **Event ID 3077**。`cadgen doctor` 会点名这件事。Smart App Control **没有单应用例外**：要么关掉（设置 › 隐私和安全性 › Windows 安全中心 › 应用和浏览器控制 › Smart App Control），要么在 WSL 下跑 CAD 技能。

---

## 7. 命令地图

### cadgen 动词（按格式）

```
step   compile · build · snapshot
stl    3mf    glb          build · snapshot
dxf                        snapshot
urdf   sdf                 validate · snapshot
srdf                       validate
cadgen snapshot <TARGET>   # 按后缀路由任意格式
```

### cadgen 状态与启动命令（刻意在镜像模式之外）

```
cadgen store    [why|gc]           # store 状态与解释
cadgen daemon   [status]           # 构建池状态
cadgen doctor   <skill-dir>        # 校验已装 cadgen 与该 skill 的 pin 是否一致、CAD 内核是否可加载
cadgen viewer   [list|stop]        # CAD 查看器启动器与实例管理
cadgen mcp                         # agent 宿主启动的 MCP App 服务器
```

> `cadgen step compile` 是**内部工具**：skill 从不教它——门会按需编译文档缺失的树。
> `python -m cadgen.cli` 是 `cadgen` 的**与 PATH 无关的等价写法**。

### 仓库命令

```bash
# 代码测试：JS → Python → policy
scripts/test/test.sh

# 定向 runner
scripts/test/test-js.sh      [--select core|ui|web|mcp|all]
scripts/test/test-python.sh  [--select cadgen|viewer|skills|all] [--print-weights] [--keep-going]
scripts/test/test-docs.sh
scripts/test/test-global.sh
scripts/test/test-installed.sh        # 把 cadgen 打成 wheel、pip 装、在仓库外目录跑
scripts/test/test-viewer-browser.sh   # 唯一的浏览器门（格式与相机契约）
scripts/test/test-viewer-launch.sh    # 按 skill 文档教的那条命令启动查看器并确认它有响应

# 打包运行时：构建 + 断言每个必需输出都在
scripts/bundle/bundle.sh --check

# 版本与打包
scripts/release/check-version.sh
scripts/release/check-wheel-contents.sh

# 边界检查
npm run check:boundaries     # check-dependencies.mjs + check-kit-boundaries.mjs

# 工作区构建
npm run build:packages       # @cad-core 然后 @cad-ui
npm run build:web
npm run build:docs
npm run build:mcp
npm run dev:web
npm run dev:docs

# 查看器与共享包测试（Viewer 是两种语言：npm run test 只覆盖客户端）
npm --prefix packages/core test
npm --prefix packages/ui test
npm --prefix apps/web run test
npm --prefix apps/web run build
npm --prefix apps/docs run check
```

**npm workspaces 声明**（根 `package.json`）：`packages/core`、`packages/ui`、`apps/web`、`apps/mcp`、`apps/docs`。
> 口径提示：「有几个 workspace」按 `apps/` + `packages/` 目录数只是**下限**（= 5 个里有 4 个 packages/apps 加 1 个 apps/docs，共 5）；权威口径是根 `package.json` 的 `workspaces` 数组；按 `test` 脚本串联数统计会**漏掉**未挂测试的包。三个数不一致是正常的，引用时必须带口径。

---

## 8. 关键路径速查

| 路径 | 是什么 |
|---|---|
| `skills/<skill>/SKILL.md` | 单个 skill 的智能体指令（何时用、用哪条命令、什么算通过） |
| `skills/<skill>/references/*.md` | 该 skill 的领域知识分册 |
| `skills/<skill>/scripts/*.py` | 该 skill 的测量/工具脚本（薄入口，不含引擎） |
| `skills/<skill>/requirements.txt` | 固定 `cadgen==<VERSION>` |
| `skills/<skill>/agents/openai.yaml` | 该 skill 的宿主 agent 配置 |
| `skills/<skill>/LICENSE` | 该 skill 的许可 |
| `packages/cadgen/README.md` | **18 条铁律** |
| `packages/cadgen/STORE.md` | store 契约（分节、带目录） |
| `packages/cadgen/SNAPSHOTS.md` | 快照语义与 `--debug` 计时 |
| `packages/cadgen/pyproject.toml` | Python 地板与依赖的唯一声明处 |
| `packages/cadgen/native/filetrace.c` | 原生文件追踪器（每个构建加载，用来观察它读了什么） |
| `packages/cadgen/src/cadgen/_runtime/` | **构建产物、gitignored、绝不提交**：打包的 JS 运行时 + 查看器客户端 + 原生追踪器 |
| `packages/core/README.md` | `@cad-core` 边界与法律 |
| `packages/ui/README.md` | `@cad-ui` 边界与法律 |
| `apps/web/README.md` | 查看器的宿主侧 playbook（启动器契约、端口、`--new`、dev vs prod） |
| `apps/docs/README.md` | 文档站 |
| `AGENTS.md` | 仓库级持久规则与指针（刻意保持短） |
| `CONTRIBUTING.md` | 开发工作流、CI、发布、边界（44 KB / 889 行） |
| `VERSION` | 唯一权威版本号 |
| `models/README.md` | 样例语料地图 |
| `tests/python/global/` | 37 个「仓库法律」政策门 |
| `scripts/README.md` | 持久仓库命令索引 |

---

## 9. 编排角色自用：架构判定的四个不变量

任何改动进这套系统前，先问这四个问题。任一为「否」就是架构级错误，不是实现细节：

1. **生成文件还独立吗？** 删掉全部 `.py` 后，产物还能渲染与测量吗？
2. **单向依赖还成立吗？** 有没有新增反向边（ui → core 之外、app → app、skill → skill）？
3. **只有一张脸吗？** 新能力是不是同时在三张脸（装饰器 / 公开函数 / 生成的 CLI）上同名出现？有没有偷偷加同义词？
4. **失败还大声吗？** 有没有任何路径在 exit 0 下产出"貌似正确"的东西？
