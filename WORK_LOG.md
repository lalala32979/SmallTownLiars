# 工作日志

本文件为项目统一工作记录。每次完成独立工作后，在此追加条目。

---

## 2026-07-03

### 建立协作规范与工作日志
- **内容**：新增 Cursor 规则（中文交流、收尾总结、日志规范）及项目上下文记忆；创建本工作日志文件。
- **涉及文件**：
  - `.cursor/rules/project-workflow.mdc`
  - `.cursor/rules/generative-agents-context.mdc`
  - `WORK_LOG.md`
- **备注**：后续 Agent 会话将自动遵循上述规范。

### 项目环境搭建与首次运行验证
- **内容**：创建 `reverie/backend_server/utils.py` 模板；用 Python 3.9 建立 `venv` 并通过清华镜像安装 `requirements.txt`；启动 Django 环境服务器（端口 8000）；验证 `reverie.py` 可正常初始化并进入交互提示。
- **涉及文件**：
  - `reverie/backend_server/utils.py`（新建，需填入 OpenAI API Key）
  - `venv/`（新建虚拟环境）
  - `WORK_LOG.md`
- **备注**：首页与 demo 回放已验证可访问；实际 `run` 仿真需在 `utils.py` 中配置有效 API Key，并同时保持两个服务运行。

### 配置 DeepSeek 运行环境
- **内容**：将后端 LLM 调用配置为 DeepSeek OpenAI 兼容接口；把项目依赖的 embedding 改为本地哈希向量，避免 DeepSeek 不提供 embedding 接口导致仿真中断；初始化 `deepseek-test-simulation` 并确认前端地图页可访问。
- **涉及文件**：
  - `reverie/backend_server/utils.py`
  - `reverie/backend_server/persona/prompt_template/gpt_structure.py`
  - `environment/frontend_server/temp_storage/curr_step.json`
  - `WORK_LOG.md`
- **备注**：已完成本地语法、导入与 embedding 校验；尚未执行外部 DeepSeek 实际请求测试。

### 新增 Windows 一键启动脚本
- **内容**：在项目根目录添加 4 个 `.bat` 脚本，支持双击启动 Django、Reverie、一键启动全部服务，以及无需 API 的 Demo 模式。
- **涉及文件**：
  - `start_django.bat`
  - `start_reverie.bat`
  - `start_all.bat`
  - `start_demo.bat`
  - `WORK_LOG.md`
- **备注**：后续修复 bat 编码问题，改为纯 ASCII 并修正 `start` 命令引号，避免 Windows cmd 解析错误。

### 仿真启动默认配置
- **内容**：在 `utils.py` 增加 `default_fork_sim` 与 `default_new_sim`；`reverie.py` 启动时直接回车即可使用默认值。
- **涉及文件**：
  - `reverie/backend_server/utils.py`
  - `reverie/backend_server/reverie.py`
  - `start_reverie.bat`
  - `WORK_LOG.md`

### 修复 open_simulator.bat 闪退
- **内容**：将 bat 内联 Python 改为独立脚本 `open_simulator.py`，修复 Windows cmd 解析失败导致窗口秒关。
- **涉及文件**：`open_simulator.py`、`open_simulator.bat`、`WORK_LOG.md`

### 切换默认仿真为 25 智能体
- **内容**：将 `default_fork_sim` 改为 `base_the_ville_n25`，`default_new_sim` 改为 `my-n25-sim`。
- **涉及文件**：`reverie/backend_server/utils.py`、`start_reverie.bat`、`WORK_LOG.md`

### 网页仿真控制台（存档管理 + 人数选择）
- **内容**：新增 `/simulator/` 网页入口，支持列出/新建/删除/选择存档，3 或 25 智能体创建；Reverie 自动读取 `active_sim.json`。
- **涉及文件**：
  - `environment/frontend_server/sim_manager.py`
  - `environment/frontend_server/translator/views.py`
  - `environment/frontend_server/templates/simulator/launcher.html`
  - `environment/frontend_server/frontend_server/urls.py`
  - `reverie/backend_server/reverie.py`
  - `start_all.bat`、`start_reverie.bat`、`open_simulator.py`
  - `WORK_LOG.md`

## 2026-07-04

### 地图拖拽平移与小地图
- **内容**：参考 agent-world 实现鼠标拖拽平移摄像机（方向键仍可用）；左下角叠加小地图，显示视口框与智能体位置，支持点击/拖拽快速定位；从 agent-world 复制全图预览资源。
- **涉及文件**：
  - `environment/frontend_server/static_dirs/the_ville_full_map.png`（新增）
  - `environment/frontend_server/templates/home/home.html`
  - `environment/frontend_server/templates/home/main_script.html`
  - `environment/frontend_server/templates/demo/demo.html`
  - `environment/frontend_server/templates/demo/main_script.html`
  - `WORK_LOG.md`

### 实时 Live 模式（无存档）
- **内容**：去掉网页存档 UI，改为「选人数 → 开始新局 → 进入世界」；Reverie 自动按 `real_seconds_per_step` 推进，无需 `run`；`persist_saves=False` 不落盘，Ctrl+C 清除 `live_session`；旧 step 的 movement/environment 文件自动裁剪。
- **涉及文件**：
  - `reverie/backend_server/utils.py`
  - `reverie/backend_server/reverie.py`
  - `environment/frontend_server/sim_manager.py`
  - `environment/frontend_server/translator/views.py`
  - `environment/frontend_server/templates/simulator/launcher.html`
  - `environment/frontend_server/frontend_server/urls.py`
  - `start_reverie.bat`、`start_all.bat`、`open_simulator.py`
  - `WORK_LOG.md`
- **备注**：NPC 状态仅在内存中运行；后续在 `game/` 包接入侦探主角与 orchestrator（见 `技术设计_v2`）。

### 上传项目至 GitHub
- **内容**：初始化 Git 仓库并推送至 [SmallTownLiars](https://github.com/lalala32979/SmallTownLiars)；排除 `reverie/backend_server/utils.py`（API Key）及运行时 `storage/`、`compressed_storage/`；配置 Git HTTP 代理 `127.0.0.1:7890` 解决 Clash fake-ip 下推送超时问题。
- **涉及文件**：`.gitignore`、`WORK_LOG.md`
- **备注**：克隆后需在本地新建 `reverie/backend_server/utils.py` 并填入 API Key；地图资源 `static_dirs/` 未纳入版本库，需自行准备或从原项目复制。
