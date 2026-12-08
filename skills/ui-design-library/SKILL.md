---
name: ui-design-library
version: 1.0.0
display_name: UI设计技能库
display_name_en: UI Design Library
description: UI 设计技能库——UI polish、动画与设计工程的复合技能包，提炼自 Emil Kowalski（Vercel/Linear 前设计工程师）的 13 个专家技能。This skill should be used when building or polishing user interfaces, creating or reviewing animations and motion, making a web app feel native on mobile, working with React toast/animation libraries, picking UI libraries, prototyping multiple UI variants, reverse-looking-up animation terminology, or writing modern Swift. 覆盖场景：给界面加动效、评审动画质量、审计全代码库动效、iOS/Apple 风格设计、移动端原生手感修复、Sonner toast 使用、UI 库选型、多方案原型对比、动画术语查询、Swift 现代写法。包含路由器式工作流，按任务意图加载 references/ 下对应专家模块。
description_zh: 面向设计师和工程师的 UI 打磨与动效技能库，提炼自 Emil Kowalski（Vercel/Linear 前设计工程师）的 13 个专家技能。覆盖动画构建与评审、全代码库动效审计、Apple 风格界面设计、移动端原生手感修复、UI 库选型、多方案原型对比、动画术语反查、Sonner toast 使用与现代 Swift 写法等场景。
description_en: A UI polish and motion skill library distilled from 13 expert skills by Emil Kowalski (former design engineer at Vercel and Linear). Covers building and reviewing animations, codebase-wide motion audits, Apple-style interface design, mobile-native web feel, UI library selection, multi-variant prototyping, animation terminology lookup, Sonner toast usage, and modern Swift.
---

# UI 设计技能库（UI Design Library）

一套面向设计师和工程师的 UI 打磨与动效技能合集，来源：[emilkowalski/skills](https://github.com/emilkowalski/skills)（MIT License，版权所有 © Emil Kowalski）。这些技能浓缩了作者在 Vercel 和 Linear 的多年一线经验，核心信念是：**Agent 缺的不是知识，而是品味（taste）**——比如给入场动画配了 `ease-in` 而不是 `ease-out`、用实线边框而不是半透明阴影。这些小错的累积决定了界面是惊艳还是平庸。

## 工作流：路由到正确的模块

13 个专家模块平铺存放在 `references/` 下（命名格式：`<模块名>.md`，辅助文件为 `<模块名>-<文件名>.md`）。收到任务后，先按下面的路由表匹配意图，再读取对应模块文件并**严格遵循其内部工作流**执行。每个模块自带决策顺序、参数值和反模式清单，以模块内容为准。

| 用户意图 / 任务 | 主模块（references/ 下） | 辅助文件（需要时一并加载） |
|---|---|---|
| 从零给某组件/界面做动画（"加个动效""让它活起来""做个转场"） | `animate.md` | `animate-RECIPES.md` |
| React Native / Expo 动画、手势、sheet、触感反馈 | `animate-expo.md` | `animate-expo-RECIPES.md` |
| 严格评审已有动画代码的质量（"帮我看看这个动画行不行"） | `review-animations.md` | `review-animations-STANDARDS.md` |
| 审计整个代码库的动效并产出优先级改进计划 | `improve-animations.md` | `improve-animations-AUDIT.md`、`improve-animations-PLAN-TEMPLATE.md` |
| 找出哪里值得加动效、哪里不该加（只提案，不实现） | `find-animation-opportunities.md` | — |
| 用户描述了一个效果但说不出名字（"弹一下的那个""iOS 橡皮筋"） | `animation-vocabulary.md` | — |
| 苹果/iOS 风格界面：手势驱动 UI、弹簧动效、毛玻璃材质、排版 | `apple-design.md` | — |
| Web 应用在手机上要有原生 App 手感（100vh、hover 粘滞、安全区等） | `mobile-native.md` | — |
| UI polish 通用方法论：组件设计、细节决策（Emil 设计工程哲学总纲） | `emil-design-eng.md` | — |
| 为前端任务挑选靠谱的第三方库（toast、图表、命令面板等） | `pick-ui-library.md` | — |
| 一次生成多个不同的 UI 方案供用户对比挑选 | `prototype.md` | `prototype-PICKER.md` |
| 使用/排障 Sonner（React toast 库） | `ask-sonner.md` | `ask-sonner-API.md` |
| 编写/评审/迁移现代 Swift（Swift 6 并发、值类型、泛型等） | `write-swift.md` | — |

匹配规则：

1. **单任务单模块**：命中一行就只加载该行主模块；仅当任务需要配方/标准/模板时才加载对应辅助文件。不要一次性读全部模块。
2. **组合任务**：例如"审计并修复动画"先走 `improve-animations`（产出计划），执行阶段再按计划逐项走 `animate`。
3. **意图模糊时**：默认入口是 `emil-design-eng.md`（总纲），读完再决定是否深入具体模块。
4. **规则冲突时**：具体模块的规则优先于本文件。

## 快速常识（不必读模块就能用的核心结论）

以下是从模块中提炼的最高频结论，适用于快速问答；涉及具体实现时仍应加载对应模块获取完整参数和反模式：

- **动效属性**：只动画 `transform` 和 `opacity`，其余属性（width/top/left 等）触发重排，一律避免。
- **缓动方向**：入场用 `ease-out`（快速出现、柔和减速），退场用 `ease-in`，位移类用线性或弹簧。
- **弹簧参数**：界面过渡用临界阻尼（damping ≈ 1.0，response 0.3–0.4s）；回弹（bounce ≈ 0.8）只保留给动量驱动的手势。
- **可打断性**：所有动画必须可打断、可从当前屏幕值重新定向，永远不要让动画从头重放。
- **反馈时机**：按压反馈在 pointer-down 瞬间给出，不要等 click/抬起；拖拽过程 UI 1:1 跟手。
- **克制原则**：如果一个动效讲不出存在的理由（引导注意、维持空间连续性、提供反馈），就删掉它。

## 无障碍底线（所有模块通用）

无论加载哪个模块，产出的代码必须包含：

- `prefers-reduced-motion` 降级（关闭或简化动效）
- `prefers-reduced-transparency` / `prefers-contrast` 对应处理（涉及材质时）
- 动效不承载唯一信息（色弱、前庭障碍用户也能理解界面）

## 交付要求

- 产出单文件自包含 HTML 原型时：内联 CSS/JS，无构建步骤，可直接双击打开。
- 引用具体数值（时长、弹簧参数、缓动曲线）时，以所加载模块内给出的值为准，不要自行编造。
- 改动现有代码时，遵循所加载模块声明的只读/可写边界（如 `find-animation-opportunities` 与 `improve-animations` 只做提案，不直接改源码）。
