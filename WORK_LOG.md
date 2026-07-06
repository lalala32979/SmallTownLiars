# 工作日志

本文件为项目统一工作记录。每次完成独立工作后，在此追加条目。

---

## 2026-07-06

### 修复前情提要始终显示预设案
- **内容**：根因是 `game/scenario.py` 用 `dirname(__file__)+fs_storage` 把 `stl_case.json` 写到 `reverie/environment/...`，Django 读不到就回退 `night_at_the_bar` 固定文案。新增 `utils.fs_storage_path()` 统一解析存储根路径；随机局未落盘时不再加载预设 briefing。
- **涉及文件**：`reverie/backend_server/utils.py`、`game/scenario.py`、`game/orchestrator_hook.py`、`game/llm_meter.py`、`environment/frontend_server/translator/views.py`
- **验证**：`pytest game/tests/test_scenario.py` 15 passed

### 抽离 v0.1 部署包（刷新）
- **内容**：核心代码复制到 `../generative_agents-main_v0.1`（1816 文件）；含 reverie、Django 前端、static_dirs、base 地图模板、scripts、`.cursor` 规则；排除 venv/缓存/live_session/stl_cases/运行时 temp_storage/`reverie/environment`；附带 `VERSION.txt`。
- **涉及文件**：`generative_agents-main_v0.1/`（新目录）

### 居民姓名中英展示统一
- **内容**：新增 `persona_locale.py`（25 人 + Marcus Vale 中文译名）；线索本 `points_to_npc_label`、物证描述英名替换；侧栏/指认/询问/结案真相等 UI 展示中文名，内部 API 仍用英文 key；物证禁止 F.L./R.P. 缩写，生成后自动展开为中文全名。
- **涉及文件**：`game/persona_locale.py`、`game/evidence.py`、`game/orchestrator.py`、`game/accuse_resolve.py`、`game/npc_ops.py`、`game/scenario_roll.py`、`game/prompts/scenario_roll_*.txt`、`game/prompts/search_scene_generate.txt`、`translator/views.py`、`templates/home/home.html`、`game/tests/test_persona_locale.py`

### 前情提要差异化
- **内容**：移除 briefing 页脚固定「外地侦探」套话；`default_briefing_story` 按种子/地点/动机组合多变体；`scenario_pools` 增加场景钩子与发现/议论/收束文案池；fast boot 检测到骨架套话时补调 `ensure_briefing_story`；生成 prompt 增加差异化禁令。
- **涉及文件**：`game/copy/briefing_page1.txt`、`game/scenario_roll.py`、`game/scenario_pools.json`、`game/scenario.py`、`game/prompts/scenario_roll_generate.txt`、`game/prompts/briefing_story_generate.txt`、`game/tests/test_scenario.py`

### 旧项目残留清理
- **内容**：删除无引用 `run_sim.py`（step 同步旧 runner）、`main_script_old_dolores.html`（旧 step 前端）、`landing/landing.html`（view 已 redirect）；清除误路径 `reverie/environment/` 下 33 个 stl_cases 运行时文件（根因：`game/` 子目录用 `dirname(__file__)+fs_storage` 写错位置）。
- **涉及文件**：上述删除项；**待后续**：统一 `fs_storage` 绝对路径、`README` 英文旧章节、step 同步 API、`path_tester`、`detective/ending.html`

### 代码清理与逻辑去重
- **内容**：删除 `npc_ops` 重复 `DEFAULT_ENDINGS`、未用 `_ACTIVE_FILE`、`_validate` 空分支；`case_reveal` 统一到 `accuse_resolve.case_reveal_dict`；Django 搜查地点列表改调 `search_scene`；移除 orphan 模板 `accusation.html`；精简 module docstring 与 views 重复 import/注释。
- **涉及文件**：`game/accuse_resolve.py`、`game/npc_ops.py`、`game/scenario.py`、`game/orchestrator.py`、`game/search_scene.py`、`game/models.py`、`game/responses.py`、`game/detective.py`、`translator/views.py`；删除 `templates/detective/accusation.html`

### 地图地点名称汉化
- **内容**：新增 `location_locale.py`，将 sector/arena/object 及案发 POI 译为中文；居民侧栏「位置」、详情面板、案情简报、搜证记录等处展示中文地名（内部仍保留英文 key）。
- **涉及文件**：`game/location_locale.py`、`persona/cognitive_modules/execute.py`、`persona_trace.py`、`game/search_scene.py`、`game/name_context.py`、`translator/views.py`、`game/tests/test_evidence.py`

### 启动页默认推理模式
- **内容**：`/simulator/` 默认选中推理（detective）模式；表单 POST 缺省 `game_mode` 亦为 detective；启动页文案「推理」对齐。
- **涉及文件**：`translator/views.py`、`templates/simulator/launcher.html`、`scripts/start_all.ps1`

### 搜查地点下拉框
- **内容**：侧栏搜查改为「地点下拉 + 搜查」；`scenario_pools` 五处 POI 均可选，案发地标注「（案发地）」；状态接口下发 `search_locations`；玩法教学文案同步更新。
- **涉及文件**：`game/search_scene.py`、`game/orchestrator.py`、`translator/views.py`、`templates/home/home.html`、`game/copy/briefing_page2.txt`、`game/tests/test_evidence.py`

### 指认宣判即时响应
- **内容**：宣判为本地规则判定（无 LLM）；Django `/api/detective/accuse/` 直接计算并写 `_state.json`，不再轮询 Reverie 收件箱（此前会被 boot/询问 LLM 阻塞）；Reverie 通过 `accuse_state_sync` 异步同步内存状态。
- **涉及文件**：`game/accuse_resolve.py`、`game/npc_ops.py`、`game/orchestrator.py`、`translator/views.py`、`templates/home/home.html`

### 侦探模式快速启动与立即询问
- **内容**：`fast_detective_boot` 保留随机骰子 + **叙事 LLM**（跳过二审与每人 bootstrap LLM）；案件注入后即 `mark_interview_ready`；前端用 `init.interview_ready` 提前解锁询问。
- **涉及文件**：`game/scenario.py`、`runtime_status.py`、`utils.py`、`templates/home/home.html`、`sim_manager.py`

### NPC 对话与线索本历史记录展示
- **内容**：询问弹窗加宽为左右布局，右侧显示与当前 NPC 的对话记录；线索本与搜证结果弹窗增加「证据 / 历史记录」双 Tab；后端 `DetectiveState.interview_log` 持久化 greet/ask 问答并在 state 接口下发。
- **涉及文件**：`game/models.py`、`game/npc_ops.py`、`game/orchestrator.py`、`templates/home/home.html`

### 修复 boot 日程预生成 curr_tile 为空
- **内容**：`personas_tile` 与 `scratch.curr_tile` 在加载/重载居民时同步；`prebootstrap` 前从 `personas_tile` 回填；`action_fastpath.safe_access_tile` 在 tile 未设时回退 `living_area`，消除 `'NoneType' object is not subscriptable` 警告。
- **涉及文件**：`reverie.py`、`plan.py`、`action_fastpath.py`、`run_gpt_prompt.py`

## 2026-07-05

### 动态剧本 LLM 提示词深度优化
- **内容**：重写 `scenario_roll_generate.txt` / `scenario_roll_validate.txt` / `briefing_story_generate.txt`（四段前情结构、中文译名、动机/手法矩阵、剧透与套话禁令）；`accident` 动机仅骰 fall/blunt；本地 `narrative_quality_issues` 预检；`ensure_briefing_story` 阈值 80→180；生成/二审 user 上下文补全 motive_text、PRIVATE murderer 等。
- **涉及文件**：`game/prompts/scenario_roll_*.txt`、`briefing_story_generate.txt`、`npc_daily_plans_generate.txt`、`game/scenario_roll.py`、`game/scenario.py`、`game/tests/test_scenario.py`

### 动态剧本批量质量测试（20 局）
- **内容**：新增 `scripts/batch_scenario_quality.py`，经 OpenRouter（qwen-plus）调用 `ScenarioGenerator.generate_from_roll` 跑 20 局（6 人 roster）；结果写入 `temp_storage/scenario_batch/`。成功率 100%，无回退预设；4 局需二审重试；前情字数均值 299，1 局不足 180 字。
- **涉及文件**：`scripts/batch_scenario_quality.py`、`temp_storage/scenario_batch/batch_report.json`

### 线索本与搜证反馈修复
- **内容**：侧栏新增「线索本」；HUD 证据数字可点击；搜证弹窗展示已掌握物证并引导打开线索本；重复搜查跳过 LLM 即时弹窗；`evidence_journal` + `evidence_log` 持久化物证记录。
- **涉及文件**：`game/models.py`、`game/evidence.py`、`game/orchestrator.py`、`templates/home/home.html`、`translator/views.py`、`game/copy/briefing_page2.txt`、`game/tests/test_evidence.py`

### LLM 现场搜查与搜证弹窗
- **内容**：移除侧栏「结束时段」；`search_location` 结合 `briefing_story` 由 LLM 生成搜查叙事（`search_scene.py` + prompt）；搜证结果弹窗展示描写与物证列表；取消时段 gate 限制案发地物证可一次搜齐；玩法教学文案同步更新。
- **涉及文件**：`game/search_scene.py`、`game/evidence.py`、`game/prompts/search_scene_generate.txt`、`game/orchestrator.py`、`game/copy/briefing_page2.txt`、`templates/home/home.html`、`game/tests/test_evidence.py`
- **验证**：`pytest game/tests/test_evidence.py` 5 passed

### 结局文案与前情弹窗时机修复
- **内容**：动态剧本补充 `endings` 默认值；`npc_narrate_ending` 无模板时用中文结局叙述；前情弹窗挂钩移到 `main_script.html` 之后（避免 `revealSimMap` 被覆盖）；初始化结束后立即弹出 briefing 并轮询刷新案情。
- **涉及文件**：`game/npc_ops.py`、`game/scenario_roll.py`、`templates/home/home.html`

### 前情提要显示时机与路径修复
- **内容**：修正 `views.py` 项目根路径（4 层 dirname），briefing 文案与教学页可正确加载；弹窗默认隐藏，在 `revealSimMap`（初始化结束）后轮询 `/api/detective/briefing/` 就绪再显示；随机局需 `stl_case.json` 落盘后才弹出。
- **涉及文件**：`translator/views.py`、`templates/home/home.html`

### 前情提要 LLM 短篇故事
- **内容**：`CaseScenario.briefing_story` 由剧本生成 LLM 撰写 180–320 字悬疑短文；预设案与 boot 时 `ensure_briefing_story` 补全；开局 briefing 弹窗轮询 `/api/detective/briefing/` 待剧本就绪后刷新。
- **涉及文件**：`game/models.py`、`scenario.py`、`scenario_roll.py`、`prompts/scenario_roll_generate.txt`、`prompts/briefing_story_generate.txt`、`scenarios/night_at_the_bar.json`、`translator/views.py`、`home.html`

### 侦探模式两页前情提要
- **内容**：新增 `game/copy/briefing_page1.txt`（案情：死者/地点/时间）与 `briefing_page2.txt`（目标与操作教学）；开局弹窗两页翻阅。
- **涉及文件**：`game/copy/briefing_page1.txt`、`game/copy/briefing_page2.txt`、`translator/views.py`、`templates/home/home.html`

### 动态剧本生成（每局 random roll）
- **内容**：侦探模式默认 `scenario_id=random`；新增 `scenario_pools.json` + `scenario_roll.py`（骰子、骨架、规则校验）；`ScenarioGenerator.generate_from_roll` 经 LLM 填叙事与二审，失败回退 `night_at_the_bar`；每局写入 `storage/{sim}/stl_case.json` 供 Django/指控页读取；死者 NPC tick 跳过；前端 HUD/搜证/标题动态绑定。
- **涉及文件**：`game/scenario_pools.json`、`game/scenario_roll.py`、`game/scenario.py`、`game/prompts/scenario_roll_*.txt`、`sim_manager.py`、`views.py`、`home.html`、`orchestrator.py`、`reverie.py`、`utils.py`、`game/tests/test_scenario.py`
- **验证**：`pytest game/tests/test_scenario.py` 8 passed

### 地图头顶对话气泡
- **内容**：居民说话时在其精灵上方弹出对话框，显示当前台词；单条最多 10 秒；队列中下一条到来时，若上一条已显示超过 5 秒则立刻切换，否则满 5 秒后切换。
- **涉及文件**：`environment/frontend_server/templates/home/main_script.html`

### NPC 案情贴合：背景驱动日程与对话
- **内容**：`briefing_story` 生成后自动补全 `npc_daily_plans`（LLM + 规则回退）；注入公开命案前情到 scratch/记忆；bootstrap、闲聊、搭话决策、侦探询问均带入案情；简化的背景 NPC 显示议论命案；玩家点「开始查案」后注入侦探到场记忆。
- **涉及文件**：`game/name_context.py`、`game/scenario.py`、`game/npc_scripts.py`、`prompt_locale.py`、`run_gpt_prompt.py`、`converse.py`、`orchestrator.py`、`views.py`、`home.html`

### 大重构：NPC 独立实时渲染（去掉全局 step barrier）
- **内容**：将「全局 step barrier + 单一 movement 文件 + 前端三阶段一起动」重构为「单进程内每 NPC 独立线程循环 + 每 NPC 独立通信文件 + 前端每 sprite 独立时间轴渲染」。慢 NPC（含首步 LLM 规划）不再阻塞其他 NPC。
  - 后端：连续墙钟游戏时钟 `now_game_time()`（去掉 step 决定时间，夜间跳过用累计偏移）；每 NPC 一个 `_persona_loop` 线程（读上报位→锁内同步 maze→`persona.move()`→写 `movement_live/{name}.json` 带 `seq`→按自身 tick 节奏 sleep）；`_world_lock` 守护 maze 突变、`Semaphore(8)` 限并发 LLM；`_orchestrator_loop` 线程按固定节奏处理 STL inbox/conspire/publish_state（各自 try 隔离，`publish_state` 失败不阻塞时钟/step）；`run_realtime_loop` 改为线程监督器（会话切换用 generation token 干净停/起）。
  - 通信：前端→后端 `process_environment_live`（写单一 `environment_live.json` 快照）；后端→前端 `update_environment_live`（聚合 `movement_live/*.json` + `_clock.json` 按 `seq` 返回）。
  - 前端：删除 `process/update/execute` 三阶段与全局 `step`，改为每 sprite `{seq,animating,from,to,startedAt,durationMs}`，单轮询 timer 按 `seq` 逐 NPC 起跑、单上报 timer 快照全体位置、每帧对每 sprite 独立插值；地图创建后立即显示。
  - 线程安全：`perceive.py` 事件遍历改为快照 `list(...)`，避免并发突变时集合迭代崩溃。
- **涉及文件**：`reverie/backend_server/reverie.py`、`persona/cognitive_modules/perceive.py`、`environment/frontend_server/translator/views.py`、`frontend_server/urls.py`、`sim_manager.py`、`templates/home/main_script.html`
- **验证**：`py_compile` + `manage.py check` 通过；无 LLM（本地回退）下跑 3 人实时 45s，三个 NPC 各自 `seq` 以不同速率推进（Rajiv 9 / Abigail 8 / Latoya 7），连续时钟平滑 08:00→08:04，orchestrator `step` 正常 1→5，干净停线程。
- **review 修正**：①监督器改为「仅在 session_token 变化时重启线程」，消除 roster 永久不匹配时每 0.5s 反复停/起的忙循环风险；②前端 `seq` 比较由 `>` 改为 `!=`，使后端会话重启（seq 归 1）后 sprite 仍能重新起跑而非冻结；③orchestrator 三段 try 隔离 + 启动时补建 `stl_inbox/outbox`，使 `publish_state`/`step` 不再被目录缺失卡住。
- **备注**：残留风险——对话（converse）与 STL inbox/conspire 在独立线程下与目标 NPC 自身循环并发访问 scratch/a_mem，属沿用旧并行设计的取舍，实机需观察；headless `start_server` 路径保留未改。

### NPC 持续活动：15 分钟日程块
- **内容**：每小时 LLM 活动拆成 15 分钟细块（`bootstrap_schedule_block_min`）；单次行动上限 15 分钟（`bootstrap_action_duration_max`）；到站等待缩短为 1s，让 NPC 更频繁换事、换地点。
- **涉及文件**：`utils.py`、`plan.py`、`reverie.py`

### NPC 人名一致性改进
- **内容**：剧本区分 Klaus Mueller 与 Klaus Schulz Sr.；秘密与 injected_thoughts 统一用全名（Marcus Vale 等）；新增 `name_disambiguation` 与 `game/name_context.py` 人名白名单注入提示词；非核心 NPC 注入公开案情模板；问候改全名；闲聊/证据提示词要求全名禁止编造。
- **涉及文件**：`game/scenarios/night_at_the_bar.json`、`game/name_context.py`、`game/scenario.py`、`game/models.py`、`converse.py`、`npc_ops.py`、`prompts/npc_answer_detective.txt`、`prompts/npc_react_evidence.txt`、`prompt_locale.py`
- **备注**：需**新开一局**侦探模式后 boot 注入才生效。

### 指认凶手改为地图内弹窗
- **内容**：「指认凶手」不再跳转独立页；地图内弹窗含嫌疑人下拉（排除死者）、动机/手法选项；提交后同弹窗展示结局标题与叙述；旧 `/accusation/` 重定向回地图。
- **涉及文件**：`home.html`、`translator/views.py`

### 修复：审讯弹窗无法关闭
- **内容**：关闭按钮 HTML 属性 typo（`data-stl-interview-close"`）导致 × 无效；改为 id 绑定，并支持点击遮罩、Esc 关闭。
- **涉及文件**：`home.html`

### 侦探「询问」改为真实审讯对话
- **内容**：原按钮只调 `greet` 并弹窗「抬头看了你一眼」；现打开审讯弹窗，展示话题按钮并调 `ask` 走 LLM；问候按角色区分；回答提示词改为中文口语 3～5 句。
- **涉及文件**：`home.html`、`game/npc_ops.py`、`game/prompts/npc_answer_detective.txt`、`converse.py`

### 修复：侦探模式 _state.json WinError 5（拒绝访问）
- **内容**：Windows 上 Django 轮询读 `_state.json` 与 Reverie `os.replace` 并发导致 WinError 5。新增 `game/atomic_json.py`（带重试的原子写入 + 快速二进制读取）；`publish_state` 去抖（0.4s/内容未变跳过）且写入失败降级为 WARN 不抛异常；Django `stl_client` 同步加固读写。
- **涉及文件**：`game/atomic_json.py`、`game/orchestrator.py`、`game/responses.py`、`environment/frontend_server/stl_client.py`
- **备注**：需重启 Reverie + Django 后验证侦探模式 HUD 状态轮询。

- **内容**：LLM 标签在 `plan.py` import 之后才注册，请求归属丢失到「未知 NPC」；改为 `run_gpt_prompt` 导入时自注册，并包装 `run_gpt_generate_*`。
- **涉及文件**：`run_gpt_prompt.py`、`llm_prompt_tags.py`、`reverie.py`、`home.html`

### 对话条件梳理与修复（仍无对话）
- **内容**：梳理聊天触发链；修复附近居民补全依赖「已见过」记忆、感知带宽挤掉居民、开聊距离过严等问题。
- **涉及文件**：`plan.py`、`perceive.py`、`utils.py`

### 强制中文对话提示词
- **内容**：强化 system/user 提示、iterative_convo 模板、对话场景上下文与 LLM special_instruction，强制 NPC 对白使用简体中文。
- **涉及文件**：`prompt_locale.py`、`iterative_convo_v1.txt`、`converse.py`、`run_gpt_prompt.py`

### 修复：NPC 不再聊天
- **内容**：`perceive` 对未变化事件去重后 `retrieved` 常为空，聊天逻辑不再触发；新增附近居民补全 + 相邻格概率开聊，并缩短同一人聊天冷却（800→80 tick）。
- **涉及文件**：`plan.py`、`utils.py`

### 修复：决策时间归零但不换行动
- **内容**：`act_check_finished()` 原用「当前时间 == 结束时间」精确匹配；连续游戏时钟会跳过该秒，导致行动永不过期。改为 `curr_time >= end_time`。
- **涉及文件**：`persona/memory_structures/scratch.py`

### 移动优化：匀速 + 随机速度 + 开局错峰
- **内容**：每位 NPC 随机分配每格行走耗时（0.28–0.52s），前后端同步实现匀速；开局全员等待 3s，再各自随机 0–10s 错峰启动；计划就绪后前端倒计时 3s 再显示地图。
- **涉及文件**：`utils.py`、`tick_schedule.py`、`reverie.py`、`main_script.html`、`home.html`

### 居民详情面板（右侧点击）
- **内容**：点击居民卡片打开详情层，展示当前决策、剩余时间、下一步日程、专属 LLM 请求（可展开 prompt/response）、居民日志；后端 `persona_trace` + `persona_traces.json` + `/simulator/persona_detail/`。
- **涉及文件**：`persona_trace.py`、`runtime_status.py`、`reverie.py`、`views.py`、`urls.py`、`home.html`

### 时间流速：2 秒真实 = 1 分钟游戏
- **内容**：`real_seconds_per_step` 10→2，`game_speed` 6×→30×；同步缩短 NPC tick/动画间隔（默认 2s、行走 ~0.5s/格）；`bootstrap_action_duration_min` 15→10；前端默认动画 2s。
- **涉及文件**：`utils.py`、`reverie.py`、`sim_manager.py`、`tick_schedule.py`、`main_script.html`、`runtime_status.py`

### 修复 OpenRouter 模型 ID 歧义 + 运行时配置不生效
- **根因**：①OpenRouter 不接受裸 `deepseek-chat`，需 `deepseek/deepseek-chat`；②`gpt_structure` 用 `from utils import *` 冻结了启动时的 `chat_model`，启动页改配置后 Reverie 仍用旧值。
- **内容**：新增 `game/llm_model_ids.normalize_model_id`；保存/加载/请求前统一规范化；`gpt_structure` 改为 `utils.chat_model` 热读取。
- **涉及文件**：`llm_model_ids.py`、`utils.py`、`gpt_structure.py`、`runtime_status.py`、`sim_manager.py`、`llm_verify.py`

### 启动页 Model 预设列表（国产全量 + 分组）
- **内容**：OpenRouter 下拉收录实测国产 15 款 + 国际 8 款，按「国产·推荐 / Qwen / DeepSeek / 其他 / 国际」分组；默认模型改为 `qwen/qwen-plus-2025-07-28`。
- **涉及文件**：`sim_manager.py`、`launcher.html`、`.env.example`

### 启动页 Model 预设列表
- **内容**：`MODEL_PRESETS` 收录 OpenRouter 12 款、DeepSeek 2 款常用模型；启动页改为下拉选择 +「自定义 Model ID」。
- **涉及文件**：`sim_manager.py`、`launcher.html`

### 修复 OpenAI SDK 兼容 + 启动页 API 验证
- **内容**：`llm_provider.py` 迁移至 `openai>=1.0` 的 `OpenAI` 客户端（修复 `ChatCompletion` 报错）；新增 `verify_llm_credentials` 与 `/simulator/verify_llm/` 端点；开始游戏前必须验证 Key/Model 通过（前端「测试连接」+ 服务端二次校验）。
- **涉及文件**：`game/llm_provider.py`、`llm_verify.py`、`sim_manager.py`、`translator/views.py`、`urls.py`、`launcher.html`、`requirements.txt`

### 启动页：NPC 3–12 人滑块 + BYOK（OpenRouter / DeepSeek）
- **内容**：启动页 `/simulator/` 增加人口滑块（3–12，默认 6）、提供商选择、API Key、Model ID；配置写入 `temp_storage/llm_runtime.json`，Reverie 运行时热加载（`utils.reload_llm_runtime_config`）；OpenRouter 默认 `anthropic/claude-3.5-haiku`；支持沙盒/侦探模式切换；`detective_start` 重定向到启动页；`start.bat` 默认打开 `/simulator/`。
- **涉及文件**：`sim_manager.py`、`launcher.html`、`translator/views.py`、`utils.py`、`gpt_structure.py`、`runtime_status.py`、`reverie.py`、`start_all.ps1`、`.env.example`、`home.html`

- **根因**：未配置 `LLM_API_KEY` 时 `gpt_structure` 直接本地回退，不调用 `record_llm_call`，`llm_stats.json` 始终为 0；前端 `renderLlm` 在 `requests===undefined` 时提前 return，且缺少「未配置 Key」说明。
- **内容**：`runtime_status` 写入 `analytics.configured/provider/model_hint` 并新增 `sync_llm_configured`/`flush_llm_stats_file`；Reverie 启动/新会话/orchestrator 周期刷新统计文件；`sim_manager` 重置时写入完整 analytics 骨架；`renderLlm` 去掉早退并增加状态横幅提示配置 `.env`。
- **涉及文件**：`runtime_status.py`、`reverie.py`、`sim_manager.py`、`translator/views.py`、`home.html`

## 2026-07-04

### start.bat 进程窗口管理（先停后启）
- **内容**：新增 `scripts/start_all.ps1` 统一启动流程；增强 `scripts/stop_all.ps1`（读取 `.stl_run.json` 保存的窗口 PID、按窗口标题/cmd 命令行/8000 端口多轮清理）；`start.bat` 改为调用 PowerShell 脚本后自动退出，不再留下带 `pause` 的第三个启动器窗口。再次双击 `start.bat` 会先关闭旧的 STL-Django / STL-Reverie 再开新实例。
- **涉及文件**：`start.bat`、`scripts/start_all.ps1`、`scripts/stop_all.ps1`
- **验证**：连续两次运行 `start_all.ps1`，第二次成功终止上次 PID 并启动新进程

### Small Town Liars 全面重构（S0–S6）
- **内容**：按 `技术设计_v2/` 落地 `reverie/backend_server/game/` 包（llm_meter、scenario、orchestrator、npc_ops、evidence、detective）；stl_inbox/outbox 协议；Reverie 三处挂钩；Persona/converse STL 改造；Django `/detective_start/` 与 `/api/detective/*`；首关 `night_at_the_bar.json`；并行 Step≥1；17 人 simplified 脚本。
- **涉及文件**：`game/**`、`gpt_structure.py`、`utils.py`、`.env.example`、`reverie.py`、`scratch.py`、`converse.py`、`persona.py`、`stl_client.py`、`views.py`、`urls.py`、`sim_manager.py`、`home.html`、`start.bat`、`README.md`、`PROGRESS_v2.md`、`INTERFACE_CONTRACT_v2.1.md`
- **验证**：`pytest reverie/backend_server/game/tests/ -v` 5 passed

### 修复 orchestrator publish_state 缺少 llm_meter 导入
- **根因**：`game/orchestrator.py` 重构 import 时误删 `from game import llm_meter`，`publish_state()` 调用 `llm_meter.meter_snapshot()` 触发 `NameError`。
- **修复**：恢复 `from game import llm_meter, npc_ops`。
- **涉及文件**：`reverie/backend_server/game/orchestrator.py`

### 修复初始化卡在 0%（boot 注入 add_thought 参数错误）
- **根因**：`scenario._inject_persona` 调用 `a_mem.add_thought` 时把 `thought` 当成了 `o`，缺少 `description` 参数；`stl_outbox/boot.json` 显示 `ok: false`。
- **修复**：按 `plan.py` 同款签名传入 `(s,p,o,description,...)`；boot 失败时保留 inbox 以便重试；`_maybe_reset_for_new_session` 提前到每 tick 开头。
- **涉及文件**：`game/scenario.py`、`game/orchestrator.py`、`reverie.py`

### 修复 prepend_night_schedule_blocks 调用错误（全员 bootstrap 崩溃）
- **根因**：`prepend_night_schedule_blocks([hourly, daily])` 误把两个空列表当作「可迭代 pairs」解包，触发 `not enough values to unpack (expected 2, got 0)`；LLM 实际已成功返回计划，但写入日程时崩溃，回退路径同样失败，导致全员 `standing idle`。
- **修复**：`time_policy.prepend_night_schedule_blocks(hourly, daily)` 改为直接接收两个列表参数；`plan.py` 两处调用同步修正。
- **验证**：本地跑通 3 人 bootstrap，均能生成 `act_description` 与 `act_address`。
- **涉及文件**：`time_policy.py`、`plan.py`

### 修复初始化 100 次 LLM / Yuriko 卡死
- **原因**：
  1. Bootstrap 校验强制要求 `sector/arena`，LLM 未返回时每次重试 2–3 次 → 25 人可达 ~50–100 次请求；
  2. 进度条 `llm_total` 随 `in_progress×2` 自动膨胀，显示「61/100」误导；
  3. 个别 NPC 规划异常（空日程 unpack）导致 step 0 整批线程中断，进度卡在 ~60%。
- **修复**：
  - 地点字段改为可选，缺失时回退默认住所；
  - 进度条以「已完成 N/25 位居民」为主，LLM 次数仅作参考；
  - 日程/地点增加 fail-safe，单人失败不再拖死全员；
  - 解析 `living_area` 三段地址（如 Yuriko 的 house:main room）。
- **涉及文件**：`run_gpt_prompt.py`、`runtime_status.py`、`plan.py`、`action_fastpath.py`、`reverie.py`

### 修复 Step 0 初始规划 NoneType 报错
- **根因**：并行 bootstrap 时同住 NPC（如 John/Jane Lin）触发 `_chat_react`；LLM 无 key 时 `run_gpt_prompt_agent_chat_summarize_relationship` 返回 `None`，`[0]` 触发 `'NoneType' object is not subscriptable`；日志误标为「初始规划失败」。
- **修复**：该 prompt 失败时回退 `fail_safe`；`converse.py` 增加兜底；首日跳过社交反应；`execute.py` 修复无效地址时 `target_tiles`/`path` 为 None；`init_persona_*` 仅在 step 0 调用。
- **涉及文件**：`run_gpt_prompt.py`、`converse.py`、`plan.py`、`execute.py`、`reverie.py`
- **备注**：项目根目录需复制 `.env.example` → `.env` 并填写 `LLM_API_KEY`，否则计划/对话走本地回退。

### UI 可见性优化（侦探模式 + 地图页）
- **根因**：侦探按钮用 `position:fixed; left:16px` 被左侧 340px 日志面板遮挡；地图 `visibility:hidden` 初始化期间完全不可见；指认/结局页继承白底导致浅色字不可读；窄屏三栏布局挤压地图。
- **修复**：侦探 HUD/操作并入右侧栏；居民卡片加「询问」；地图初始化改为半透明而非隐藏；90s 超时强制显示地图；子页面深色主题；侧栏滚动与响应式断点。
- **涉及文件**：`templates/home/home.html`、`templates/detective/accusation.html`、`templates/detective/ending.html`

### 修复 Django 500（Server error occurred）
- **根因**：`detective_start` 重置 `live_session` 时 `shutil.rmtree` 在 Windows 上常被正在运行的 Reverie 占用文件而失败，异常未捕获 → 500；`settings/__init__.py` 在 local 导入失败时会 `import production`（文件不存在）。
- **修复**：`_safe_rmtree` 带重试与只读清除；`detective_start`/`simulator_play`/`detective_play` 捕获 OSError 并跳转 launcher 显示错误；简化 settings 加载；`ALLOWED_HOSTS` 加入 localhost。
- **涉及文件**：`sim_manager.py`、`translator/views.py`、`frontend_server/settings/__init__.py`、`frontend_server/settings/base.py`

### 启动页人口滑块（3–25 自由拖拽）
- **内容**：启动页「小镇人口」由下拉（3/25）改为 range 滑块，可任意选择 3–25 名 NPC；后端从 `base_the_ville_n25` 模板裁剪前 N 位居民（meta / personas / 出生点同步裁剪）。
- **涉及文件**：`sim_manager.py`、`translator/views.py`、`templates/simulator/launcher.html`
- **配置**：`sim_manager.MIN_AGENT_COUNT` / `MAX_AGENT_COUNT`（默认 3 / 25）

### Step-0 LLM 进一步压缩（首动作打包 + max_tokens 修复）
- **内容**：
  1. **Bootstrap 合并首动作地点**：`run_gpt_prompt_bootstrap_daily_plan` 在同一次 JSON 中返回 `sector/arena/game_object`，step 0 不再单独调用 sector/arena/object 三次 LLM。
  2. **跳过首动作 task_decomp**：`bootstrap_skip_task_decomp=True` 时，首个 60 分钟活动不再拆解（后续 step 仍按需 decomp）。
  3. **启发式元数据**：emoji / event triple / object 描述在 bootstrap 首动作用规则生成，省 5 次 LLM/人。
  4. **max_tokens 修复**：非 reasoning 模型（如 `deepseek-v4-flash`）不再把 15 token 的请求强制抬到 4096，短回复显著加速。
  5. **请求延迟归零**：`llm_request_delay_sec=0`；`bootstrap_llm_est_per_agent` 调整为 2。
- **涉及文件**：`action_fastpath.py`（新）、`plan.py`、`run_gpt_prompt.py`、`gpt_structure.py`、`utils.py`
- **预期**：3 人局 step 0 约 **1 次 LLM/人**（并行），总等待从数分钟降至 **~30s–2min**；25 人局从 15–30min 降至 **~3–8min**（视 API 并发与速率限制而定）。
- **配置**：`utils.py` 中 `fast_bootstrap_action`、`bootstrap_skip_task_decomp`、`bootstrap_use_action_heuristics` 均可单独关闭回退旧行为。

### 更新日志：开局 LLM 优化（新老结构对比）

本条目汇总 2026-07-04 当日对「开局慢 / 日志刷屏 / 无观测性」的一揽子改造，便于后续接 `game/` 包时对照。

---

#### 一、优化目标

| 问题 | 旧行为 | 新行为 |
|---|---|---|
| 开局等待过长 | 每个 NPC 串行生成 **24h 逐小时日程**（~25 次 LLM/人） | 懒加载 + bootstrap 打包 + 并行，step 0 显著缩短 |
| Django 日志刷屏 | 前端每帧 `POST /update_environment/` 返回 `-1` | 属正常轮询；**服务器日志 Tab 只展示高等级事件**，不跟终端同步 |
| 无 LLM 消耗可见性 | 无统计 | 左侧面板 Tab「LLM 统计」+ `llm_stats.json` |
| 初始化黑屏/卡顿感 | 地图立即显示但 NPC 不动 | **进度条遮罩**，ready 后再 `revealSimMap()` |

---

#### 二、后端代码结构对比

**旧结构（原版 Generative Agents + Live 改造前）**

```
reverie.py
  start_server()
    for persona in personas:          ← 串行
      persona.move()
        plan()
          _long_term_planning()       ← First day 一次性
            generate_wake_up_hour()           [LLM ×1]
            generate_first_daily_plan()       [LLM ×1]
            generate_hourly_schedule()        [LLM ×16~18，含多样性重试最多 ×3]
          _determine_action()         [LLM ×7~10]
        execute()

gpt_structure.py
  _chat_completion()                  ← 无 token 统计、无共享状态输出

（无 runtime_status / 无 init 进度 / 无前端观测接口）
```

**新结构**

```
reverie.py
  start_server()
    step == 0:
      ThreadPoolExecutor              ← 并行（max_workers 可配）
        _compute_persona_move() × N
    step > 0:
      for persona: move()             ← 仍串行（保对话/反应顺序）

plan.py
  plan()
    _long_term_planning()             ← First day + bootstrap_daily_plan
      run_gpt_prompt_bootstrap_daily_plan()  [LLM ×1：wake_up + daily_req + hourly[]]
      或 legacy：wake_up + daily_plan + ensure_hourly_schedule()
    ensure_hourly_schedule()          ← 每步懒加载到 curr_time + 3h [LLM ×1/小时/人，按需]
    _determine_action()               ← 不变 [LLM ×7~10，step 0 仍保留]

runtime_status.py                     ← 新建
  server_log.json    高等级事件（启动/计划/整点/交谈/错误）
  llm_stats.json     请求数、tokens、费用、最近 30 条
  init_progress.json  percent / message / ready

gpt_structure.py
  _chat_completion()                  ← 埋点 usage → record_llm_call()
                                      ← max_tokens 下限 4096（DeepSeek 推理模型兼容）

utils.py
  persona_plan_max_workers = 8
  bootstrap_daily_plan = True
  llm_price_prompt_per_1m / llm_price_completion_per_1m

environment/frontend_server/
  views.simulator_status()            ← GET：log + llm + init
  home.html                           ← 左侧 Tab + 初始化遮罩进度条
  main_script.html                    ← step0 phase=process；revealSimMap()
```

---

#### 三、LLM 调用链对比（单 NPC，step 0）

| 阶段 | 旧版（预生成全天） | 中间版（懒加载） | 当前版（bootstrap + 并行） |
|---|---|---|---|
| 起床时间 | 1 | 1 | **合并进 bootstrap** |
| 全天粗略计划 | 1 | 1 | **合并进 bootstrap** |
| 逐小时日程 | **16~18**（开局全生成） | **3~5**（仅 curr+3h） | **合并进 bootstrap（1 次 JSON）** |
| 首动作拆解+地点 | 7~10 | 7~10 | 7~10（未打包，待优化） |
| **合计 / 人** | **~25~30** | **~12~17** | **~8~11** |
| **3 人局 step 0** | 串行 ~80 次 LLM，**10~20 min** | 串行 ~40 次，**~16 min**（实测） | 并行 + 打包，**预估 2~6 min** | **~1 次/人，~30s–2min** |
| **25 人局 step 0** | 串行 ~700 次，**2h+** | 串行 ~300 次 | 并行 workers=8，**预估 15~30 min** | **~1 次/人，~3–8min** |

> step 0 剩余大头：`_determine_action` 的 sector/arena/object/task_decomp 等，依赖 maze 与 spatial_memory，尚未并入 bootstrap。

---

#### 四、前后端数据流对比

**旧数据流**

```
浏览器 ──每帧──► POST /update_environment/  ──► 读 movement/{step}.json
         ◄── {"<step>": -1} ──  （后端还在算，终端/Django 日志刷屏）

后端 Reverie ──等──► environment/{step}.json ──► 串行 move ──► movement/{step}.json
（无中间状态文件，前端无法展示进度）
```

**新数据流**

```
浏览器
  ├─ 每 3s ──► GET /simulator_status/  ◄── server_log / llm_stats / init_progress
  ├─ step0 首帧 phase=process ──► POST /process_environment/  （修复：旧版 step0 从 update 起步会死等）
  └─ phase=update ──► POST /update_environment/  ◄── movement/{step}.json
       init.ready ──► revealSimMap() 隐藏遮罩

Reverie step 0
  begin_init(N) ──► init_progress.json（percent 0%）
  ThreadPoolExecutor × N
    init_persona_started/done ──► 进度递增
  movement/0.json 写入
  finish_init() ──► ready=true, percent=100%
```

---

#### 五、前端布局对比

| 区域 | 旧版 | 新版 |
|---|---|---|
| 左侧 | （空白 / 仅地图区） | **340px 面板**：Tab「服务器日志」「LLM 统计」 |
| 中间 | 地图立即显示 | **初始化遮罩 + 进度条**，ready 后显示地图 |
| 右侧 | 居民动态面板 | 不变 |

---

#### 六、关键优化点清单

1. **日程懒加载**（`ensure_hourly_schedule`）：游戏内按需扩展到 curr+3h，避免开局生成 24h。
2. **Bootstrap 打包**（`run_gpt_prompt_bootstrap_daily_plan`）：每人 1 次 JSON 拿 wake_up + daily_req + hourly[]。
3. **Step 0 并行**（`ThreadPoolExecutor`）：多 NPC 同时调 LLM，受 `persona_plan_max_workers` 限制。
4. **观测层**（`runtime_status.py`）：日志/统计/进度写 `temp_storage/*.json`，Django 只读暴露。
5. **DeepSeek 兼容**：`max_tokens` 下限 4096；逐小时 JSON 校验；task_decomp 校验/fail_safe 修复；spatial_memory 地址容错。
6. **UX**：进度条 + 隐藏地图；step 0 从 `process` 发 environment。

---

#### 七、配置项（`reverie/backend_server/utils.py`）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `bootstrap_daily_plan` | `True` | False 则回退 wake_up + daily_plan + 懒加载逐小时 |
| `persona_plan_max_workers` | `8` | step 0 并行上限；遇 429 可降到 3~5 |
| `llm_price_prompt_per_1m` | `2.0` | LLM 统计面板费用估算（CNY/百万 tokens） |
| `llm_price_completion_per_1m` | `3.0` | 同上 |

---

#### 八、尚未优化 / 后续方向

- [x] 将 `_determine_action` 首动作（sector/arena/decomp）打包进 bootstrap 或并行批处理
- [ ] 25 人同类型请求跨 Agent 合并（单 prompt 出 N 份 JSON，注意 token 上限与失败重试）
- [ ] 前端 `timer_max` 调大，降低 `/update_environment/` 轮询频率
- [ ] 按 `技术设计_v2` 接入 `game/` orchestrator，侦探主角与剧本事件

---

#### 九、涉及文件索引

| 模块 | 文件 |
|---|---|
| 计划逻辑 | `persona/cognitive_modules/plan.py` |
| Bootstrap prompt | `persona/prompt_template/run_gpt_prompt.py` |
| LLM 封装/统计 | `persona/prompt_template/gpt_structure.py` |
| 运行时状态 | `runtime_status.py`（新） |
| 主循环 | `reverie.py` |
| 配置 | `utils.py` |
| API | `translator/views.py`、`frontend_server/urls.py` |
| 前端 | `templates/home/home.html`、`main_script.html` |
| 共享状态 | `environment/frontend_server/temp_storage/{server_log,llm_stats,init_progress}.json` |

---

### 并行初始化 + 进度条 + 每 Agent 一次 LLM 打包计划
- **内容**：
  1. **并行 step 0**：`reverie.py` 第 0 步用 `ThreadPoolExecutor` 并行跑各 NPC 的 `persona.move()`，并发上限 `persona_plan_max_workers=8`（`utils.py` 可配）。
  2. **每 Agent 一次 LLM 打包首日计划**：新增 `run_gpt_prompt_bootstrap_daily_plan()`，一次 JSON 返回 `wake_up_hour` + `daily_req` + 当前+3h 的 `hourly` 日程，替代原来的 wake_up + daily_plan + 逐小时 3~5 次调用（`bootstrap_daily_plan=True` 开关）。
  3. **初始化进度**：`runtime_status.py` 写入 `init_progress.json`（percent / message / ready）；`/simulator_status/` 返回 `init` 字段。
  4. **前端加载遮罩**：地图区初始化前进度条遮罩，隐藏 Phaser 画面；收到 step 0 movement 或 `init.ready` 后调用 `revealSimMap()` 展示地图；修复 step 0 首帧从 `process` 发 environment（原 `update` 会导致死等）。
- **涉及文件**：`reverie.py`、`runtime_status.py`、`plan.py`、`run_gpt_prompt.py`、`utils.py`、`views.py`、`home.html`、`main_script.html`
- **备注**：需重启 Reverie 后端生效；**双击 `start.bat` 会自动杀掉旧的 STL-Django / STL-Reverie 窗口、释放 8000 端口及本项目残留 python 进程后再启动**。

### 修复 LLM 统计/日志跨局残留
- **内容**：点击「开始游戏」时 `reset_live_session()` 清空 `temp_storage` 统计文件并写入新 `session_token`；Reverie 检测到 token 变化后调用 `reset_files()` 同步内存计数；修复 `reset_files()` 内嵌套调用 `reset_init()` 导致锁死锁的问题；地图页加载时 UI 先归零。
- **涉及文件**：`sim_manager.py`、`runtime_status.py`、`reverie.py`、`home.html`
- **备注**：需重启 Reverie（或重新 start.bat）以加载 reverie 侧改动。

### start.bat 启动前自动清理旧进程
- **内容**：每次双击 `start.bat` 先停止旧服务再启动：① `taskkill` 关闭 `STL-Django` / `STL-Reverie` 控制台及子进程；② 释放 **8000** 端口；③ PowerShell 结束本项目目录下残留 `reverie.py` / `manage.py runserver` 的 python 进程；等待 2 秒后启动新实例。
- **涉及文件**：`start.bat`
- **备注**：解决「改了代码但旧进程仍在跑」的问题。

### 日程懒加载 + 地图左侧监控面板（服务器日志 / LLM 统计）
- **内容**：
  1. 逐小时日程改为**游戏进行中按需生成**：`_long_term_planning` 只生成起床时间与全天粗略计划并预填睡眠块，新增 `ensure_hourly_schedule()` 在每步 `plan()` 中把日程懒加载到「当前游戏时间 +3 小时」，每小时仅 1 次 LLM 调用；`_determine_action` 的补睡眠逻辑改为仅在全天日程生成完毕后触发。
  2. 新增 `runtime_status.py`：线程安全地把「高等级事件日志」（启动、计划生成、整点推进、NPC 交谈、LLM 错误，不含逐步刷屏）和「LLM 统计」（请求数/失败数/输入输出 tokens/预估费用/最近 30 条请求）原子写入 `temp_storage/server_log.json` 与 `llm_stats.json`；`gpt_structure._chat_completion` 埋点采集 usage。
  3. Django 新增 `/simulator_status/` 接口；地图页左侧新增 340px 面板，顶部两个 Tab（服务器日志 / LLM 统计），每 3 秒轮询刷新。
  4. 顺带修复三个 DeepSeek 兼容问题：推理模型 max_tokens 太小导致回复为空（统一抬到 4096 下限）；逐小时日程 prompt 改走结构化 JSON 输出并校验；task_decomp 的校验函数原本恒真、fail_safe 形状错误导致解包崩溃；LLM 幻觉地点导致 `spatial_memory` 解包崩溃（改为容错返回空 + arena 白名单兜底）。
- **涉及文件**：
  - `reverie/backend_server/persona/cognitive_modules/plan.py`
  - `reverie/backend_server/runtime_status.py`（新建）
  - `reverie/backend_server/persona/prompt_template/gpt_structure.py`
  - `reverie/backend_server/persona/prompt_template/run_gpt_prompt.py`
  - `reverie/backend_server/persona/memory_structures/spatial_memory.py`
  - `reverie/backend_server/reverie.py`、`reverie/backend_server/utils.py`（新增计费单价配置，勿提交）
  - `environment/frontend_server/translator/views.py`、`frontend_server/urls.py`
  - `environment/frontend_server/templates/home/home.html`
- **备注**：已用 3 人局真实跑通第 0 步（movement/0.json 产出、0 失败、日程只生成到当前 +3h）。DeepSeek 推理模型单次调用 10s+ 属于模型侧延迟，后续可考虑各 NPC 规划并行化进一步提速。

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

### 修复 Live 模式 NPC 不动
- **内容**：重置时清空 `environment/*.json` 避免后端抢跑；用 `init_positions.json` 供地图初始位置；前端显示「等待后端计算」；3 人模式从预热存档复制日程以缩短首次 LLM 等待。
- **涉及文件**：
  - `environment/frontend_server/sim_manager.py`
  - `environment/frontend_server/translator/views.py`
  - `environment/frontend_server/templates/home/main_script.html`
  - `environment/frontend_server/templates/simulator/launcher.html`
  - `reverie/backend_server/reverie.py`
  - `WORK_LOG.md`

### 地图页 UI 黑色主题 + 随机皮肤
- **内容**：地图居中带边框为主视觉，右侧居民面板显示行动/位置/对话；全员从 `assets/characters/` 随机分配立绘皮肤。
- **涉及文件**：
  - `environment/frontend_server/templates/home/home.html`
  - `environment/frontend_server/templates/home/main_script.html`
  - `environment/frontend_server/sim_manager.py`
  - `environment/frontend_server/translator/views.py`
  - `WORK_LOG.md`

### 上传项目至 GitHub
- **内容**：初始化 Git 仓库并推送至 [SmallTownLiars](https://github.com/lalala32979/SmallTownLiars)；排除 `reverie/backend_server/utils.py`（API Key）及运行时 `storage/`、`compressed_storage/`；配置 Git HTTP 代理 `127.0.0.1:7890` 解决 Clash fake-ip 下推送超时问题。
- **涉及文件**：`.gitignore`、`WORK_LOG.md`
- **备注**：克隆后需在本地新建 `reverie/backend_server/utils.py` 并填入 API Key；地图资源 `static_dirs/` 未纳入版本库，需自行准备或从原项目复制。

### 单一启动入口 + 移除 Demo
- **内容**：新增唯一 `start.bat`；删除 `start_all/start_django/start_reverie/start_demo/open_simulator`；网页启动器合并为「选人数 → 开始游戏」一步；移除 demo 路由、视图与模板。
- **涉及文件**：
  - `start.bat`（新增）
  - `environment/frontend_server/templates/simulator/launcher.html`
  - `environment/frontend_server/translator/views.py`
  - `environment/frontend_server/frontend_server/urls.py`
  - `.cursor/rules/generative-agents-context.mdc`
  - 删除：`start_*.bat`、`open_simulator.*`、`templates/demo/*`
  - `WORK_LOG.md`

### 清理废弃缓存与 Demo/Replay 遗留
- **内容**：删除 17 份 `July1_*` 调试存档、`demo_0001`、`live_session` 运行时数据、`compressed_storage/`；移除 replay 路由/视图、存档管理 API、warm-start 依赖；删除 `compress_sim_storage.py`、`run_sim.py`、`test.py`、`defunct_run_gpt_prompt.py`、`persona_state` 模板。
- **涉及文件**：
  - `environment/frontend_server/sim_manager.py`
  - `environment/frontend_server/translator/views.py`
  - `environment/frontend_server/frontend_server/urls.py`
  - `environment/frontend_server/templates/home/home.html`
  - `.gitignore`
  - 删除：`reverie/compress_sim_storage.py`、`reverie/backend_server/run_sim.py`、`reverie/backend_server/test.py`、`reverie/backend_server/persona/prompt_template/defunct_run_gpt_prompt.py`、`templates/persona_state/persona_state.html`
  - 数据清理：`storage/` 仅保留 `base_the_ville_*` 两个模板
  - `WORK_LOG.md`

### 修复 simulator_play 语法错误
- **内容**：`simulator_play` 中 `redirect(...)` 缺少右括号导致 Django 启动即崩溃（SyntaxError）；补全后 `manage.py check` 通过。
- **涉及文件**：`environment/frontend_server/translator/views.py`、`WORK_LOG.md`

### 本阶段总结（实时 Live 模式改造完成）
- **当前状态**：
  - 唯一入口 `start.bat` → 浏览器选人数 → 「开始游戏」直接进地图
  - Reverie 实时循环自动推进（`utils.py: realtime_mode=True`，每步约 2 秒），不保存进度，Ctrl+C 清理 `live_session`
  - 地图页为黑色主题：地图居中带边框，右侧居民面板（行动/位置/对话），NPC 随机分配 `assets/characters/` 皮肤
  - Demo、replay、存档管理、旧启动脚本已全部移除
- **已知问题（2026-07-04 更新后）**：
  - step 0 仍需等待 LLM（3 人约 **2~6 分钟**，25 人约 **15~30 分钟**，取决于 API 延迟与 `persona_plan_max_workers`）；期间 `/update_environment/` 返回 `-1` 属正常，**Django 终端仍可能较吵**，但左侧日志 Tab 已过滤
  - `_determine_action` 首动作仍占 step 0 大量 LLM 调用，尚未打包
  - DeepSeek 429 时需调低 `persona_plan_max_workers`
- **下一步（新坑）**：按 `技术设计_v2` 实现 `game/` 包——orchestrator 状态机、侦探主角单位、剧本事件（首关「昨夜的酒吧」），通过 `stl_inbox/outbox` 与 Reverie 通信；可选继续打包 `_determine_action` 与跨 Agent 批请求

## 2026-07-04

### 时间倍率 + 调试面板
- **内容**：将 Live 模式时间比例改为 **2 分钟真实 ≈ 1 游戏小时**（`sec_per_step=60`，每步真实等待 2 秒）；新增 `sim_debug.json` 与左栏「运行状态」Tab；右侧栏显示 `HH:MM` 游戏时间与 Step。
- **涉及文件**：`utils.py`、`sim_manager.py`、`runtime_status.py`、`reverie.py`、`views.py`、`home.html`、`main_script.html`、模板 `meta.json`
- **备注**：需重新 `start.bat` 后生效；旧 Reverie 进程仍用内存中的 `sec_per_step=10` 直到重启。

### 初始化进度条修复
- **内容**：规划阶段按「进行中居民」显示中间进度（3 人并行约 50%）；step 0 轮询 `update_environment` 时附带 `init` 字段（每帧刷新）；遮罩可见时 `/simulator_status/` 改为 400ms 轮询；地图仅在 `init.ready` 后显示。
- **涉及文件**：`runtime_status.py`、`reverie.py`、`views.py`、`home.html`、`main_script.html`

### 开局进度按 LLM 请求数 + 最近请求详情
- **内容**：进度条按 `llm_done/llm_total` 推进（每位居民预估 10 次，超出自动扩容）；每次 `_chat_completion` 记录 prompt/response；LLM 统计「最近请求」ⓘ 按钮可弹窗查看请求体与返回值，悬停显示摘要。
- **涉及文件**：`utils.py`、`runtime_status.py`、`gpt_structure.py`、`home.html`、`sim_manager.py`

### 夜间快进（无睡眠）
- **内容**：新增 `time_policy.py`；游戏时间进入 0:00–7:59 自动跳到当日 8:00；日程不再生成/执行睡觉，LLM bootstrap 仅规划 8:00 起活动。
- **涉及文件**：`utils.py`、`time_policy.py`、`reverie.py`、`plan.py`、`run_gpt_prompt.py`、`home.html`
- **配置**：`night_skip_enabled=True`，`day_start_hour=8`

### 界面汉化
- **内容**：启动页/地图页/错误页/start.bat/后端报错与状态展示全面中文化；Django `LANGUAGE_CODE=zh-hans`；README 增加中文快速开始。
- **涉及文件**：`home.html`、`launcher.html`、`error_start_backend.html`、`base.html`、`main_script.html`、`landing.html`、`start.bat`、`sim_manager.py`、`views.py`、`runtime_status.py`、`gpt_structure.py`、`reverie.py`、`settings/base.py`、`README.md`
- **未改**：LLM prompt 模板（需英文以保证生成质量）；居民行动/对话内容为模型实时输出。

### LLM 请求列表扩展 + 筛选
- **内容**：每条请求记录 `call_type` / `owner` / `category`；`run_gpt_prompt_*` 自动打标；双行 UI（类型+归属+摘要）；快速筛选：全部/失败/NPC/世界观 + NPC/类型下拉。
- **涉及文件**：`runtime_status.py`、`llm_prompt_tags.py`、`reverie.py`、`plan.py`、`home.html`

### 抽离部署包 generative_agents-main-copy
- **内容**：将可独立运行的关键代码复制到 `../generative_agents-main-copy`（约 41 MB、1723 文件）；含 reverie、Django 前端、static_dirs、base 模板；排除 venv/.git/运行时缓存；API Key 改为 `utils.py.example` 模板。
- **涉及文件**：
  - `generative_agents-main-copy/`（新目录）
  - `generative_agents-main-copy/setup.bat`、`DEPLOY_README.md`
  - `WORK_LOG.md`

### 部署包增量同步（补全 LLM 优化改动）
- **内容**：原抽离完成后源项目又新增 `action_fastpath.py` 及 step-0 优化；同步 8 个过期/缺失文件至 copy，并刷新 `utils.py.example`（含 `fast_bootstrap_action` 等配置）。
- **涉及文件**：`generative_agents-main-copy/reverie/backend_server/persona/cognitive_modules/action_fastpath.py` 等 8 项 + `utils.py.example`

### LLM 统计面板优化（中文概览）
- **内容**：后端 `runtime_status.py` 新增 `analytics` 聚合（成功率、平均耗时、按类型/居民/分类排行、最近一次请求）；前端「模型统计」Tab 改为概览卡片 + 词元条形图 + 双列排行 + 最近一条摘要。
- **涉及文件**：`reverie/backend_server/runtime_status.py`、`environment/frontend_server/templates/home/home.html`
- **备注**：需重启 `start.bat` 后生效；旧后端无 `analytics` 时前端会本地推算基础指标。

### 修复 start.bat 闪退 + Token 术语
- **内容**：`start.bat` 改为纯 ASCII（避免 UTF-8 中文在 GBK cmd 下破坏命令解析）；进程清理抽到 `scripts/stop_stl.ps1`。LLM 面板专有名词改回英文（Token / Prompt / Completion / tok）。修复 `resetUiOnNewGame` 引用已删除 DOM 导致的 JS 报错。
- **涉及文件**：`start.bat`、`scripts/stop_stl.ps1`、`home.html`

### LLM 全链路中文化（请求 + 回复）
- **内容**：`utils.py` 新增 `llm_locale_zh=True`；`prompt_locale.py` 统一 system 提示与中文模板路径；`gpt_structure.py` 注入中文 system/user 包装；36 个 `*_zh/` prompt 模板；bootstrap/plan 内联 prompt 改中文；解析器兼容中文回答。
- **涉及文件**：`utils.py`、`prompt_locale.py`、`gpt_structure.py`、`install_zh_templates.py`、`v2_zh/`、`v1_zh/`、`v3_ChatGPT_zh/`、`run_gpt_prompt.py`、`plan.py`
- **备注**：地图 sector/arena/object 名仍保留英文；JSON 结构键名不变。关闭中文：`llm_locale_zh = False`。

### 修复 25 人开局崩溃
- **原因**：新游戏重建 `live_session` 后 Reverie 内存里仍是旧居民数；`set_active_sim()` 还会抹掉 `session_token`。
- **内容**：`reverie.py` 检测 roster 不一致时从磁盘重载居民；`views.py` 去掉多余的 `set_active_sim`；环境帧缺少居民时跳过并告警。
- **涉及文件**：`reverie.py`、`translator/views.py`、`sim_manager.py`

### 修复地图镜头/小地图无法交互
- **原因**：初始化遮罩层 `pointer-events` 未关闭时拦截点击；小地图在 Phaser canvas 下层；`map-hidden` 用 `visibility:hidden` 导致点击穿透。
- **内容**：遮罩隐藏时强制 `pointer-events:none`；小地图移出 `#game-container` 并提高 z-index；`revealSimMap` 幂等关闭遮罩；Phaser 创建后补拉 init 状态。
- **涉及文件**：`home.html`、`main_script.html`

## 2026-07-05

### 修复初始化进度条失效
- **根因**：剧本 Boot 阶段无进度上报；`begin_init` 重复调用清零进度；`session_token` 不匹配导致倒计时/揭地图不触发。
- **修复**：新增 `boot` 阶段进度（`begin_boot_init` / `set_boot_progress`）；`begin_init` 同局不重复清零；前端 `scenario_ready` 可触发倒计时；进度条支持 boot 阶段动画。
- **涉及文件**：`runtime_status.py`、`scenario.py`、`home.html`

### 修复「再来一局」后侧栏遮罩不消失
- **根因**：旧局 `init.ready=true` 误触发解锁后，Reverie 重置又锁回；或新局 ready 与页面 session 不匹配。
- **修复**：`init_progress` 写入 `session_token`；前端仅在本局 token 匹配时解锁；解锁后不再重复加锁；`revealSimMap` / `scenario_ready` 时强制解除遮罩。
- **涉及文件**：`sim_manager.py`、`runtime_status.py`、`views.py`、`home.html`、`main_script.html`

### 左右侧栏初始化遮罩
- **内容**：初始化完成前左侧日志/模型面板与右侧居民面板加盖遮罩，禁止一切点击；进度文案与中央初始化同步。
- **涉及文件**：`environment/frontend_server/templates/home/home.html`

### 日常规划并入 Boot 初始化
- **内容**：`prebootstrap_personas_at_case_boot` 在剧本注入后为 core NPC 一次性生成可执行日程；开局 `move()` 不再重复 bootstrap LLM；居民线程等待 `scenario_ready`；询问按钮在 `interview_ready` 前禁用。
- **涉及文件**：`plan.py`、`scenario.py`、`reverie.py`、`orchestrator.py`、`scratch.py`、`sim_manager.py`、`home.html`

### 修复「再来一局」仍显示结案状态
- **根因**：按钮仅跳转启动页未重置会话；Reverie 内存 `game_phase`/`game_over` 未清；`boot` 在已有 scenario 时跳过重新生成；`stl_outbox/_state.json` 残留终局状态。
- **修复**：新增 `/detective_replay/` 一键重开；`reset_detective_session` 写入全新 `_state.json`；`reset_detective_runtime` + boot 时强制重置并重新注入剧本。
- **涉及文件**：`views.py`、`urls.py`、`sim_manager.py`、`orchestrator.py`、`reverie.py`、`home.html`、`ending.html`

### 侦探模式：6–12 人 + 两次指认终局
- **内容**：居民人数下限改为 6（上限 12）；每局最多指认 2 次，完美破案可提前结束；终局 NPC 冻结、公布真相与 Token 消耗，结局 UI 仅保留「再来一局」。
- **涉及文件**：`sim_manager.py`、`views.py`、`models.py`、`npc_ops.py`、`detective.py`、`orchestrator.py`、`reverie.py`、`home.html`、`game/tests/test_accuse.py`

- **根因**：精灵锚点在瓦片中心/脚底，但 `applyMovement` 把目标设为瓦片左上角；`reportEnvironmentLive` 用 `Math.ceil(px/32)` 上报，动画中途会多报一格，后端路径与前端位置反复打架，表现为走不动或抖动。
- **内容**：新增 `tileToWorld` / `worldToTile` 统一转换；移动目标、出生点、位置上报均走同一套坐标；上报用 `floor` 避免动画未走完就跳格。
- **涉及文件**：`environment/frontend_server/templates/home/main_script.html`

### Git 提交并推送 v2 全量改动
- **内容**：将 STL v2 侦探模式、game 包、中文 prompt、前端/UI、start.bat 等 136 文件改动提交至 `origin/main`（commit `90f6fb7`）；`.gitignore` 补充排除运行时日志、`.stl_run.json`、`llm_runtime.json` 等敏感/临时文件。
- **涉及文件**：全仓库；远程 `https://github.com/lalala32979/SmallTownLiars.git`

### 「再来一局」改回启动页选人数
- **内容**：结案/结局「再来一局」不再走 `/detective_replay/` 一键重开，改为跳转 `/simulator/?mode=detective`，由玩家重新选人数并点「开始侦探游戏」走完整 `reset_detective_session` 流程。
- **涉及文件**：`home.html`、`ending.html`、`views.py`
