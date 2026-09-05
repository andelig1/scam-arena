# ScamArena 项目状态快照

> 本文件是项目的"外部记忆"，供上下文被压缩后快速恢复。最后更新：2025（120 测试全绿）。

## 一、项目是什么

多智能体校园防诈骗互动训练系统（ScamArena，v2.0 比赛版定位"教育主题的 Agent 竞赛"）。玩家扮演大学生，在复古 QQ 聊天界面中与 AI 诈骗分子互动，学习识别诈骗；反诈督导在对局结束时统一复盘；前后测 + 学习档案量化训练效果。配套文档：`AGENT_DESIGN.md`（设计说明书）、`README.md`、`AGENT_COMP_PLAN.md`。

## 二、运行方式

- Web：`.venv\Scripts\python.exe server.py` → http://localhost:8080（环境变量 PORT / FLASK_DEBUG）
- CLI：`python main.py`（选项含随机场景）
- 测试：`.venv\Scripts\python.exe -m unittest discover -s tests`（**120 个用例全绿**；PATH 上的 python 是 3.9 缺依赖，必须用 .venv）
- 依赖：requirements.txt（flask / langchain / langgraph / langchain-openai / python-dotenv）；测试用标准库 unittest
- 环境：.env（DEEPSEEK_API_KEY / DEEPSEEK_API_BASE / LLM_TEMPERATURE / DEFAULT_SCENARIO / FLASK_DEBUG / PORT）

## 三、架构与文件

- `main.py`：CLI 入口；`server.py`：Flask 入口（日志 logs/server.log、静态缓存）
- `api/game_api.py`：REST+SSE；游戏（init/contacts/student-action/round-stream/group-chat/judgment/debrief/report/trajectory/abandon/history）；learner（profile/curve/radar/weaknesses/clear-games/clear-all）；quiz（GET/submit）；config/api-key GET/POST
- `core/game_engine.py`：核心编排。关键状态：student_vigilance、facts（事实注册表）、incoming_call/phone_call_active/call_target(fraudster/official/**person**)、scammed/phishing_leaks、_final_analysis_done、team_memory、**pending_replies/_last_reply_to_desc（回复路由：谁被回复谁回应）**
- `core/scene_controller.py`：阶段状态机 + 轮次/行动次数/压力；`core/contact_registry.py`：防幻觉注册表；`core/score_calculator.py`：五维评分
- `data/`：scenarios.py（8 场景 + **GroundTruth.contact_kind：official/person**）、scenario_generator.py（L1 随机）、fraud_techniques.py（**16 手法**）、quiz.py（12 题）、config/*.json（场景/手法配置）
- `agents/`：base、director（ReAct）、fraudster（ReAct+工具）、supervisor（ReAct+工具）、official（官方口径）、**person_agent.py（PersonAgent：真人联系人接听，熟人口吻禁客服腔）**、friend、reporter、human
- `memory/memory_manager.py`：FraudTeamMemory；`storage/game_store.py`：SQLite（**games/turns/quizzes/learner_reports**，learner_id 隔离 + include_local）
- `utils/`：config、llm_client（单例/update_api_key/clear_api_key）、structured_output（JSON+重试+标记回退+清洗）、agent_logger（jsonl 轨迹）
- `frontend/`：index.html（Win7+QQ2009 复古、内联 SVG、抽屉、广告容器）+ js/（api/ui/charts/fx/app 五文件分层）+ ads.json + img/（壁纸、5 梗图）
- `tests/`：120 用例（含回复路由、person 应答、quiz、learner 清理等回归）

## 四、核心机制速查

- 防幻觉三件套：ContactRegistry、facts、域名级判定；**真实号码应答按 contact_kind 分流**（机构→OfficialAgent；真人→PersonAgent，prompt 明确"来电即本人手机号"，禁止建议改拨/再拨）
- 回复路由：回复带 `to`（前端 params 嵌套传），记入该角色历史并进 pending_replies，下一轮优先该角色发言；导演上下文含"学生最近回复对象"
- 结构化输出契约 + 重试 + 回退链；连环消息 `|||` 分隔（≤3）；角色历史按角色自洽
- 电话系统：call_student 来电弹窗 → 通话弹窗打字机流式；phone_answer/decline/reply/hangup
- 被骗机制：钓鱼表单提交敏感字段 → scammed → 评分≤15 D 级
- 督导分析：结束统一 _run_final_analysis 一次（合法场景专用复盘）；历史/轨迹/复盘弹窗可查
- 学习者：learner_id（localStorage uuid）；前后测（pre 可跳过/重测覆盖，**post 需完成 3 局解锁**，学习后测试行 onclick 已修复为不引用局部变量）；档案=曲线/雷达/薄弱手法；learner_reports AI 报告
- 前端注意：chatLogs['system'] 全局黄条在 renderChatForContact 顶部重放（AI 发消息后不消失）；resetToHome/startGame 清 DOM+联系人+督导面板
- 广告：右下/左下随机弹出（不自动关闭、≤3 个、必配梗图，点击反诈提示）
- 冒烟注意：清 learner 数据时用 `clear_api_key:false` 以免清掉 .env 真 Key；测试 DB 残留 data/test_*.db 可清理

## 五、最近改动记录（防丢失）

1. 回复路由修复：`to` 参数（params 嵌套）+ pending_replies 队列 + 角色历史自洽（张冠李戴 bug）
2. 真实号码应答分流：GroundTruth.contact_kind=person + PersonAgent（"'张伟'官方请再拨打本人电话"自指客服腔 bug）
3. 学习后测试点击无反应修复：内联 onclick 引用函数内 const 局部变量 → ReferenceError（模板拼接求值）
4. 黄色系统提示保留：renderChatForContact 顶部重放 chatLogs['system']（AI 消息后不再消失）
5. 回主页/开新局 UI 状态清理：chatMessages DOM + 联系人列表 + 督导面板
6. 文档同步：AGENT_DESIGN.md/README.md 数字与机制更新（120 测试、16 手法、Person/contact_kind、回复路由等）

## 六、已知限制/未做

- 真 token 级流式未做（打字机模拟）；P2/P3（用户体系/场景编辑器/看板）未做；git 未提交（无提交身份配置）；data/test_*.db 测试残留可清理
