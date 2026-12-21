# Unity + LLM NPC Demo

用自然语言驱动 Unity 场景里的 NPC：LLM 把玩家的话解析成结构化指令（`move` / `look_at` / `set`），NPC 在预设的**语义锚点**上行动。

场景：深夜卧室，两幕（侍寝 → 唤醒）。女仆会魔法，但关灯 / 窗帘 / 更衣走显式的 `set` 状态指令，不靠"魔法"兜底。

这份 demo 不证明"Unity 年限"——目标 JD 的任职要求里没有引擎锁定，引擎只出现在加分项。主叙事是**运行时**：玩家用自然语言指挥 NPC（Link Start 直系）；打磨阶段再加一段 30 秒"策划视角"（用 `move` + `look_at` + `set` 演一句话语义布点），两种讲法共用同一套实现。它要证明的是三件事：

1. **引擎基本原理**能落成看得见的结果：渲染（URP 实时光 + Bloom）、动画（Animator 状态机 + 转身插值）、物理（CharacterController 碰撞）。
2. **LLM 能安全地驱动真实管线**：结构化输出 + 结构校验 + 失败重试，不是把模型输出直接丢给场景。
3. **内容生产入口的演示**：语义布点（JD 原话）——同一套 `move` / `look_at` / `set`，换个讲法就是"策划一句话布点"；公寓灯具是场景内固定资产，用 `set light` 切换，不做实体生成。

差异点：**不是对话树**——输入无界，动作用结构化指令驱动场景；录屏会演 5 个"查表做不到"的镜头。

## 演示视频

[1080p 一镜到底演示（约 6 分钟）](https://github.com/Mew-2/Unity-npc-demo/releases/download/v1.0-demo/unity-npc-demo-1080p.mp4)

> 视频放在 GitHub Release，不占仓库体积。

## 开发方式

本项目由 **Mew-2** 与 AI 编程助手结对完成：**鲸蕙**（公司机 DeepSeek）、**鲸若**（自机 DeepSeek）；**月铃**（公司机 Kimi）、**月谣**（自机 Kimi）。AI 负责初稿、脚本与排错，Mew-2 负责需求、验收、场景/锚点、调试现场与最终取舍。每个模块的归属、用户改动与 3 问自测记录见 [docs/OWNERSHIP.md](docs/OWNERSHIP.md)。

## 考纲对齐

| JD 条目 | 对应实现 | 状态 |
|---|---|---|
| 职责1：AI 内容生产平台；NPC 生成与语义布点 | 6 个命名语义锚点 + 锚点图；一句话语义布点（预置 NPC） | v1（语义布点） |
| 职责2：Agent 核心（规划/记忆/工具调用/多轮/评测闭环） | 命令序列 = 规划；结构化指令 = 工具调用；多轮上下文；校验 + 重试 = 最小闭环 | v1（长期记忆由桌宠项目背书） |
| 职责3：与策划/美术协作，把 AI 能力产品化成工具 | 录屏按"策划视角"：意图 → 结构化操作 → 场景变化 + 校验反馈 | v1（叙事） |
| 职责4：预研 AI×内容生产前沿 | 不做 | v2 |
| 要求1：Python / TS / C++ 至少一门 | 服务端 Python（FastAPI） | v1 |
| 要求2：Agent 编排、工具调用、记忆工程实战 | 既有桌宠（ReAct + 双层记忆 + RAG）+ 本 demo | v1 |
| 要求3：引擎基本原理（渲染/动画/物理） | URP 光照与后处理；Animator；碰撞；LLM→JSON→执行→日志 | v1 |
| 要求4：独立落地项目，非 API 简单调用 | 编排 + 校验 + 重试 + 回放 + 日志 | v1（解说） |
| 加分2：Unity 原型搭建 | 本仓库 | v1 |
| 加分5：公开可演示的 Agent/工具作品 | 公开仓库 + demo + 录屏 | v1 |

加分1/3/4/6（TA、引擎 C++、后训练、深度体验）没有，不写进 demo。

- 当前状态：v1 已完成，演示视频见上方 Release；v1.1 补齐 NPC 世界状态同步（灯 / 窗帘 / 时间）与动作历史，建立状态与动作回归，修复“保持开灯”被错误执行为关灯的问题；默认模型已切为 `deepseek-flash`，提示词仅保留必要约束（[docs/HANDOFF.md](docs/HANDOFF.md)）
- 行为契约：[server/schema.py](server/schema.py)、[server/validator.py](server/validator.py)、[server/prompt.py](server/prompt.py)、[server/tests](server/tests/)。

## 结构

| 目录 | 内容 |
|---|---|
| `DawnAndDusk/` | Unity 2022.3 LTS 工程 |
| `server/` | FastAPI 编排服务 |
| `docs/` | 交接、资产与归属记录 |

运行、检查与交接见 [docs/HANDOFF.md](docs/HANDOFF.md)；开发归属与三问记录见 [docs/OWNERSHIP.md](docs/OWNERSHIP.md)。
