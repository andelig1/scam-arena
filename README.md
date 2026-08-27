# ScamArena — 多智能体校园防诈骗互动训练系统

> GitHub 仓库名：`scam-arena` ｜ 中文名：诈骗演练场

一个基于 **多智能体（Multi-Agent）+ 大语言模型（LLM）** 的校园反诈沉浸式互动训练系统。系统通过模拟真实的诈骗场景（QQ 聊天、电话、钓鱼链接、搜索核实等），让大学生在"实战"中学习识别诈骗手法，并由"反诈督导"智能体在每一轮对话后即时讲解手法与防范要点。

## 核心特性

- 🎭 **多智能体协作**：7 类智能体各司其职——诈骗导演负责策略调度，诈骗分子负责角色扮演，反诈督导负责实时讲解，官方机构永远说真话……
- 🛡 **防幻觉架构**：诈骗分子提供的电话号码/钓鱼链接必须通过工具"注册"到 `ContactRegistry` 后才真实存在，杜绝 LLM 编造不存在的联系方式。
- 📚 **结构化诈骗手法知识库**：15 种手法（冒充公检法、刷单、校园贷、杀猪盘等）带心理学原理、典型话术、识别特征、真实案例，Agent 通过工具按需检索。
- 🎮 **两种运行方式**：终端 CLI 交互 + Flask Web 服务（QQ 风格聊天界面，SSE 流式轮次）。
- 🧭 **8 个训练场景**：6 个诈骗场景 + 2 个合法场景（防止"狼来了"式过度警惕），难度 1~5 星，支持单角色/多角色诈骗团队。
- 🏅 **多维评分体系**：最终判断 40% + 调查行为 25% + 警觉度 20% + 手法细节发现 10% + 调查效率 5%，输出 S/A/B/C/D 等级与定制化改进建议。
- 🌍 **环境事件系统**：室友提醒、班级群公告、新闻推送等随机事件在关键时刻"助攻"玩家。
- 📋 **复盘报告**：游戏结束后诈骗分子"现形自白" + 督导完整复盘 + 个性化反诈报告。

## 系统架构

```
┌────────────────────────────── 前端层 ──────────────────────────────┐
│  CLI 终端交互 (main.py)        Web QQ 风格聊天界面 (frontend/index.html) │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │ REST / SSE
┌────────────────────────────── API 层 ──────────────────────────────┐
│          Flask (server.py)  +  api/game_api.py（游戏会话管理）          │
└──────────────────────────────────┬──────────────────────────────────┘
┌────────────────────────── 核心引擎层 (core/) ────────────────────────┐
│  game_engine 游戏编排 │ scene_controller 阶段状态机 │ score_calculator 评分 │
│  contact_registry 防幻觉注册表 │ environment_events 环境事件           │
└───────┬───────────────────────────────────────────────────────────┘
        │ 调用
┌───────┴───────────── 智能体层 (agents/) ─────────────────────────────┐
│ Director 导演 ──► Fraudster 诈骗分子（ReAct + 工具）                    │
│ Supervisor 督导 / Official 官方 / Friend 朋友 / Human 真人学生          │
│ 工具：手法库检索、假电话/链接注册、假截图、心理画像、施压、团队信息同步      │
└───────┬───────────────────────────────────────────────────────────┘
        │ 检索
┌───────┴────────── 数据层 (data/) + 记忆层 (memory/) + 工具层 (utils/) ──┐
│  场景库 scenarios │ 手法库 fraud_techniques │ 记忆管理器 │ DeepSeek 客户端 │
└──────────────────────────────────────────────────────────────────┘
```

### 智能体一览

| 智能体 | 文件 | 职责 | 技术 |
|---|---|---|---|
| 诈骗导演 Director | `agents/director_agent.py` | 诈骗团队"大脑"：决定每轮由哪个角色出场、执行什么动作、是否升级策略 | LangGraph ReAct + 6 工具 |
| 诈骗分子 Fraudster | `agents/fraudster_agent.py` | 按人设扮演"财务处老师""办案民警"等角色，生成话术、注册假电话/钓鱼链接、施加压力 | LangGraph ReAct + 10 工具 |
| 反诈督导 Supervisor | `agents/supervisor_agent.py` | 每轮对话后识别手法、讲解心理学原理、指出破绽、给出正确应对 | LangGraph ReAct + 8 工具 |
| 官方机构 Official | `agents/official_agent.py` | 接听学生核实电话，**永远说真话**，与诈骗方说法形成对照 | 提示词驱动 |
| 朋友小周 Friend | `agents/friend_agent.py` | 普通大学生，只掌握学生告诉他的信息，凭常识提醒 | 提示词驱动 |
| 真人学生 Human | `agents/human_agent.py` | 封装玩家的行动与调查记录 | — |
| 报告生成器 Reporter | `agents/reporter_agent.py` | 生成个性化反诈报告（当前引擎内置了等价逻辑，本类暂未被调用） | 提示词驱动 |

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

> 合法场景用于训练"合理信任"：过度怀疑合法信息同样会被扣分。

### 学生可执行行动

回复消息 · 网络搜索核实 · 拨打电话（拨打假号码=诈骗同伙接听，拨打真号码=官方机构）· 点击钓鱼链接（进入模拟钓鱼页面）· 咨询朋友 · 访问网站 · 报警

## 技术栈

- **语言/框架**：Python 3.9+，Flask 3
- **AI 框架**：LangChain + LangGraph（`create_react_agent` 工具调用智能体）
- **LLM**：DeepSeek（`utils/llm_client.py` 封装，含思考模式兼容处理）
- **前端**：原生 HTML/CSS/JS 单页（无构建步骤），SSE 流式事件
- **存储**：内存态（当前无数据库）

## 快速开始

### 环境要求

- Python 3.9+（代码使用 `dict[str, ...]`、`list[...]` 类型注解）
- DeepSeek API Key

### 安装与配置

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量（.env 文件）
cp .env.example .env   # 若存在示例文件；否则手动创建 .env：
# DEEPSEEK_API_KEY=sk-xxxx
# DEEPSEEK_API_BASE=https://api.deepseek.com/v1
# LLM_TEMPERATURE=0.7
```

> ⚠️ **安全提示**：当前 `.env` 中直接存放了真实 API Key 且项目尚未纳入 git 管理。建议尽快将 Key 轮换，并参考改进计划添加 `.gitignore` 与 `.env.example`。

### 运行 CLI 版本

```bash
python main.py
```

按提示选择场景编号，使用数字键选择行动（1.回复 2.搜索 3.打电话 4.点链接 5.问朋友 6.查官网 7.报警）。

### 运行 Web 版本

```bash
python server.py
# 浏览器访问 http://localhost:8080
```

Web 界面为 QQ 风格聊天窗口：左侧联系人（诈骗方/官方机构/朋友/督导），支持发送消息、搜索、拨号、点击钓鱼链接按钮、报警、最终判断，底部实时显示督导分析。

## API 参考

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/test` | 健康检查 |
| GET | `/api/scenarios` | 场景列表 |
| POST | `/api/game/init` | 初始化游戏（`{scenario_id}`），返回 `game_id` |
| GET | `/api/game/state/<game_id>` | 游戏状态 |
| GET | `/api/game/contacts/<game_id>` | 联系人列表 |
| POST | `/api/game/student-action` | 学生行动（reply/search/call/click_link/ask_friend/visit_website/report） |
| POST | `/api/game/judgment` | 最终判断（`{choice: fraud\|legit}`），返回评分/复盘/报告 |
| GET | `/api/game/report/<game_id>` | 反诈报告 |
| POST | `/api/game/round-stream` | SSE：诈骗方行动 → 等待学生 |
| POST | `/api/game/round-continue/<game_id>` | SSE：学生回复 → 督导分析 → 环境事件（当前前端未使用） |

## 项目结构

```
├── main.py                    # CLI 入口
├── server.py                  # Flask Web 入口（端口 8080）
├── requirements.txt
├── .env                       # 环境变量（含 API Key，注意保密）
├── agents/                    # 智能体层
│   ├── base_agent.py          #   抽象基类（LLM 调用封装）
│   ├── director_agent.py      #   诈骗导演（ReAct）
│   ├── fraudster_agent.py     #   诈骗分子（ReAct）
│   ├── supervisor_agent.py    #   反诈督导（ReAct）
│   ├── official_agent.py      #   官方机构
│   ├── friend_agent.py        #   朋友
│   ├── human_agent.py         #   真人学生
│   ├── reporter_agent.py      #   报告生成（暂未接入）
│   └── prompts/               #   各智能体系统提示词
├── core/                      # 核心引擎
│   ├── game_engine.py         #   游戏编排（最大模块）
│   ├── scene_controller.py    #   阶段状态机 + 轮次/行动次数控制
│   ├── contact_registry.py    #   联系方式注册表（防幻觉）
│   ├── environment_events.py  #   环境事件系统
│   └── score_calculator.py    #   评分计算
├── data/                      # 数据层
│   ├── scenarios.py           #   8 个训练场景定义
│   └── fraud_techniques.py    #   15 种诈骗手法知识库
├── memory/                    # 记忆管理（已定义，待接入智能体）
│   └── memory_manager.py
├── api/                       # API 层
│   ├── game_api.py            #   REST + SSE 端点
│   └── models.py              #   响应数据模型（暂未接入）
├── utils/                     # 工具层
│   ├── config.py              #   配置加载
│   └── llm_client.py          #   DeepSeek 客户端（单例）
└── frontend/                  # Web 前端（单页 QQ 风格界面）
    └── index.html
```

## 评分机制

| 维度 | 权重 | 说明 |
|---|---|---|
| 最终判断 | 40% | 诈骗场景判"是诈骗"、合法场景判"不是诈骗"得满分；误判为重罚 |
| 调查行为 | 25% | 是否使用独立核实渠道（官方电话/官网/搜索）是关键加分项 |
| 警觉度 | 20% | 对话中质疑、核实类关键词命中；合法场景过度质疑会扣分 |
| 手法细节发现 | 10% | 督导识别出的诈骗手法数量 |
| 调查效率 | 5% | 轮次越少分越高 |

等级划分：S ≥ 90，A ≥ 75，B ≥ 60，C ≥ 40，D < 40。

## 当前状态与已知限制

项目已完成**可运行的初版**（初步设计阶段）：核心流程、8 场景、双端界面均可运行。已知限制与改进方向详见 **[IMPROVEMENT_PLAN.md](./IMPROVEMENT_PLAN.md)**，主要包括：

- 无单元/集成测试，无日志系统
- 游戏会话仅存内存，重启即失，无用户/历史档案
- 部分模块已定义但未接线（记忆管理器、ReporterAgent、压力系统、调查日志）
- 评分中"独立核实"检测因调查日志未记录而恒为 False（评分失真 bug）
- SSE 为伪流式（LLM 阻塞完成后一次性返回），未做真 token 流式
- `.env` 明文 API Key、无 `.gitignore`、Flask `debug=True` 等安全问题
