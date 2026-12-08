# Agent Skills

[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

一组可直接装载进智能体（WorkBuddy / Codex / Claude 等支持 Agent Skills 的运行时）的技能包，每个都来自真实工作场景里反复踩坑后的固化产物。

技能不是提示词模板，而是**带可执行脚本、参考文档与硬性约束的作业手册**：给智能体一套明确的执行路径，让它在该停的地方停、该核的地方核。

## 技能清单

| 技能 | 解决什么问题 | 规模 | 触发示例 |
| --- | --- | --- | --- |
| [`caxa-company-drawing`](skills/caxa-company-drawing/) | 用 Python 参数化画出 DXF，转成 CAXA 电子图板原生 `.exb`：A4 竖放公司图框/标题栏（会签栏、密级格、技术要求块）、三视图 + 国标尺寸标注、CXGDT 国标长仿宋、标题栏逐格居中 | 17 文件 / 348 KB | "按公司图框出一张 A4 竖放的零件图"、"把这张图转成 exb" |
| [`cad-agent-skills`](skills/cad-agent-skills/) | 把"从需求到能加工"拆成一条专家团流水线：参数化建模 → 工程图 → 钣金展开 DXF → DFM 评审 → 切片派发 → 标准件选型 → URDF/SRDF/SDF → 运行时与发布 | 16 文件 / 232 KB | "我有个零件要从需求做到能加工"、"写一个六轴机械臂的 URDF" |
| [`ui-design-library`](skills/ui-design-library/) | UI 打磨与动效：动效构建与评审、全库动效审计、Apple 风格界面、移动端原生手感、toast/动画库选型、多方案原型对比 | 23 文件 / 309 KB | "给这个页面加动效"、"评审一下我的动画" |
| [`self-improving-agent`](skills/self-improving-agent/) | 把纠正、错误、成功经验沉淀成可复用记录，让下一轮少犯同样的错 | 3 文件 / 6 KB | "把这次的教训记下来"、"复盘一下刚才哪里做错了" |
| [`skill-vetter-oc`](skills/skill-vetter-oc/) | 技能安全审查：装第三方技能前扫一遍可疑指令、越权读取、隐蔽外发 | 2 文件 / 5 KB | "这个技能安全吗"、"审一下这个 skill" |

## 安装

技能就是目录，放到运行时会扫描的位置即可。

**用户级**（对所有项目生效）：

```bash
git clone https://github.com/yuanyf23/agent-skills.git
cp -r agent-skills/skills/* ~/.workbuddy/skills/     # WorkBuddy
cp -r agent-skills/skills/* ~/.codex/skills/         # Codex
```

**项目级**（只对当前仓库生效）：

```bash
mkdir -p .workbuddy/skills
cp -r agent-skills/skills/cad-agent-skills .workbuddy/skills/
```

装完重开一个会话，技能才会被索引。

只想要其中一个，就单独拷那个目录——**所有技能都是自包含的**，不共享依赖。

## 一个技能长什么样

```
skills/<skill-name>/
├── SKILL.md            # 入口：YAML frontmatter(name/description) + 执行主线
├── references/         # 细节文档，按需加载，不占常驻上下文
│   ├── 01-xxx.md
│   └── role-0x-xxx.md  # 专家团型技能按角色拆文件
├── scripts/            # 可直接运行的脚本（Python / PowerShell）
└── assets/             # 底稿、模板、字号表等静态资源
```

`SKILL.md` 的 `description` 决定**何时触发**，所以它写得像"使用条件"而不是"功能简介"——写清触发词、适用场景、以及不该触发的边界。

## 设计原则

1. **触发条件写在 description 里**，不写在正文里。正文再详细，进不来也没用。
2. **渐进披露**：SKILL.md 只留主线与硬性约束，长尾细节下沉到 `references/`，需要时才读。
3. **能跑的就写成脚本**，不要用自然语言描述一遍让模型现场发挥——同一个图框，靠描述画十次十个样。
4. **踩过的坑必须写进文档**，并且写成"错误现象 → 原因 → 正确做法"三段式，不留给下一个人重踩。
5. **自包含**：技能之间不互相 import，复制单个目录就能用。

## 许可

以 [MIT License](LICENSE) 发布。

其中 `ui-design-library` 是对 Emil Kowalski 公开发布的 13 个设计工程技能的整理与再组织，如需引用请一并遵守原作者许可；若原作者有异议，会立即下架该目录。

## 反馈

- Bug / 需求：[Issues](../../issues)
- 新增技能：提 PR，附一个真实使用场景说明它解决什么问题
