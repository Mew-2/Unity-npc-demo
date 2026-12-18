# 交接：实时可用

> 最后更新：2026-12-18 ｜ 对应 commit：以 `git log -1` 为准
> 下次先做：v1 已收工；后续只做可选增强（对话站位 / NavMeshObstacle / 跨房间锚点）

## 0. 当前状态

- **场景**：`Assets/_LocalTest/ArchViz/3D SCENE/ApartmentDemo.unity`（本地资产，不入库）
- **导航**：NavMesh 已烘焙到客厅，`NpcAgent` 优先用 `NavMesh.CalculatePath`，位移仍走 root motion
- **动画**：root motion，`WalkStart → Walk → WalkStop`，拐点 `Pivot`；Idle 循环
- **服务端**：FastAPI + `/direct` + 校验 + 离线回放 + structlog；`pytest 25 passed`
- **玩家**：175cm；初始躺姿眼高 0.35 / 站 1.63；出生在床头中间（Base max.x-0.35）；鲸鲸 1.69m
- **对话站位**：一次到位 1.0m，不跟随；用相机 yaw 取前方点，实测俯仰无影响
- **已知限制**：
  - 玩家不在 NavMesh 上，极端贴墙可能穿身/推人（未加 NavMeshObstacle）
  - 跨房间锚点还没铺；`Pivot` 片段自带位移，`autoPivot=false`
  - `say / commands / 表情 / 摸头` 尚未进 `game.jsonl`
  - 停止 Play 后先等完全回到 Edit 再关闭 Unity；立即退出可能在 FastSpringBone/脚本域清理时卡在 `CleanupEngine`
  - **v1.0 已知问题（2026-12-13；其中世界状态 v1.1 已修）**：
    - ~~LLM 首次输出非法 JSON 时，重试提示可能被写进 `say`（如“没解析出来”）；重启服务端清历史可规避。~~ **已修（2026-12-18）**：重试改为原样重发原 messages，不追加解析错误提示；连续失败走兜底且不写历史。
    - ~~`WorldSnapshot` 未同步灯 / 窗帘 / 时间，模型可能编造“灯就这么留着”。~~ **v1.1 已修（2026-12-18）**：状态同步 + 动作历史 + 规则。
    - 当前 Release `v1.0-demo` 保留这些台词，不重录（v1.1 未重录）。

## 1. 必须拷到另一台电脑（不在 GitHub）

最省事的做法：把整个 `DawnAndDusk/Assets/_LocalTest/` 按原相对路径复制到公司机，`.meta` 一起带。VRM、UniVRM 包和代码已在 Git 中，不用另拷；`Library/`、`Temp/`、`Logs/`、`.venv/` 与测试截图不用带。

| 项 | 路径 | 大小 | 必需 |
|---|---|---|---|
| Kawaii 动画 + controller + 步速表 | `DawnAndDusk/Assets/_LocalTest/Kawaii/` | 6.8 MB | 是 |
| ArchViz 公寓场景 | `DawnAndDusk/Assets/_LocalTest/ArchViz/` | 3.2 GB | 是 |
| 《雨爱》摇篮曲 | `DawnAndDusk/Assets/_LocalTest/Audio/Resources/RainLove.wav` | 40.3 MB | 唱歌时需要 |
| 调试日志（可选） | `DawnAndDusk/Logs/` | 0.7 MB | 否 |
| Kawaii 原包（重抽 FBX 用） | `C:\baidunetdiskdownload\KAWAII ANIMATIONS 100 v1.10.3.unitypackage` | 78.5 MB | 否 |

拷贝时 `.meta` 一起带。

**2026-12-10 回出租屋的最小同步**：自机已有 ArchViz/Kawaii 时，只补 `_LocalTest/Kawaii/` 下 `@KA_Sleep_TurnToTheSide.FBX` 与对应 `_Start/_Loop/_End` 四组 `FBX + .meta`（约 4 MB）。不用拷 Library、生成 controller、ApartmentDemo 场景或测试截图；拉代码后依次执行 `Build Kawaii Animator` 与 `Build Apartment Demo` 即可重建。《雨爱》音频原本就在自机，API Key 重新在本机会话设置，不通过仓库或任务文件传递。

## 2. 环境

- Unity **2022.3.62f3c1** + Personal 许可证
- Python **3.12**
- Git 身份：`Mew-2` + `48088212+Mew-2@users.noreply.github.com`
- 网络/权限排查：见 [`LESSONS.md`](LESSONS.md#环境--工具)（只写方法，不写本机结论）

## 3. 换机步骤

```powershell
cd C:\YZ
git clone https://github.com/Mew-2/Unity-npc-demo.git
cd Unity-npc-demo
```

1. Unity Hub 打开 `DawnAndDusk`
2. 跑菜单：
   - `Tools → DawnAndDusk → Build Kawaii Animator`
   - `Tools → DawnAndDusk → Build Apartment Demo`
   - `Tools → DawnAndDusk → Bake House NavMesh`
3. 服务端：

```powershell
cd server
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
.venv\Scripts\python -m pytest -q     # 预期 12 passed
$env:OFFLINE="1"
.venv\Scripts\python app.py
```

4. 验证：

- `http://127.0.0.1:8000/health`
- Unity Play：`过来`、`转过去`、`去窗边`、摸头/拍背
- 走路：Start → Walk → Stop；拐弯触发 Pivot

## 4. 不要做

- 不要升级 Unity 版本
- 不要把 Kawaii FBX / `_LocalTest` 提交到公开仓库
- 不要在 README 写“已购买授权”
- 不要把 `LLM_API_KEY` 写进仓库

## 4.5 膝枕 v1（2026-11-22 实现，自动回归通过）

流程：`想要膝枕` → 她走到床头坐下（`SitStart → SitLoop`）→ 玩家靠近 1.1m → 自动切 POV
（相机降到膝上仰视 + `NpcLookAtIK` 低头看你）→ `起来` 退出。

- 坐姿三件套：`@KA_Sit_Start` / `@KA_Sit_LookingAround`（循环）/ `@KA_Sit_End`
  —— 包里**没有**裸的 `@KA_Sit`，`LookingAround` 与 Start/End 同在 `Sit/TransitionFromStandingPose/`
- `LapPillowController`：座位按床的包围盒运行时计算（实测床长轴为 X，床头往床尾退 0.55m），不写死坐标
- `NpcLookAtIK`：`OnAnimatorIK` 抬头/低头；controller 层已开 `iKPass`
- 指令：`set npc lap|sit|stand|sing`、`set player lap|stand`；`move` 会自动退出膝枕
- 日志：`lap_prepare` / `lap_seated` / `lap_enter` / `lap_exit` / `lyric` / `lullaby`
- 摇篮曲：膝枕内说「我想听鲸鲸唱《雨爱》」播放本地音频；起身或移动时停止，缺文件时保留文字歌词兜底

**验证步骤**：`Build Kawaii Animator`（重建 controller）→ `Build Apartment Demo`（装配 LapPillow）
→ Play → 说「想要膝枕」→ 走近 → 说「起来」。

**2026-11-22 修复（月谣）**：

- 裙子坐姿：8 根 `DS_skirtFold_*` 的腿部约束从 0.65 降到 0.3，3 根主裙褶骨抬高 3cm，使裙面盖住大腿、不尖顶也不穿腿；保留腿部弹簧碰撞组，起身恢复原值。
- 二次膝枕朝向：膝枕激活期间跳过 `look_at`，`BeginSit` 同时取消残留转身；快速重入取消回地板时立即恢复弹簧、裙褶约束和 root motion。
- 头发/面部消失：角色全部 `SkinnedMeshRenderer` 开启 `updateWhenOffscreen`，避免 SpringBone/IK 变形或 POV 过渡时包围盒过时导致误剔除；补拍 0.35/0.70/1.05 秒过渡帧验证。
- 手臂穿插：原坐姿贴身，未适配鲸鲸胸肩与肩袖体积；坐姿上臂外展 8°，肘部抬高 2cm、前臂前移 2cm、左右各展开 4cm 露出双侧袖口，腕部再补偿 5cm，并将手指方向对齐大腿，起身恢复动画控制。手指弯曲保持原动画。骨骼映射正常，不是渲染器丢网格。
- POV 空间：实测床长轴为 X，枕头与床头柜在 x≈4.6，床头板到 x=4.83；鲸鲸座位为 x=4.28、z=2.79（床头左侧床沿、面朝床外）。玩家头朝床头、身体朝床尾。头部以两条大腿骨的实际中点为锚点，镜头仅向膝前 0.25m、侧向 0.08m、上方 0.10m 偏移以避开躯干，再向上看脸。
- 回归：`Tools → DawnAndDusk → Run Lap Pillow Test`，或命令行 `-executeMethod LapPillowPlayTest.Run`。覆盖两轮真实指令、快速重入、座位 yaw=0、腿部碰撞组保持 8 个、裙褶权重 0.65→0.3→0.65、root motion 恢复、大腿头部锚点、真实 POV、全景布局、头发多角度、上臂外展、双侧袖口、手掌方向与腿部间隙；27 项通过。截图输出 `DawnAndDusk/dsh-lap-test/`（本地）。

**2026-11-23 修复（月铃，公司机）**：

- 首次坐下先穿床再弹起：旧逻辑在 `Walk` 姿态做 `quick` 校准，进入 `SitLoop` 后又瞬移根节点 0.441m。现在 `Prepare` 先采样 `Sit_LookingAround`，恢复 Visual 根变换后量髋高，一次算好座位；移除 `quick`，`final` 只校验剩余误差。
- 公司机原始包提取三组坐姿 `FBX + .meta` 到 `_LocalTest/Kawaii/`，保留 GUID 与 Humanoid 设置，不入库。
- `SitStart` 会出现脚踩床的过渡，膝枕到座位后直接 `CrossFadeInFixedTime("SitLoop", 0.35f)`；最终高度校验等混合结束。尾巴 `DS_whale_tail_01` 在 SpringBone 后托举 50°，起身恢复原局部旋转。
- 回归新增 `first_sit_height_stable` 与 `tail_clear_bed`，并输出正面、侧面、斜前方截图；29 项通过。两次采样髋偏均为 -0.426m，两次 `final` 校正均为 0，整条尾巴最低点高于床面 0.117m。

**2026-11-23 摇篮曲（月谣，自机）**：

- 用户提供的 AI 翻唱《雨爱》已接入 `_LocalTest/Audio/Resources/RainLove.wav`（44.1kHz 双声道，约 228 秒），本地使用、不入库。已有 `_LocalTest` 的公司机只需补拷 `Audio/` 及 `.meta`。
- 膝枕内 `set npc sing` 播放，音量 0.65、不循环；起身或移动停止。`lullaby` 日志记录 play/stop，回归覆盖真实加载播放与退出停止，全部通过。

**2026-11-24 陪睡（月铃，公司机）**：

- 原包提取 `Sleep_TurnToTheSide` 完整版与 Start/Loop/End 到 `_LocalTest/Kawaii/`，不入库；Animator 新增 `SleepStart → SleepLoop → SleepEnd`。
- `陪我睡` 执行 `set npc sleep`，`晚安` 只对话、不触发动作，`起来` 与移动退出；新增独立 `SleepController`，陪睡相机与玩家控制在退出时恢复。
- 睡姿镜像并抵消头尾方向，身体与床长边平行；鲸鲸和玩家头部靠近枕头、玩家在床内且看到正脸，尾巴超出床沿部分自然下垂。
- `Tools → DawnAndDusk → Run Sleep Test` 自动重建 Animator/场景并输出正面、侧面、斜前方和 POV 截图到 `DawnAndDusk/dsh-sleep-test/`；20 项通过。服务端 15 项通过。A/B 材质排查确认上装泡泡袖遮脸，整条左臂向髋部收拢并微调视线后正脸无遮挡；三视图存于 `docs/references/deepseek-three-view.png`。
- 摇篮曲回归支持有音频验播放、无音频验文字兜底。

**2026-11-25 修复陪睡尾巴穿床（鲸蕙，公司机 DeepSeek）**：

- 回退 `f9447c5` 的逐节拉直 + 世界坐标硬抬：那版会让尾巴变成硬帆，并顺带移动髋位。现只定尾根朝向（睡姿背侧/窗边、近水平微垂 9°），再只旋转仍在床面投影内且低于 `床面+0.17m` 的尾骨；床沿外不干预，保持弹簧自然下垂。
- `SleepPlayTest` 新增网格级断言：`BakeMesh` 烘焙 `whale_tail`，按床 XZ 投影（内缩 0.10m）逐顶点检查，并在睡姿循环前后各采一次；新增窗边过道、床尾低机位、俯视截图。
- 基线骨骼 -0.375m / 网格 -0.512m；修复后骨骼 +0.150m / 网格 +0.023m，24 项通过。截图输出 `DawnAndDusk/dsh-sleep-test/`。

**2026-12-01 真实模型与陪睡收尾（月铃 + 鲸蕙）**：

- 新 DeepSeek Key 已配置在服务端会话环境变量中，不入库；`/health` 为 `offline:false`、`deepseek-chat`。
- 提示词修正后 9/9 真实请求 HTTP 200、valid=true、errors=[]，耗时 2.03~4.14s，低于 Unity 8s 超时；pytest 15 项通过。
- `晚安` 只对话不触发 sleep；`我困了` 关灯 + 到床边 + 看玩家；纯故事不附带无关动作。
- 精简 DSH 附加人设：去掉灯塔背景、固定口癖和标准反应，保留白饭、摸鱼、天然呆与轻微傲娇；A/B 命令语义 5/5 一致，表达更自然，停止继续调 prompt。
- “过来”曾偶发只到门口；现场 NavMesh 与跨房间路径复核正常，无需重烘。保留 `walk_nav_fail` 分支日志。
- 当前代码已推送到 `05b1356`；下一步为 M2 夜/晨两幕、五个核心 AI 镜头、30 秒策划视角及离线兜底。

**2026-12-07 夜/晨两幕（月铃）**：

- 新增 `DayNightController` 与 `set time night|morning`；晨幕统一打开窗帘、关闭室内灯、切换实时光/环境光/天空盒，完成后调用 `SleepController.Exit()`，恢复鲸鲸与玩家。
- 烘焙光不会随实时参数改变，夜幕另用全局 ColorAdjustments 降曝光、偏冷；晨幕恢复曝光与饱和度，不改原 Lightmap。
- `天亮了` / `早上好` 离线触发晨幕；`晚安` 不触发，单独 `起来` 只退出陪睡。
- `Run Day Night Test` 14 项通过，覆盖卧室灯开关、陪睡中晨幕、起身恢复、重复触发与切回夜晚；截图输出 `DawnAndDusk/dsh-day-night-test/`。服务端 19 项通过。
- 2026-12-09 修复开灯无效果：旧 `Take(8)` 实际选中浴室/餐厅灯。现由场景构建器创建专用暖色 `BedroomLampLight`，`set light on/off` 只控制这盏卧室实时灯；新增开关截图与 `light_switch` 日志。

**2026-12-10 收工交接（回出租屋）**：

- M2 真实 API、四组回归与五镜头证据已完成；正式逐画面录屏尚未开始。
- 推荐顺序：复合故事关灯 → 我困了 → 五种关灯说法分段重置灯光 → 原创故事 → 跳支舞拒绝 → 陪我睡 → 晚安 → 天亮了。
- 录屏前重启 live 清历史；五种关灯说法每段先明确开灯。录完一段核对 trace/commands/延迟，失败只重录该段，OFFLINE=1 仅兜底。

**2026-12-12 退役灯灵/spawn 叙事（鲸若，自机）**：

- 当前场景是公寓实景灯具，关灯 / 晨幕走 `set light` / `set time`，不再有灯灵实体。文档、prompt、validator、测试与 `CommandExecutor` 同步移除 `spawn`。
- 30 秒“策划视角”不再单独交付；一镜到底开头保留 `move + look_at + set` 的语义布点，不演实体生成；README/SPEC 的职责 1 口径改为“预置 NPC + 语义布点”。
- 服务端回归 18 passed；本机已同步 `86e4586`、补齐 Sleep 四组 FBX、重建 Animator/场景；DayNight 15 项、Lap 29 项、Sleep 24 项通过。
- 初始朝向修复：`ApartmentSceneBuilder` 让 NPC 面向玩家坐姿出生点；`DayNightPlayTest` 新增 `npc_faces_player_at_start`，facing=1.00。第一段“讲故事关灯”不再背对。
- live `/health` 为 `offline:false`、`deepseek-chat`；一轮真实 `/direct` valid=true、约 1.6s，返回 `set light on + move bed + look_at player`，未出现 spawn。

**2026-12-13 收工（鲸若，自机）**：

- 演示视频已上传 GitHub Release `v1.0-demo`：`unity-npc-demo-1080p.mp4`（413,688,285 bytes，1728×1080，6:01）；README 已挂直链。
- 最终采用一镜到底：五个核心 AI 镜头、陪睡、夜/晨两幕在同一条连续画面里；五种关灯说法连续说，不频繁开关灯。
- 代码与文档已推送；回归：server 18 passed，DayNight 15、Lap 29、Sleep 24 PASS。
- v1 已知限制（不阻塞收工）：对话站位、NavMeshObstacle、跨房间锚点。

**2026-12-18 v1.1 世界状态同步与台词一致性（鲸蕙，公司机）**：

- `WorldSnapshot` / `WorldDto` 增必填 `light` / `curtain` / `time`；Unity 从 `StateSwitcher` 实际灯/窗帘与 `DayNightController.IsMorning` 实读，`ApartmentSceneBuilder` 显式接线；无状态请求 422；`turns.jsonl` 记 `world_state` / `history_rounds`，`game.jsonl` 的 `direct_req` 带状态与请求级 `X-Trace-Id`。
- `server/app.py` 合法回合的 assistant 历史改存 `{"say": ..., "commands": ...}`；`prompt.py` 注入当前世界状态；不加运行时台词护栏。
- 回归：server **22 passed**；DayNight **19/19**（新增 `director_state_wired`、`world_state_night`、`world_state_morning`、`world_state_night_restored`）、Sleep 24/24、Lap 31/31 PASS。
- 改前公司机 live 20 条：未复现 `set light off` 错误；复现 `light=off + 灯留着` 说「灯留着，没关」（trace `7c2cdba4b240`）及历史仅 say 时 `把灯打开` 返回 `commands: []`。
- 改后公司机 live（新 prompt + 新 schema）：当次连贯 2 轮状态机序列 20/20 命令正确、抽查台词一致；3 轮任意状态矩阵出现 2 次 `compound` 缺 `set light off` 与状态/台词矛盾，已定位为测试把状态任意跳变而历史无对应命令（历史现含 commands）造成的协议问题；改用连贯状态流后无残留。
- 同日复核：`deepseek-chat` 在 `我困了 → 灯留着`（world `light=off`）仍输出「灯就这么亮着」，命令正确（无 `set light on`）但台词与状态矛盾；说明提示词规则只是软约束。同日已从 `server/prompt.py` 移除该规则（“留着／别动／不用关”不再特殊约束，后续规则顺延编号），状态注入、历史 commands 与结构校验保留，台词一致性作为已知限制。
- 收口（同日）：默认模型切为 `deepseek-flash`（`server/llm.py`、`.tmp/start-live-server.ps1`）；`prompt.py` 仅保留必要约束（由 13 条减为 11 条：删句数上限、故事质量规则及故事型示例，保留结构/动作/状态/拒绝边界），测试同步更新，server pytest **22 passed**。live flash smoke 11/11 HTTP 200、`valid=true`、2.36–3.83s：故事/灯塔/拒绝/晚安 `commands=[]`、讲完再关灯 `set light off`、开灯 `set light on`、我困了 `light off + move bed + look_at` 无 sleep、陪我睡 `set npc sleep`、起来 `set npc stand` 不切时间、天亮了 `set time morning`。
- 纯代码修复：`server/llm.py` 解析失败重试改为原样重发原始 messages，不再追加“输出无法解析”提示（避免被模型复述进 `say`）；新增 `server/tests/test_llm.py` 覆盖重试请求内容与失败路径，server pytest **25 passed**；重启后 live flash 最小验证 2/2 HTTP 200、`valid=true`（`讲个睡前故事` `commands=[]`、`把灯打开` `set light on`）。
- 未重录 `v1.0-demo`。
- 收工交接（2026-12-18 17:35）：本日 UI 修复、世界状态同步、默认 `deepseek-flash`、精简 prompt 与解析失败原样重试均已提交推送。周末续做先 `git pull --ff-only`，live 用 `.tmp/start-live-server.ps1`（默认 `deepseek-flash`，需用户隐藏输入 key）；提示词原则：人设可以复杂、细致，也可以只给大方向，由人设塑造角色自然反应（“温柔”等底色必须写入，模型默认无偏好、会退回助手人设）；不要用规则逐条规定具体反应，规则只保留结构/动作/状态/拒绝等不写大概率出错的边界，问题高频再补规则或护栏。优先观察台词—状态一致性、非法 JSON 重试；`这个故事不好玩` 后是否当轮立刻重讲不算问题。当前已知（不阻塞）：台词—状态无硬校验；v1.0 未重录。

## 5. 下一步（可选，不阻塞 v1）

1. 对话站位：用玩家身体 yaw + `Physics.Linecast` 视线校验，距离 1.0m
2. 玩家加 `NavMeshObstacle`（Carve），避免穿身/推人
3. 跨房间锚点 + `NavMeshLink`，验证客厅/走廊

## 6. 里程碑

- M0、M1：完成
- M2：VRM / 表情 / 摸头拍背 / 膝枕 / 陪睡 / 夜晨两幕已完成；v1 演示视频已发布（Release `v1.0-demo`）

---

> 参与者：Mew-2（人）+ 鲸蕙（公司机 DeepSeek）+ 鲸若（自机 DeepSeek）+ 月铃（公司机 Kimi）+ 月谣（自机 Kimi）｜v1 收工 2026-12-13；v1.1 修复 2026-12-18
