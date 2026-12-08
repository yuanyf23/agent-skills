# 05 · 运行时、查看器与发布

覆盖：**`cadgen` Python 分发**（引擎 + CLI + store + daemon + viewer 服务端 + MCP 服务端）、**前端三包**（core / ui / web）与 **apps/mcp**、**发布流水线**、**CI 与测试体系**。

> 18 条设计铁律的完整条文见 [01-architecture.md](01-architecture.md)。本篇讲**机制与工程事实**。

---

## 1. `cadgen` 的定位与边界

- **是什么**：唯一的已发布分发（一个 PyPI 包）。把 CAD 源变成文档、文档变成派生状态、派生状态变成像素与网格。
- **承载**：Python 引擎（`src/cadgen/`）+ **它执行的、非 Python 的东西**（`src/cadgen/_runtime/`：共享 JS 运行时、CAD Viewer 的客户端、原生文件追踪器每平台一个库）。
- **PURPOSE**：模型执行、store、文档装配、运动学、导出、校验、检查、快照、**热守护进程及其构建池**、CAD Viewer（`cadgen viewer`：架在已构建客户端上的本地 HTTP 服务，一实例一目录）、以及"智能体聊天旁边的 CAD"（`cadgen mcp`：宿主启动的 MCP App 服务，复用 viewer 自己的路由）。
- **MAY DEPEND ON**：它声明的 Python 生态（OCP/build123d **惰性**，绝不在命名空间导入期加载）+ 打包进去的运行时。**绝不依赖 app 代码，运行时绝不依赖 JS 源码。**
- **DEPENDED ON BY**：**每个 skill**（作为钉死版本的已安装分发）。CAD Viewer 不是依赖者而是**它的一部分**。

**ships-alone 律（第 15 条）**：已安装的分发就是整个世界——Python 引擎 + 打包的 `_runtime/` + 这份文档；**它必须能在构建它的仓库消失后照常工作**，其 markdown 也必须这么写（不得引用包外任何东西）。
*压力测试*：包内 markdown 的每一句话，对只跑过 `pip install cadgen` 的人都必须为真且可执行。

---

## 2. 包结构（`src/cadgen/`）

```
src/cadgen/
  <format>.py        # 公共命名空间：step, stl, threemf, glb, dxf, urdf, srdf, sdf —— 各自绑定其动词
  authoring.py       # @step/@dxf/@stl/@glb/@threemf 装饰器；顶层调用即构建，函数体内调用即组合(惰性子件)
  kinematics.py      # 类型化 mate 词汇表（revolute/slider/cylindrical/fastened、couple、normalize）
  step_scene.py      # read_step 与 read_scene
  assembly.py        # label 工具 + 软弃用的 AssemblyHelper
  results.py         # 每个动词返回的类型化 Results（仅标准库）
  settings.py        # 用户设置：状态目录下的 settings.json，一功能一节，被所有 app 与 cadgen 版本共享
  analytics.py       # CAD app 的匿名使用计数（带同意；答案落在 settings.json 的 analytics 节）
  store/             # store（STORE.md）：objects, index, records, trees, closure, gate, materialize,
                     #   publish, lazy, gc, view
  cli/               # 生成的命令壳，一个 <format> <verb> 一个
  cli_tree.py        # 构建树输出到 stderr / JSONL 事件
  daemon/            # 构建池：executors(daemon + transient)、broker(job 槽位、合并)、
                     #   pool(worker/spares/extras)、jobs(账本)、server、worker、client、transport
  _internal/         # 引擎：generation 管线、tree builder、filetrace(构建打开的每个文件)、
                     #   FK(kinematics_fk/resolve)、mesh_export 账本、cli_from_function、
                     #   doors(按字节认文档)、source_sidecar、step_assemble/step_reemit
  viewer/            # CAD Viewer 服务端：launcher(main)、routes(http_app)、catalog(扫描器)、
                     #   所有 CAD 视图共享的模型库(recents)、
                     #   status(artifact_status: not compiled / compiling / compiled / failed)、
                     #   build_progress(守护进程 job 账本，经 socket 读)
  mcp/               # 给智能体宿主的 CAD：stdio JSON-RPC(protocol)、tools 与 launches(server)、
                     #   open views(views)、进程内复用 viewer 路由(tunnel)、roots、page(ui)、
                     #   给不渲染 MCP Apps 的宿主用的 CAD Viewer 链接(browser)
  _runtime/          # 【构建产物】浏览器快照渲染器、node builders、viewer 客户端、MCP app 页面
                     #   + 原生文件追踪器（每平台一个库）
                     #   打包 wheel 时产出，永不提交、永不手改
```

**规模口径**：顶层 `.py` **61 个**；子目录 `_internal/` 50 文件（48 py）、`cli/` 30、`store/` 24、`viewer/` 28（27 py）、`daemon/` 13、`mcp/` 10、`coordination/` 4。整包 **217 个 `.py`、63,003 行**（非空 54,075）。

### 2.1 动词表（Verbs by format）

| 格式 | 动词 |
|---|---|
| `step` | `compile` · `build` · `snapshot` |
| `stl` / `3mf` / `glb` | `build` · `snapshot` |
| `dxf` | `snapshot` |
| `urdf` / `sdf` | `validate` · `snapshot` |
| `srdf` | `validate` |

- `cadgen snapshot` 按后缀路由任意格式。
- `cadgen store | daemon | doctor` 是状态命令；`cadgen viewer [list|stop]` 是查看器启动器与实例管理；`cadgen mcp` 是宿主启动的服务——**这些刻意在镜像模式之外**。
- **`cadgen step compile` 是内部工具**：skill **从不教它**——门（doors）会按需编译文档缺失的树。

### 2.2 依赖与打包声明（`pyproject.toml`）

| 项 | 值 |
|---|---|
| 版本 | `0.7.11`（`VERSION` 单一事实源的镜像） |
| `requires-python` | `>=3.11`（分类器 3.11 / 3.12） |
| 依赖 | `build123d>=0.11.1,<0.12`、`cadquery-ocp-novtk>=7.9,<8`、`ezdxf`、`matplotlib`、`pillow`、`shapely` |
| extras | `snapshot = ["playwright"]` |
| console script | `cadgen = cadgen.cli:main` |
| package-data | `cadgen = ["py.typed","*.pyi","_runtime/**/*"]`；`"cadgen.viewer" = ["collation.json"]`；`"cadgen._internal" = ["*.mjs"]` |

**为什么 ezdxf / shapely 是直接依赖**：cadgen **自己** import 它们（ezdxf 用于读 DXF 做 `drawing_payload` 展平与 `drawing_checks` 事后校验；shapely 是 OCC 拒绝的退化 union 的 fallback）——**"没装的 fallback 不是 fallback"**。
**为什么 extras 只 gate 依赖不 gate 文件**：JS 运行时对所有人发布（小，且 skill 无法预知用户会走哪条命令）；Playwright 是"大安装 + 浏览器下载"，所以渲染是**可选**的。

---

## 3. store 契约（`STORE.md`）

**根目录：`~/.cache/cadgen`**（由 `CADGEN_CACHE_DIR` 可改）。

| 章节 | 内容 |
|---|---|
| §1 Vocabulary | 术语表 |
| §2 Layout | 布局；**两侧律（two-sides law）**；几何身份与版本 |
| §3 Tree and record | 树与记录的形状 |
| §4 The gate | **门**：决定一个模型到底要不要跑 |
| §5 Invariants | 不变量（含"每次读都被看见"） |
| §6 Link or component | 是 link 还是 component |
| §7 Concurrency | 并发 |
| §8 GC, eviction and the cap | 回收、淘汰与容量上限 |
| §9 The daemon | 守护进程 |
| §9a Lazy children | 惰性子件 |
| §9b Editing previews and explicit saves | 编辑预览与显式保存 |
| §10 Debugging | 调试 |
| §11 Never | 永不做的事 |

**两条根本法则**
- **store 只放派生结果**：内容寻址对象（模型结果树及其组件）+ 输入寻址索引项（每模型记录、document→tree 映射、bounds 与 tessellation 项）——**只能是从源与文档可推导的数据**。
  *压力测试*：store 里每样东西都必须 (a) 是某源/文档的纯函数、(b) 随时可安全删除、(c) 重跑模型即可重建。**丢掉一个条目若会丢信息，那信息就放错了地方。**
- **store 是源所蕴含的；边车是作者所表达的。**（The store is what the sources imply; the sidecar is what the author meant.）

**容量与回收**：`CADGEN_STORE_MAX` 默认 **20 GB**；守护进程空闲时**按最久未写优先淘汰**派生条目（mesh / surface / component / bounds / drawing），并清扫无人可达之物，**见到就退役旧版 cadgen 留下的索引种类**（`index/op`）。**record、document entry、output entry 永不淘汰**。`cadgen store gc` 手工做同样的事。
**版本宽容**：cadgen **从不评判它读不懂的东西**——新版 cadgen 在 **30 天内**写过的 store 就留给它；不认识的文件夹**永不触碰**。
**读永不写 store**；写入发现字节已存在就**认领**，所以删除无需协调：清扫保留已被 publish 认领的，竞争的读方会重新 miss 并重建。**store 正确性不需要锁协议**：原子写 + pin + publish 规则决定并发结果。
*压力测试*：建模型 + 快照；把 store 设为只读；再做一次——两次都成功，且 store 下什么都没变。

---

## 4. 快照机制（`SNAPSHOTS.md`）

章节：Display presets、Meshes and robot descriptions、Drawings、Requests and OUT、Section planes、Sizes、Diagnostics。

- 快照画的是 **CAD Viewer 自己的场景**（该格式的那一套）。
- **`--debug --json`** 会报告**每一个被计量的浏览器阶段**、各阶段覆盖什么，以及**哪些时长不得相加**。
- 视图/相机/截面/运动学/动画/视频等参数见 [02-modeling-and-drafting.md](02-modeling-and-drafting.md) §1.7。

---

## 5. CAD Viewer（`cadgen viewer`）

- 服务端模块：`launcher`（`main`）、`routes`（`http_app`）、`catalog`（扫描器）、模型库（`recents`，所有 CAD 视图共享）、`status`（`artifact_status`：**not compiled / compiling / compiled / failed**）、`build_progress`（守护进程 job 账本，经 socket 读）。
- **构建状态只报告"某文件的构建在跑/失败"，绝不报告它预览什么；查看器显示的是已保存的文件。**
- 暴露两个变更路由（与其他变更路由同一 host 与自定义 header 门禁）：
  - `POST /__cad/clipboard`：显式复制视口 PNG，**上限 20 MiB**，原生投递交给 `viewer/clipboard.py`；**永不读剪贴板**；不支持的桌面剪贴板环境返回错误。
  - `POST /__cad/sketches?name=`：接收**最多 20 MiB** 的 PNG（"画在人给的视图上的草图"），存到系统临时目录 `cadgen-sketches/<name-stem>-<sha256[:12]>.png`（**同一张图存两次是一个文件**，再存一次就变成最新），**只保留最新 64 个**（`viewer/sketches.py`），返回 `{"ok": true, "path": "<绝对路径>"}`。**这是暂存，不是状态。**

---

## 6. MCP（`cadgen mcp`）

模块分工：`protocol`（stdio JSON-RPC）、`server`（tools 与 launches）、`views`（打开的视图）、`tunnel`（**进程内**复用 viewer 路由）、`roots`、`ui`（页面）、`browser`（给**不渲染 MCP Apps** 的宿主用的 CAD Viewer 链接）。

宿主呈现的两种形态：**Codex 里的标签页**，以及**其他 MCP Apps 宿主里聊天中的查看器卡片**。

---

## 7. 前端与 app 的职责

| 包 / app | 职责 | 关键不变量 |
|---|---|---|
| `packages/core`（npm `@cad-core`） | **与框架无关**的 CAD 代码 | **格式无关的那一半**才允许被渲染器套件依赖 |
| `packages/ui`（npm `@cad-ui`） | 拥有**完整的 FileViewer** 与可注入件 | 渲染器套件（`renderers/kit`）**格式盲**：① 只 import 自己、共享 UI（primitives / lib / drawing / file-viewer 导航助手）与 core 的格式盲半边；**绝不 import 任何渲染器**；渲染器 import 套件，反向永不。② **文件格式或 STEP 装配概念不得出现在套件里**，代码与注释都算——"用格式名解释一个套件模块"的注释，就是该模块知道那个格式的第一个信号 |
| `apps/web`（npm `@cad-web`） | CAD Viewer 应用 | 分层单向：core → ui → apps |
| `apps/mcp`（npm `@cad-mcp`） | CAD app（MCP Apps）：`cadgen mcp` 服务的内容 | 有 `src/host` 宿主适配层 |
| `apps/docs`（npm `@cad-docs`） | 文档站 | 有独立的 brand / loading icon / 视觉系统 |

规模：`core` 303 个 JS/TS（81,086 行）；`ui` 533 个（69,922 行）；`web` 40 个（3,312 行）；`mcp` 21 个（1,986 行）；`docs` 35 个（3,029 行）。

**边界检查脚本**（`scripts/test/`）是这些不变量的执行者：`check-dependencies.mjs`（core/ui 导出面与依赖方向）、`check-kit-boundaries.mjs`（渲染器套件：导入规则 + 词汇规则，导出 `checkFileViewerBoundary` / `checkKitBoundaries` / `checkRendererSlices` / `checkSharedSceneBuilders` 与常量 `FILE_VIEWER_ROOT` / `HEADLESS_ENTRY` / `HEADLESS_SCENE` / `KIT_ROOT` / `RENDERERS_ROOT` / `SHARED_SCENE_PIECES`）。

---

## 8. 发布流水线

- **`VERSION` 是唯一事实来源**。普通开发 PR **不应**改 `VERSION`——发布版本保留给发布 PR，好让"仓库版本 / skill 的 pin / Git tag / 分发版本"四者一致。
- **构建产物只住在 wheel 里，永不进 git**：cadgen 执行的、非 Python 的一切（`cadgen/_runtime/node` 下的 Node builders 与快照浏览器 bundle）都在打包 wheel 时产出。
- **两个 workflow 管一次发布**：
  - `Prepare Release`（`release-prepare.yml`，手动）——把版本号 bump 成**一个 PR**。
  - `Publish Release`（`release-publish.yml`）——publish → deploy-docs → plugin-branch → tag-release。
- **plugin 分支**：`main` 对每个宿主都是可安装插件——根目录持有全部清单（`.claude-plugin/`、`.codex-plugin/`、`.cursor-plugin/`）与 MCP 配置。但有些目录只跟随 `plugin` 分支（每次发布一个 commit，树里**只有**插件：两个清单与图标、它们点名的 MCP 配置、`skills/`、`LICENSE`、README，每个指向树外文件的链接都指向发布 commit）。
- **OpenAI 插件提交**：门户 `https://platform.openai.com/plugins` **只有网页、没有 API**——所以发布侧只能把文件交给去提交的人。`Publish Release` 在**任何不可逆步骤之前**从发布 commit 构建该文件并挂到 GitHub Release 上。
- **彩排**：`build-test` 是长驻分支，唯一职责是**无副作用地**跑 `Publish Release`。
- **重发**：在 `main` 上手动 dispatch `Publish Release`。
- **重新部署文档**：`Deploy Docs`（`deploy-docs.yml`）不需要发布即可重部署，ref 默认 `main`。

**脚本清单（逐条）**

| 脚本 | 作用 |
|---|---|
| `scripts/release/bump-version.sh` | 改 `VERSION`（支持 part / set-version / dry-run / incremented-from） |
| `scripts/release/check-pr-version.sh` | 用 `merge-base` 判断本 PR 是否改了 `VERSION`（排除继承来的发布） |
| `scripts/release/check-version.sh` | 断言 `VERSION` 合法，且**每个 skill 的 `requirements.txt` 都恰好钉到这个版本** |
| `scripts/release/pin-cadgen-requirements.sh` | 把每个 skill 的 cadgen 依赖盖成 `cadgen==<VERSION>` |
| `scripts/release/sync-version.mjs` | 把 `VERSION` 同步进各 `package.json` / `package-lock.json` / `pyproject.toml` |
| `scripts/release/check-wheel-contents.sh` | 从干净临时副本构建 wheel，断言**每个打包运行时文件都在** |
| `scripts/release/wheel_contents.py` | 暂存干净 wheel 构建并按源码核对打包运行时 |
| `scripts/release/plugin_branch.py` | 构建、检查并提交 plugin 分支的树 |
| `scripts/release/plugin_zip.py` | 构建 OpenAI 门户能干净上传的插件 ZIP 并检查 |
| `scripts/release/publish-github-release.sh` | 发 GitHub Release（dry-run / draft / target-ref / assets） |
| `scripts/release/release-tags.sh` | tag 命名共享逻辑：**0.5.0 起为 `v<VERSION>`**；之前是裸 tag（`0.4.28`），两者都永久，比较必须按**版本**而非 tag 字符串 |
| `scripts/bundle/bundle.sh` | 打包入口（`--check` 比对生成字节） |
| `scripts/bundle/cadgen-runtime.sh` | 把 cadgen 的非 Python 运行时**构建进包内**（`_runtime/`）：Node builders、无头浏览器 bundle、viewer 客户端、MCP app 页面、原生文件追踪器 |
| `scripts/install/install-skills.sh` / `uninstall-skills.sh` | 按 `scripts/utils/list-skills.sh` 枚举并安装/卸载 skill |
| `scripts/install/claude-dev-server.sh` | 把本 checkout 的 `cadgen mcp` 装成 Claude Desktop 的开发 CAD 服务 `cad-dev` |
| `scripts/install/codex-dev-plugin.sh` | 把本 checkout 装成 Codex 的开发 CAD 插件（市场名 `<vendor>-dev`） |
| `scripts/build/library.mjs` | 用 esbuild 构建库（core/ui） |
| `scripts/github-workflows/check-builds.sh` | 检查构建产物与 bundle |
| `scripts/github-workflows/deploy-vercel-app.sh` | 部署 docs/web 到 Vercel |

**仓库设置**：`main` 要求 PR 通过**八项**稳定状态检查——`Version Check`、`cadgen (Linux)`、`cadgen (Windows)`、`core-js`、`web`、`skills`、`docs`、`packaging`。

---

## 9. CI 工作流（4 个）

| workflow | 名称 | 触发 | job |
|---|---|---|---|
| `test.yml` | Test | `workflow_dispatch` / `pull_request` / `push` | `changes`（变更路径）、`version`（Version Check）、`cadgen-linux`、`cadgen-windows`、`core-js`、`web`、`mcp`、`skills`、`docs`、`packaging` |
| `release-prepare.yml` | Prepare Release | `workflow_dispatch` | `release-pr`（Release PR） |
| `release-publish.yml` | Publish Release | `push` / `workflow_dispatch` | `publish` → `deploy-docs` / `plugin-branch` / `tag-release` |
| `deploy-docs.yml` | Deploy Docs | `workflow_dispatch` / `workflow_call` | `deploy`（Deploy docs app） |

`test.yml` 的要点：**按依赖图选活**——每个 job 只安装它那部分 npm workspaces；`cadgen-linux` / `cadgen-windows` 只在 `cadgen` / `core` / `infra` 变更时跑；Python 与两套 Playwright 浏览器安装由复合 action `.github/actions/setup-deps` 统一提供。并发组：`test-${{ github.ref }}`，PR 上 `cancel-in-progress: true`。

---

## 10. 测试体系

| 层 | 口径 |
|---|---|
| `tests/python/global/` | **策略门（policy gates）**：守护仓库的设计铁律。约 **37 个**模块，文件名本身就是"仓库法律"的清单 |
| `tests/python/packages/cadgen/` | cadgen 包套件（含 CAD Viewer 后端），约占 Python 测试时间的 **92%** |
| `tests/python/skills/` | 每个 skill 自己的套件 |
| `tests/browser` / `test-viewer-browser.sh` | 查看器的**格式与相机契约**的单一浏览器门 |

- 合计 `tests/python`：**260 个 `.py`、66,376 行**（非空 56,073）。
- **测试必须自包含**：**不得读取、枚举、构建或 import 仓库 `models/` 里的样例模型**——要自己生成。
- runner：`scripts/test/test-python.sh [--keep-going] [--select cadgen|viewer|skills|all]`（默认 `all` = cadgen + skills）；`scripts/test/test-js.sh [--select core|ui|web|mcp|all]`；`scripts/test/test-global.sh`；`scripts/test/test.sh` = js → python → global。
- 专项门：`test-installed.sh`（**像用户那样**：构建 wheel、pip 安装、在仓库外的目录里跑——专抓"本地全过、装完就崩"的 package-data 缺失 / 裸 specifier / 相邻目录侥幸解析）、`test-viewer-launch.sh`（**照 skill 文档里那条命令真的启动查看器**——`npm start` 曾在 0.4.0–0.4.18 一直坏着，因为没有任何测试执行过 skill 唯一记录的那条命令）、`test-docs.sh`（`npm --prefix apps/docs run check`）。
- 辅助：`scripts/test/unittest_files.py`（按点分路径逐个 import 测试文件，把 import 失败变成一条以全名命名的失败测试）、`scripts/test/time-python.sh` + `time_module.py`（**手工**，CI 不调；按 wall clock 排模块，是查臃肿的起点）。

---

## 11. 命令清单（逐条）

**cadgen 动词**
```
cadgen <format> <verb> ...        # 见 §2.1 动词表
cadgen snapshot <target> <out>    # 按后缀路由任意格式
cadgen store why|forget|gc|info
cadgen daemon status
cadgen doctor <skill-dir>
cadgen viewer [list|stop] --host 127.0.0.1 --json --detach
cadgen mcp
python -m cadgen.cli <verb>
```

**仓库开发命令**
```bash
# 测试
scripts/test/test.sh                       # js → python → global
scripts/test/test-js.sh --select core|ui|web|mcp|all
scripts/test/test-python.sh --select cadgen|viewer|skills|all [--keep-going] [--print-weights]
scripts/test/test-global.sh
scripts/test/test-installed.sh
scripts/test/test-viewer-browser.sh
scripts/test/test-viewer-launch.sh
scripts/test/time-python.sh [parallel N]
scripts/test/unittest_files.py <repo top> <test file...>

# 打包与发布
scripts/bundle/bundle.sh
scripts/bundle/bundle.sh --check
scripts/release/bump-version.sh
scripts/release/check-version.sh [--incremented-from REF]
scripts/release/check-pr-version.sh <base-ref> <head-ref> <head-sha>
scripts/release/pin-cadgen-requirements.sh
node scripts/release/sync-version.mjs
scripts/release/check-wheel-contents.sh
python scripts/release/wheel_contents.py
python scripts/release/plugin_branch.py
python scripts/release/plugin_zip.py
scripts/release/publish-github-release.sh

# 安装 / 开发宿主
scripts/install/install-skills.sh
scripts/install/uninstall-skills.sh
scripts/install/claude-dev-server.sh
scripts/install/codex-dev-plugin.sh
```

**环境**：Python **3.11+**；Node.js **22**。`requirements-dev.txt` 会安装 `packages/` 下的源码包与 skill 运行时的少量 Python extras。**本地开发应把 skill 目录软链进智能体，不要复制**（软链让编辑保持单一来源）。
**注意**：安装 skill 的 `requirements.txt` 会从 PyPI 取**上一个发布版**；本地开发请装 `requirements-dev.txt`。

---

## 12. 关键路径（相对仓库根）

```
packages/cadgen/README.md            # LAWS（18 条）
packages/cadgen/STORE.md             # store 契约（§1–§11）
packages/cadgen/SNAPSHOTS.md         # 快照机制
packages/cadgen/pyproject.toml       # 依赖 / extras / package-data / console script
packages/cadgen/src/cadgen/          # 引擎（61 顶层 .py + 7 子目录）
packages/core/README.md ; packages/core/docs/*.md
packages/ui/README.md   ; packages/ui/docs/*.md      # 11 篇，含 viewer-host/settings-ui/render-types/lod/storage/backend
apps/web/README.md      ; apps/web/docs/{backend,shell,storage}.md
apps/mcp/README.md
apps/docs/README.md
scripts/README.md
CONTRIBUTING.md
.github/workflows/{test,release-prepare,release-publish,deploy-docs}.yml
.github/actions/setup-deps/action.yml
scripts/release/* ; scripts/bundle/* ; scripts/install/* ; scripts/test/*
tests/python/{global,packages/cadgen,skills}/
```
