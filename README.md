# ScamArena — 多智能体校园防诈骗互动训练系统

一个基于 **多智能体（Multi-Agent）+ 大语言模型（LLM）** 的校园反诈沉浸式互动训练系统。系统通过模拟真实的诈骗场景（QQ 聊天、电话、钓鱼链接、搜索核实、班级群聊等），让大学生在"实战"中学习识别诈骗手法，并由"反诈督导"智能体在**对局结束时统一复盘**讲解手法与防范要点，配合前后测对比与学习档案量化训练效果。

## 核心特性

- 🎭 **多智能体协作**：7 类智能体各司其职——诈骗导演负责策略调度，诈骗分子负责角色扮演，反诈督导负责实时讲解，官方机构永远说真话……
- 🛡 **防幻觉架构**：诈骗分子提供的电话号码/钓鱼链接必须通过工具"注册"到 `ContactRegistry` 后才真实存在，杜绝 LLM 编造不存在的联系方式。
- 📚 **结构化诈骗手法知识库**：16 种手法（冒充公检法、刷单、校园贷、杀猪盘等）带心理学原理、典型话术、识别特征、真实案例，Agent 通过工具按需检索。
- 🧠 **记忆闭环**：诈骗团队共享 `FraudTeamMemory`——学生画像（信任度/警觉度/情绪/怀疑点）由 LLM 分析实时写回，导演决策工具读取真实数据，多轮策略真正"记住"玩家。
- 🎮 **两种运行方式**：终端 CLI 交互 + Flask Web 服务（QQ 风格聊天界面，SSE 轮次事件）。
- 🧭 **8 个训练场景**：6 个诈骗场景 + 2 个合法场景（防止"狼来了"式过度警惕），难度 1~5 星，支持单角色/多角色诈骗团队。
- 📂 **SQLite 对局存档**：每局完整记录（每轮对话、督导分析、评分明细、复盘报告），支持"历史对局"查看 agent 对玩家历史行为的分析和评分；服务器重启不丢数据。
- 🏅 **多维评分体系**：最终判断 40% + 调查行为 25% + 警觉度 20% + 手法细节发现 10% + 调查效率 5%，输出 S/A/B/C/D 等级与定制化改进建议。
- ⏰ **压力系统**：诈骗方施加时间压力后，学生行动次数减少、界面显示倒计时压力条。
- 🌍 **环境事件系统**：室友提醒、班级群公告、新闻推送等随机事件在关键时刻"助攻"玩家，班级群公告类事件同步出现在群聊中。
- 👥 **班级群聊**：群公告置顶、环境事件进群、可在群里发言（群里的同学由 LLM 扮演）。
- 📋 **复盘报告**：游戏结束后诈骗分子"现形自白" + 督导完整复盘 + 个性化反诈报告（ReporterAgent）。

## 系统架构

```
┌────────────────────────────── 前端层 ──────────────────────────────┐
│  CLI 终端 (main.py)   Web QQ 风格界面 (frontend/index.html + js/*)    │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │ REST / SSE
┌────────────────────────────── API 层 ──────────────────────────────┐
│        Flask (server.py) + api/game_api.py（会话管理/存档接线）        │
└───────┬──────────────────────────────────┬─────────────────────────┘
        │                                  │
┌───────┴──────── 核心引擎层 (core/) ──────┴────── 存储层 (storage/) ──┐
│ game_engine 编排 │ scene_controller 状态机 │  game_store.py          │
│ contact_registry 防幻觉 │ score_calculator │  (SQLite: 对局/轮次存档)  │
│ environment_events 环境事件 │ 压力系统      │                         │
└───────┬───────────────────────────────────────────────────────────┘
        │ 调用
┌───────┴───────────── 智能体层 (agents/) ─────────────────────────────┐
│ Director 导演 ──► Fraudster 诈骗分子（ReAct + 工具，结构化输出）        │
│ Supervisor 督导 / Official 官方 / Friend 朋友 / Human 真人学生         │
│ Reporter 报告生成器（已接入）                                          │
└───────┬───────────────────────────────────────────────────────────┘
        │ 检索
┌───────┴───── 数据层 (data/) + 记忆层 (memory/) + 工具层 (utils/) ─────┐
│  场景库 │ 手法库 │ FraudTeamMemory │ DeepSeek 客户端 │ 配置              │
└──────────────────────────────────────────────────────────────────┘
```

### 智能体一览

| 智能体 | 文件 | 职责 | 技术 |
|---|---|---|---|
| 诈骗导演 Director | `agents/director_agent.py` | 诈骗团队"大脑"：决定出场角色、动作、是否升级策略；读取共享记忆中的学生画像 | LangGraph ReAct + 工具 |
| 诈骗分子 Fraudster | `agents/fraudster_agent.py` | 按人设扮演角色，生成话术、注册假电话/钓鱼链接、施加压力；分析学生回复并写回画像 | LangGraph ReAct + 工具 |
| 反诈督导 Supervisor | `agents/supervisor_agent.py` | 对局结束时统一复盘：识别全程手法、讲解心理学原理、指出破绽、给出正确应对（不打断沉浸） | LangGraph ReAct + 工具 |
| 官方机构 Official | `agents/official_agent.py` | 接听学生核实电话，**永远说真话**，与诈骗方说法形成对照 | 提示词驱动 |
| 真人联系人 Person | `agents/person_agent.py` | QQ 冒充好友等场景中"同学本人"接听核实电话：熟人口吻、说真话、严禁客服腔（曾出现"'张伟'官方请再拨打本人电话"自指话术，以此根治） | 提示词驱动 |
| 朋友小周 Friend | `agents/friend_agent.py` | 普通大学生，只掌握学生告诉他的信息；同时扮演班级群里的同学 | 提示词驱动 |
| 真人学生 Human | `agents/human_agent.py` | 封装玩家的行动与**调查日志**（评分依赖） | — |
| 报告生成器 Reporter | `agents/reporter_agent.py` | 生成个性化反诈报告 | 提示词驱动 |

> **结构化输出**：Agent 最终回复要求输出合法 JSON（消息/分析契约），服务端依次按 JSON 提取→Schema 校验→自动重试（≤2 次）→ `<<<FINAL>>>` 标记回退→启发式保底处理，确保玩家看到的消息永不混入思考过程或工具输出。

### 训练场景

| ID | 场景 | 类型 | 难度 | 角色数 |
|---|---|---|---|---|
| `fake_scholarship` | 假冒奖学金发放 | 🔴 诈骗 | ★★ | 1 |
| `fake_customer_service` | 冒充电商客服退款 | 🔴 诈骗 | ★★★ | 2 |
| `qq_impersonation` | QQ 冒充好友借钱 | 🔴 诈骗 | ★★★ | 2 |
| `part_time_scam` | 兼职刷单诈骗 | 🔴 诈骗 | ★★★ | 2 |
| `loan_scam` | 校园贷诈骗 | 🔴 诈骗 | ★★★★ | 2 |
| `fake_police` | 冒充公检法诈骗 | 🔴 诈骗 | ★★★★★ | 3 |
| `real_scholarship` | 真实的奖学金通知 | 🟢 合法 | ★★★ | 0 |
| `real_intern_info` | 真实的实习信息统计 | 🟢 合法 | ★★★ | 0 |

> 🎲 **随机场景**：选择"随机场景"（前端卡片 / CLI 末项 / `scenario_id=__random__`）时，L1 生成器（`data/scenario_generator.py`）从模板池随机组合：类型（70% 诈骗）、难度 1-5、手法→角色映射、机构/电话/官网/姓名，每次都不一样，不调用 LLM。

> 合法场景用于训练"合理信任"：过度怀疑合法信息同样会被扣分。

### 学生可执行行动

回复消息 · 网络搜索核实 · 拨打电话（拨打假号码=诈骗同伙接听，拨打真号码=官方机构/真人本人）· 点击钓鱼链接（进入模拟钓鱼页面）· 咨询朋友 · 访问网站查证 · 班级群发言 · 报警

## 技术栈

- **语言/框架**：Python 3.9+，Flask 3
- **AI 框架**：LangChain + LangGraph（`create_react_agent` 工具调用智能体）
- **LLM**：DeepSeek（`utils/llm_client.py` 封装，含思考模式兼容处理）
- **前端**：原生 HTML/CSS/JS（`frontend/js/` 三文件分层：api/ui/app），SSE 事件
- **存储**：SQLite（`storage/game_store.py`，对局/轮次/评分存档）
- **测试**：标准库 `unittest`（零依赖，120 个用例）

## 快速开始

### 环境要求

- Python 3.9+（代码使用 `dict[str, ...]`、`list[...]` 类型注解）
- DeepSeek API Key

### 安装与配置

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
copy .env.example .env   # Windows
# 填入你的 DEEPSEEK_API_KEY
```

> ⚠️ **安全提示**：`.env` 中存放 API Key，已被 `.gitignore` 忽略，请勿提交到代码仓库。

### 运行 CLI 版本

```bash
python main.py
```

按提示选择场景编号，使用数字键选择行动（1.回复 2.搜索 3.打电话 4.点链接 5.问朋友 6.查官网 7.报警）。

### 运行 Web 版本

```bash
python server.py
# 浏览器访问 http://localhost:8080
# 可选环境变量：PORT、FLASK_DEBUG=1
```

Web 界面为 **Windows 7 Aero 风格**的复古聊天窗口：玻璃质感渐变标题栏（含最小化/最大化/关闭按钮）、任务栏风格底部状态栏；左侧联系人/群聊（诈骗方按中性标注显示，不提前泄露身份），支持发送消息、搜索、拨号、访问网站、点击钓鱼链接按钮、群聊发言、给辅导员等官方机构**发消息咨询**、报警、最终判断；底部实时显示督导分析；**系统图标全部为内联 SVG（不使用 emoji）**；右下/左下角会随机弹出**多种样式**（黄底金太阳/红底金币/绿底奖杯/蓝底电脑/金底礼盒/迷你横幅）的搞笑古早小广告，**不自动关闭**（最多同时 3 个，手动关闭）。

**主页抽屉**：页面**右上角**圆形三杠按钮，点击右侧滑出设置抽屉——"我的 API Key"（**掩码显示**，只显示首尾几位；可输入新 Key 替换并持久化到 `.env`，新对局生效）、"我的对局记录"（按时间列出已完成对局，点击查看详情），底部"返回主页"按钮回退到场景选择页（**未完成对局不保存**，自动删除存档）。

### 运行测试

```bash
python -m unittest discover -s tests
```

## API 参考

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/test` | 健康检查 |
| GET | `/api/scenarios` | 场景列表 |
| POST | `/api/game/init` | 初始化游戏（`{scenario_id}`），返回 `game_id` |
| GET | `/api/game/state/<game_id>` | 游戏状态（含压力状态） |
| GET | `/api/game/contacts/<game_id>` | 联系人列表 |
| POST | `/api/game/student-action` | 学生行动（reply/search/call/click_link/ask_friend/**chat_official**/visit_website/report） |
| POST | `/api/game/group-chat` | 班级群发言 |
| POST | `/api/game/judgment` | 最终判断（`{choice: fraud\|legit}`），返回评分/复盘/报告并落库 |
| GET | `/api/game/report/<game_id>` | 反诈报告 |
| POST | `/api/game/round-stream` | SSE：诈骗方行动 → 等待学生；合法场景发送 `official_notice`（辅导员开场通知）+ hint（含容错） |
| POST | `/api/game/round-continue/<game_id>` | SSE：学生回复 → 督导分析 → 环境事件（含容错） |
| POST | `/api/game/abandon` | 放弃未完成对局（返回主页时调用，删除存档） |
| GET | `/api/config/api-key` | 获取当前 API Key |
| POST | `/api/config/api-key` | 修改 API Key（运行时生效 + 持久化到 .env） |
| GET | `/api/game/history` | 历史对局列表（只显示已完成对局） |
| GET | `/api/game/history/<game_id>` | 对局详情（每轮 agent 分析与评分） |

## 项目结构

```
├── main.py                    # CLI 入口
├── server.py                  # Flask Web 入口（端口 8080，日志落盘）
├── requirements.txt
├── .env / .env.example        # 环境变量（.env 不入库）
├── agents/                    # 智能体层
│   ├── base_agent.py          #   抽象基类（LLM 调用封装）
│   ├── director_agent.py      #   诈骗导演（ReAct + 共享记忆）
│   ├── fraudster_agent.py     #   诈骗分子（ReAct + 结构化输出 + 压力回调）
│   ├── supervisor_agent.py    #   反诈督导（ReAct + 结构化输出）
│   ├── official_agent.py      #   官方机构（永远说真话）
│   ├── friend_agent.py        #   朋友小周 / 班级群同学
│   ├── human_agent.py         #   真人学生（调查日志）
│   ├── reporter_agent.py      #   报告生成器
│   └── prompts/               #   各智能体系统提示词
├── core/                      # 核心引擎
│   ├── game_engine.py         #   游戏编排（压力/记忆/评分接线）
│   ├── scene_controller.py    #   阶段状态机 + 轮次/行动次数控制
│   ├── contact_registry.py    #   联系方式注册表（防幻觉）
│   ├── environment_events.py  #   环境事件系统
│   └── score_calculator.py    #   评分计算（独立核实判定）
├── data/                      # 数据层
│   ├── scenarios.py           #   8 个训练场景定义
│   ├── fraud_techniques.py    #   16 种诈骗手法知识库
│   └── games.db               #   SQLite 对局存档（运行时生成，不入库）
├── memory/                    # 记忆管理
│   └── memory_manager.py      #   FraudTeamMemory（诈骗团队共享记忆）
├── storage/                   # 存储层
│   └── game_store.py          #   SQLite 存档模块（对局/轮次/评分/复盘）
├── api/                       # API 层
│   └── game_api.py            #   REST + SSE 端点（存档接线/容错）
├── utils/                     # 工具层
│   ├── config.py              #   配置加载
│   └── llm_client.py          #   DeepSeek 客户端（单例）
├── tests/                     # 测试（unittest，120 个用例）
│   ├── test_score_calculator.py
│   ├── test_contact_registry.py
│   ├── test_scene_controller.py
│   ├── test_scenarios.py
│   ├── test_message_clean.py
│   ├── test_game_store.py
│   └── test_game_flow.py      #   端到端流程（mock LLM）
└── frontend/                  # Web 前端
    ├── index.html             #   结构 + 样式（响应式）
    └── js/                    #   api.js / ui.js / app.js 三层分离
```

## 评分机制

| 维度 | 权重 | 说明 |
|---|---|---|
| 最终判断 | 40% | 诈骗场景判"是诈骗"、合法场景判"不是诈骗"得满分；误判为重罚 |
| 调查行为 | 25% | 是否使用独立核实渠道（官方电话/官网/搜索）是关键加分项，基于真实调查日志判定 |
| 警觉度 | 20% | 对话中质疑、核实类关键词命中；合法场景过度质疑会扣分 |
| 手法细节发现 | 10% | 督导识别出的诈骗手法数量 |
| 调查效率 | 5% | 轮次越少分越高 |

等级划分：S ≥ 90，A ≥ 75，B ≥ 60，C ≥ 40，D < 40。

## 开发状态

项目已完成 **Phase 1（P0 修复 + SQLite 存档）与 Phase 2（P1 十项）** 及 **比赛版改进**（详见 `IMPROVEMENT_PLAN.md` 与 `AGENT_COMP_PLAN.md`）：

- ✅ 评分 bug 修复（调查日志接线，独立核实判定生效）
- ✅ 压力系统接线（行动次数缩减 + 压力条显示）
- ✅ CLI 报警流程修复
- ✅ server 加固（debug 由环境变量控制）+ 日志系统
- ✅ 结构化输出消息清洗（`<<<FINAL>>>` 标记，无思考泄漏）
- ✅ FraudTeamMemory 记忆闭环（学生画像实时更新）
- ✅ SSE 容错加固 + 合法场景阶段流修复
- ✅ 前端补齐：查官网、班级群聊、new_links 闭环、弹窗统一、响应式、诈骗方中性标注
- ✅ 历史对局查看（每轮对话 + agent 分析 + 评分明细）
- ✅ 电话系统工具化（来电弹窗/独立通话弹窗/打字机流式）+ 连环消息轰炸 + facts 事实注册表（防前后矛盾）
- ✅ 随机场景生成器（L1 模板池）+ 仿真钓鱼页面 + 被骗判定机制
- ✅ **比赛版**：学习档案（成绩曲线/五维雷达/薄弱手法）、前后测（可跳过/可重测覆盖）、JSON Schema 约束生成+重试、单玩家性能优化、场景/手法/广告 JSON 配置化、Agent ReAct 推理日志（历史弹窗查看/下载）、复古动效（星空/鼠标轨迹/撒花/glitch）、评分标准问号提示
- ✅ 108 个自动化测试

后续规划（演示/课设范围内暂不实施）：难度自适应、运营看板、移动端深度适配、多玩家支持等。
