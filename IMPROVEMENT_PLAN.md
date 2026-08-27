# 多智能体校园防诈骗 — 改进计划（v1.0，供评审）

> 本文档基于对项目源码的完整阅读整理。先给出现状评估与问题清单（按优先级排序），再给出分阶段实施计划（含验收标准）。请审阅后确认优先级与范围，再动手实施。

---

## 一、现状评估

### 1.1 已完成且做得不错的部分

| 方面 | 说明 |
|---|---|
| 架构设计 | 分层清晰（前端/API/引擎/智能体/数据），职责分离合理 |
| 防幻觉机制 | `ContactRegistry` 要求诈骗方必须先"注册"号码/链接才真实存在，是防止 LLM 幻觉的关键设计，值得保留 |
| 知识库 | 15 种手法结构完整（心理学原理/话术/破绽/案例），智能体用工具按需检索，避免提示词过长 |
| 双端可运行 | CLI 与 Web 均可跑通完整流程（选场景→多轮交互→判断→评分→复盘→报告） |
| 场景设计 | 8 个场景含 2 个合法场景，难度梯度合理，多角色诈骗团队有"导演"调度 |

### 1.2 核心短板（一句话总结）

**初版"能跑"但"未闭环"**：约 1/3 的已写代码未被真正接线（记忆、压力、调查日志、ReporterAgent、models.py），导致部分功能形同虚设，且存在 2 处会使**评分失真**的 bug、若干安全与工程化问题。

---

## 二、问题清单（按优先级）

### P0 — 安全与正确性（必须尽快修）

| # | 问题 | 位置 | 影响 |
|---|---|---|---|
| 1 | `.env` 明文存放真实 DeepSeek API Key；项目**无 git 仓库、无 .gitignore** | 根目录 | 一旦上传代码仓库 Key 即泄露，可能产生费用损失。**建议立即轮换 Key** |
| 2 | `server.py` 以 `debug=True` 运行 Flask 开发服务器 | server.py L128 | 生产环境风险（调试器 RCE、无并发能力）；Web 服务部署需换生产方案 |
| 3 | **调查日志从未记录**：`game_engine.handle_student_action` 从不调用 `student.parse_action()`，`investigation_log` 恒为空 → `run_judgment` 中 `used_independent_verification` 恒为 False | core/game_engine.py | **评分 bug**：'调查行为质量(25%)'和"独立核实"改进建议永远按"未独立核实"计算，评分系统性偏低、失真 |
| 4 | **压力系统未接线**：诈骗方 `apply_pressure` 工具只返回一段文本，`SceneController.set_pressure` 从未被调用 → `pressure_active` 恒 False，前端压力条、行动次数缩减均不生效 | agents/fraudster_agent.py、core/scene_controller.py | 设计的"紧迫感"玩法完全无效 |
| 5 | **CLI 提前报警流程断裂**：`_handle_report` 直接 `advance_to(JUDGMENT)`，但 CLI 主循环只依赖 `should_enter_judgment()` 进入判断，导致报警后游戏继续进入下一轮 | core/game_engine.py L409、main.py | CLI 下"报警"不能正确结束游戏 |

### P1 — 架构与体验（短期 2~4 周）

| # | 问题 | 位置 | 影响与建议 |
|---|---|---|---|
| 6 | **记忆系统未接线**：`memory_manager.py` 的 `AgentMemory`/`FraudTeamMemory`/`StudentInvestigationLog` 从未被任何智能体使用；诈骗方的 `victim_profile` 是静态字典，`analyze_victim_message` 返回的画像没有写回；导演拿不到学生的真实警觉度/信任度 | memory/、agents/、core/ | 多轮策略缺乏真正的"记忆闭环"，导演决策工具基于空数据。建议打通：引擎记录学生行动→FraudTeamMemory 更新画像→导演/诈骗方工具读取 |
| 7 | **消息提取脆弱**：`fraudster_agent.act` 靠"关键词黑名单"从 ReAct 消息流里猜最后一条真实回复，`supervisor_agent.analyze` 同样靠模板匹配，前端还有第二套正则 `cleanThinking` | agents/、frontend/index.html | LLM 输出稍不规范即会向学生泄漏思考过程/工具输出（如"钓鱼链接已注册：link_id=…"）。建议改为：要求 LLM 以固定标记（如 `<<<FINAL>>>`）或 JSON 结构化输出，服务端统一清洗 |
| 8 | **SSE 为"伪流式"**：`round_stream`/`round_continue` 里 LLM 调用是同步阻塞的，事件是一次性生成 | api/game_api.py | 前端"对方正在输入…"只是摆设。建议 DeepSeek `stream=True` 逐 token 转发，或至少把"分析中"状态分事件下发 |
| 9 | **会话无持久化**：`_games` 为进程内存 dict，无清理、重启即失、多 worker 不可用 | api/game_api.py | 建议：SQLite 持久化游戏记录 + TTL 清理 + 游戏回放接口（训练数据是产品核心资产） |
| 10 | **重复实现**：`ReporterAgent` 写好了但引擎 `generate_report` 自己拼 prompt；`api/models.py` 定义了一堆响应 dataclass 但接口直接返回 dict | agents/reporter_agent.py、api/models.py | 二选一统一：建议接入 ReporterAgent，删除重复 prompt |
| 11 | **前端功能缺口**：无"访问网站"入口（`visit_website` 只有 CLI 有）；"群聊"tab 是空的；`refreshLinks` 是空实现；搜索/拨号用浏览器 `prompt()` 弹窗，体验粗糙 | frontend/index.html | 补齐"查官网"按钮、群聊（班级群公告场景天然适合群聊 UI）、美化搜索弹窗 |
| 12 | **合法场景阶段流不一致**：`round_stream` 对合法场景直接 `start_round()`，未走 `start_interaction()`，阶段停留在 INTRO | api/game_api.py L142-148 | 与诈骗场景流程对齐，避免后续按 phase 分支的逻辑出错 |
| 13 | **无测试、无日志**：整个项目 0 个测试文件，无 logging | 全项目 | 评分器、注册表、场景加载、ReAct 消息清洗必须有单测；引擎加日志（轮次、token 消耗、错误）便于排查 |

### P2 — 功能扩展（中期 1~2 个月）

| # | 改进项 | 说明 |
|---|---|---|
| 14 | 用户与学习档案 | 登录/学号标识 → 多次训练历史、得分曲线、薄弱手法追踪、个性化复习推荐 |
| 15 | 场景与手法持续扩充 | 演唱会/游戏账号交易、AI 换脸视频诈骗、快递理赔等新手法；场景改为 JSON 配置 + 编辑器（后台增删改，避免改代码） |
| 16 | 难度自适应 | 依据实时 `student_vigilance` 动态调整诈骗方攻击强度、环境事件频率 |
| 17 | 运营看板 | 管理员视角：训练量、各场景完成率、常见误判点统计（反诈教育效果数据） |
| 18 | 移动端适配 | 当前 960×640 固定布局，改为响应式（学生实际使用场景多为手机） |

### P3 — 长期（3 个月+）

| # | 改进项 | 说明 |
|---|---|---|
| 19 | 生产化部署 | Docker 化 + gunicorn/uwsgi + HTTPS + 配置管理（Key 走环境变量/密钥服务） |
| 20 | 真实案例回放评测 | 用公安通报的真实案例做"回放测试"，评估系统诈骗手法的拟真度与督导讲解的准确性 |
| 21 | 多模态扩展 | 语音通话模拟（TTS/ASR）、图片/截图证据可视化、视频通话诈骗模拟 |
| 22 | 反诈大模型评测集 | 将场景沉淀为可复用的中文反诈评估基准 |

---

## 三、分阶段实施计划

### Phase 1：止血（约 1 周）— P0 全部

1. **安全**：新建 git 仓库 + `.gitignore`（忽略 `.env`、`.venv`、`__pycache__`）+ 提供 `.env.example`；提醒用户轮换 API Key。
2. **修复调查日志 bug**：在 `handle_student_action` 各分支统一调用 `self.student.parse_action(...)` 记录行动（含 `search`、`call` 的 route 结果），使评分器能真实判定"独立核实"。
3. **接线压力系统**：`_handle_call`/`_handle_click_link` 等关键节点根据诈骗方 `apply_pressure` 决策调用 `controller.set_pressure()`，前端压力条生效。
4. **修复 CLI 报警流程**：`_handle_report` 后让 CLI 进入判断环节（或统一为 `should_enter_judgment()` 判定 + report 直接跳判断）。
5. **server.py 加固**：`debug` 由环境变量控制；增加游戏会话 TTL 清理（先内存版，Phase 2 落 SQLite）。

**验收**：CLI 与 Web 各跑 2 个场景，评分不再恒判"未独立核实"；报警可正常结束；压力状态可见。

### Phase 2：加固（约 2~3 周）— P1

1. 结构化输出改造（`<<<FINAL>>>` 标记 + 服务端清洗函数 + 前端移除 `cleanThinking` 正则）——**建议最先做**，直接改善体验。
2. 记忆闭环：`FraudTeamMemory` 接入引擎，学生画像实时更新，导演工具读取真实数据；`victim_profile` 由 LLM 分析结果驱动。
3. 真流式：`llm_client` 支持 `stream=True`，SSE 逐块转发；至少先做"阶段事件"粒度。
4. SQLite 持久化游戏记录 + `GET /api/game/history/<game_id>` 回放接口。
5. 接入 `ReporterAgent`，清理 `generate_report` 重复逻辑与未用的 `models.py`。
6. 前端补齐：查官网按钮、群聊 tab（班级群消息）、搜索弹窗美化、移动端初步适配。
7. 补测试：`score_calculator`、`contact_registry`、`scene_controller`、消息清洗、场景加载；API 集成测试用 mock LLM。
8. 日志系统：统一 `logging`，记录轮次、调用耗时、token 用量（为成本统计打底）。

**验收**：`pytest` 全绿；多轮对话无思考泄漏；压力、画像、群聊、查官网全部可用；服务重启后可通过接口回放历史对局。

### Phase 3：扩展（1~2 个月）— P2

1. 用户体系 + 学习档案 + 成长曲线页面。
2. 场景 JSON 化 + 后台场景编辑器。
3. 难度自适应 + 新手法/新场景扩充（至少 +4 手法 +4 场景）。
4. 管理员统计看板。

**验收**：同一学生多次训练可查看历史曲线；非开发人员可通过编辑器新增场景；看板展示真实训练数据。

### Phase 4：长期（3 个月+）— P3

按 P3 清单推进，优先做 **Docker 部署 + 真实案例回放评测**。

---

## 四、需要你确认的事项

1. **优先级**：P0 的五项是否都认可？（尤其 #3 评分 bug 与 #1 Key 轮换，建议最先做）
2. **范围**：Phase 2 中的"真流式"（改动 `llm_client` 与 SSE）与"SQLite 持久化"工作量较大，是否可以合并到 Phase 3？
3. **技术选型**：若做持久化，倾向 SQLite（零部署）还是 PostgreSQL（为多用户做准备）？
4. **产品定位**：本项目最终是"演示/课程设计"还是"要实际部署给学生使用"？这决定 P2/P3 是否值得投入。
5. **前端方向**：继续纯 HTML 单页，还是引入 Vue/React 工程化改造？

确认后我可以按 Phase 1 → Phase 2 的顺序直接开始实施。
