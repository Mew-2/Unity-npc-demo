# 交接

## 运行与检查
- Python 3.12；服务端 venv 在 `server/.venv`（不入库）。仓库根运行：
  `powershell -ExecutionPolicy Bypass -File tools/check.ps1`（Ruff + pytest；dev 依赖见 `server/requirements-dev.txt`）。
- 离线服务：`cd server`、`$env:OFFLINE="1"`、`.venv\Scripts\python app.py`，`http://127.0.0.1:8000`。
- 真实模型：仓库根运行 `powershell -ExecutionPolicy Bypass -File tools/start-live-server.ps1`；运行时隐藏输入 `LLM_API_KEY`，默认 `deepseek-flash`（可选 `-Model` / `-BaseUrl`）。`LLM_API_KEY` 不写入仓库、文档或日志。

## Unity / 本地资产
- Unity `2022.3.62f3c1`（不要升级版本）。本地私有 `DawnAndDusk/Assets/_LocalTest/` 不入库（ArchViz 公寓、Kawaii 动画、`Audio/Resources/RainLove.wav`）。
- 新机或重建：复制 `_LocalTest/`（含 `.meta`）后依次执行 `Tools → DawnAndDusk → Build Kawaii Animator`、`Build Apartment Demo`、`Bake House NavMesh`。
- 停止 Play 后等完全回到 Edit 再关 Unity；立即退出可能卡在 `CleanupEngine`。

## 延续约定
- 代码、类型和测试是行为契约；不再把 API/枚举/上限/测试计数复制进文档。
- 提示词原则：人设决定角色自然反应（“温柔”等底色写入 `PERSONA`，模型默认无明显偏好）；不要用规则逐条强制具体反应，规则只保留不写大概率出错的结构、状态、拒绝边界；问题高频再加护栏。
- 已知非阻塞：台词与状态无硬校验；`v1.0-demo` 未重录；可选增强（对话站位 / NavMeshObstacle / 跨房间锚点）未做。
