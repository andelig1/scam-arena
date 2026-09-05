# ScamArena — Agent 比赛改进计划 v2.0

> 版本：v2.0（2026-08）｜ 目标：教育主题 Agent 比赛
> 6 项改进的完整设计 + 前端美化计划。当前基线：74 个测试全绿，CLI/Web 双端可用。

---

## 0. 总览

| # | 项目 | 定位 | 预估 | 依赖 |
|---|---|---|---|---|
| 1 | 学习档案与成长曲线 | 教育价值核心 | 2~3 天 | 存档扩展（与 #2 共享） |
| 2 | 前后测对比（含重测覆盖） | 教育价值核心 | 1~2 天 | 同上 |
| 3 | 约束生成升级（JSON Schema + 重试） | Agent 工程深度 | 1~2 天 | 无 |
| 4 | 性能优化（**单玩家**） | 工程完成度 | 0.5~1 天 | 无 |
| 5 | 配置文件化（场景/手法/广告 JSON） | 数据驱动架构 | 1~2 天 | 无 |
| 6 | Agent ReAct 推理日志（含历史弹窗入口） | 可观测性 | 1 天 | 无 |
| 7 | 前端美化（动态效果，资源上网获取） | 演示观感 | 2~3 天 | 无 |

**实施顺序**：Phase A（#6 → #4 → #3）→ Phase B（#1 + #2）→ Phase C（#5）→ Phase D（#7 美化，可穿插）。

---

## 1. 学习档案与成长曲线

> 设计同 v1.0：learner_id + 五维得分入库 + Canvas 图表 + 薄弱手法统计。以下为要点回顾与增量。

### 1.1 数据扩展
- `games` 表新增列（幂等 ALTER TABLE）：`learner_id TEXT DEFAULT 'local'`、`dimension_scores TEXT`（五维 JSON）、`techniques_identified TEXT`
- `StudentScore` 增加 `dimension_scores: dict`（judgment/investigation/vigilance/details/efficiency）

### 1.2 接口
`GET /api/learner/profile|curve|radar|weaknesses?learner_id=x`（weaknesses 按误判局场景的 primary_techniques 聚合，零额外 LLM）

### 1.3 前端
抽屉新增"我的学习档案"入口 → modal（wide）：汇总卡片（总局数/平均分/最佳）+ Canvas 折线成绩曲线 + Canvas 五维雷达图 + 薄弱手法列表（手法名+误判次数+场景链接）。图表手写 Canvas（`frontend/js/charts.js` 新），零依赖。

---

## 2. 前后测对比（含跳过与重测覆盖）

### 2.1 题库
- `data/quiz.py`（新）：12 道单选题，**题目来源**：从手法库 red_flags/prevention_tips 派生 + 参考公开反诈题库（[黄河科技学院反诈题库](http://bwc.hhstu.edu.cn/info/1032/2291.htm)、[防电信诈骗知识测试题](https://zzb.hbvtc.net/content/detail/6a02cf158162cc8e3f8b4577.html)、[反电信诈骗知识练习卷](https://www.wjx.cn/xz/92212147.aspx)）改编，每题含 `{id, question, options[4], answer, technique_id, explain}`
- 每次测试随机抽 8 题，前后测交集 ≤3 题

### 2.2 存储与覆盖规则
- `quizzes` 表：`learner_id, type('pre'|'post'), score, total, answers JSON, created_at`，**UNIQUE(learner_id, type)**
- **重测 = 覆盖**：已存在记录时 `INSERT ... ON CONFLICT(learner_id,type) DO UPDATE`（旧结果被覆盖，不保留历史）

### 2.3 交互流程（按需求细化）
1. **首次进入**：前测 modal 自动弹出，底部提供**小字"跳过测试（不影响游戏）"**链接；跳过 → 状态记为"未完成"，不再自动弹出
2. **主页常驻入口**：场景选择页顶部栏新增"参加测试"按钮（与"历史对局"并排）
3. 点击"参加测试" → modal 显示两个选项：
   - **学习前测试** → 右侧状态小字：`未完成`（灰）/ `已完成`（绿，附分数）
   - **学习后测试** → 右侧状态小字：`完成 3 局后解锁`（灰，禁用）/ `未完成` / `已完成`
4. **已完成的测试可再次点击重测**：重新出题（随机抽题），提交后**直接覆盖**旧结果，状态小字更新为新分数
5. 后测解锁条件：该 learner 已完成局数 ≥3

### 2.4 接口
- `GET /api/quiz?type=pre|post&learner_id=x` → 随机 8 题（无答案）+ 该类型当前状态（done/score/未解锁）
- `POST /api/quiz/submit` `{learner_id, type, answers}` → 评分 + 逐题解析 + 覆盖入库
- `GET /api/learner/profile` 返回 pre/post 成绩与提升百分比

### 2.5 前端
- 测试 modal：逐题作答（选项点击高亮 → 下一题），进度"3/8"，提交后显示得分 + 解析（可折叠）
- 档案页对比区：前测/后测分数 + 提升 Z% + "重新测试"按钮

### 2.6 涉及文件
`data/quiz.py`（新）、`storage/game_store.py`、`api/game_api.py`、`server.py`、`frontend/js/app.js`、`frontend/js/ui.js`、`frontend/index.html`、`tests/test_quiz.py`（新）

---

## 3. 约束生成升级（JSON Schema 校验 + 重试）

> 设计同 v1.0，要点：

- `utils/structured_output.py`（新）：`extract_json`（剥离代码块/噪音）+ 校验器（fraudster `{"messages": [1~3 条非空 str]}`；supervisor `{"analysis": str}`）+ `generate_with_retry(invoke, validator, max_retries=2)`
- 失败链：JSON 提取 → 校验 → 重试（≤2 次，提示"上次格式不符"）→ `<<<FINAL>>>` 标记提取 → 原启发式（保底）
- 改造 `fraudster_agent.act`、`supervisor_agent.analyze / analyze_legit_debrief`
- 测试：`tests/test_structured_output.py`（提取/校验边界/重试/fallback）

---

## 4. 性能优化（**仅单玩家环境**）

### 4.1 范围说明
本项目**不考虑多玩家**：不做并发锁、不做多会话压力设计。目标是在单玩家游玩场景下：响应及时、无冗余计算、无偶发异常。

### 4.2 优化点

| 优化项 | 说明 |
|---|---|
| **LLM 调用去重** | 最终分析 `_run_final_analysis` 只执行一次（已有）；复盘/报告/评分复用结果（已有）；确保历史详情页**不触发任何 LLM**（当前已满足，回归验证） |
| **SQLite 写串行化** | `game_store` 模块级轻量写锁（`threading.Lock`，仅包写操作）；`sync_turns` 的 COUNT+INSERT 原子化——dev server threaded 模式下防同局重复轮次（单玩家双标签页场景） |
| **静态资源缓存** | `server.py` 静态路由加 `Cache-Control: max-age=3600`（图片/JS/CSS 浏览器缓存，`index.html` 不缓存）；图片首次加载后秒开 |
| **SSE 响应头** | 已含 `X-Accel-Buffering: no` + no-cache；验证 round-stream 无缓冲延迟 |
| **前端渲染** | 消息区增量 append（已有）；历史/档案页大数据量时限制渲染条数（curve 取最近 20 局） |
| **会话清理** | 内存会话 TTL（已有 6h）；存档 30 天 TTL（已有） |

### 4.3 测试与验收
- 删除 v1.0 的并发测试方案；新增：`test_no_redundant_llm.py`——mock 计数断言：一局完整流程中 `_run_final_analysis` 恰调用 1 次、`generate_report` 不重复触发分析；历史详情接口不触发 LLM
- 验收：连续快速玩 3 局（CLI 脚本自动打），日志无异常、存档轮次无重复

---

## 5. 配置文件化（场景/手法/广告 JSON）

> 设计同 v1.0：`data/config/scenarios.json` + `techniques.json` + `frontend/ads.json`；加载器必填校验 fail fast；查询 API 签名不变，现有测试回归验证。广告文案加载失败回退内置最小集。

---

## 6. Agent ReAct 推理日志（含历史弹窗入口）

### 6.1 日志记录
- `utils/agent_logger.py`（新）：`log_agent_trajectory(agent_name, game_id, round_no, messages)` → `logs/agent_trajectories/{game_id}.jsonl`（JSON Lines；ai/tool/tool_result 三类；内容截断 500 字；5MB 轮转；`.env` 开关 `AGENT_TRAJECTORY_LOG=1` 默认开）
- 接入点：`fraudster_agent.act`、`director_agent.decide`、`supervisor_agent.analyze / analyze_legit_debrief` 的 invoke 后；engine 通过 agent 属性透传 `{game_id, round}`

### 6.2 历史对局入口（按需求细化）
- **对局详情弹窗**底部新增**小字链接**："查看 agent 推理过程"（灰色小字，鼠标悬浮变色）
- 点击 → 新接口 `GET /api/game/trajectory/<game_id>`：读取 `logs/agent_trajectories/{game_id}.jsonl`，返回结构化列表 `[{agent, round, type, name, content, ts}]`（文件不存在返回空列表）
- 前端：modal 展示格式化推理轨迹（按轮次分组：`第2轮 · 诈骗分子` → 思考/工具调用/工具结果缩进层级，代码风格小字，可滚动）；同 modal 提供"下载 .jsonl"链接（`<a download>`，用 Blob 前端生成，无需后端文件服务）
- 演示话术：这里就是"Agent 的黑盒打开给你看"

### 6.3 涉及文件
`utils/agent_logger.py`（新）、`api/game_api.py`、`server.py`、`frontend/js/app.js`、`frontend/index.html`、`.gitignore`（追加 `*.jsonl`）、`tests/test_agent_logger.py`（新）

---

## 7. 前端美化计划（动态效果）

### 7.1 参考资源（已上网调研，均可获取/借鉴）
- [CyberRetro（GitHub）](https://github.com/MateoDumas/CyberRetro)：90s/Y2K 复古风零依赖实现——**鼠标轨迹（cursor trails）、星空背景（star field）、故障闪烁（glitch）**，与本项目复古 QQ 风格高度契合（借鉴思路，按其 MIT 许可引用）
- [starback](https://github.com/DavidWells/stars/blob/master/stars/zuramai/starback.js.md)：Canvas 星空背景（参考实现，不引依赖）
- [CodeMyUI](https://codemyui.com/tag/text-animation/)、[CodeHim](https://codehim.com/animation-effects/)：动效片段灵感
- 音效：**Web Audio API 合成**（振荡器生成点击/提示/成功音），不下载音频文件（无版权风险、离线可用）

### 7.2 动效清单（全部纯 CSS transform/opacity + 少量 Canvas，GPU 友好）

| 动效 | 位置 | 说明 |
|---|---|---|
| **星空粒子背景** | 整个页面（body 后 Canvas 层） | 缓慢漂移的复古星光，粒子 ≤60，`prefers-reduced-motion` 时静止 |
| **鼠标彩色轨迹** | 全局 | 小圆点跟随鼠标拖尾（CyberRetro 思路），半透明渐隐；游戏窗口内不遮挡操作（pointer-events:none） |
| **标题 glitch 闪烁** | 标题栏"ScamArena" | 每 20s 随机触发一次 0.3s 故障位移/色偏（纯 CSS keyframes） |
| **窗口弹入动画** | 页面加载/回到主页 | scale(0.96)→1 + 上浮 + 阴影加深（弹簧感，0.25s ease-out） |
| **消息气泡入场** | 新消息 | slideIn+fade（transform: translateY(4px)→0），连发消息自动错峰（每条第 60ms 延迟） |
| **弹窗动效** | modal 打开/关闭 | 打开 scale 0.92→1 + fade；关闭 fade+scale 0.96（关闭动画用 transition 后隐藏） |
| **按钮微交互** | 全部 .btn-3d | hover 轻微上浮 1px + 高光；active 下压（已有） |
| **得分数字滚动** | 判断结果/档案页分数 | count-up 动画（requestAnimationFrame 0.6s） |
| **正确判定撒花** | 判断正确时 | 一次性金色粒子 burst（Canvas 或 CSS 绝对定位粒子 12 个，0.8s 消散） |
| **广告弹跳入场** | 广告弹窗 | wobble 抖动入场（现有旋转/闪烁保留） |
| **抽屉动效** | 抽屉 | 现有滑出 + 内容逐项 fade 入场 |

### 7.3 可下载资源清单
| 资源 | 来源 | 用途 |
|---|---|---|
| 复古光标（可选） | GitHub 经典 Windows 光标 .cur | 页面 cursor（失败则保留默认） |
| CyberRetro 源码 | GitHub（MIT） | 借鉴 cursor trail / starfield / glitch 实现 |
| 字体（可选） | 数字/字母用 VT323（Google Fonts） | 分数/统计数字复古感；**离线回退系统字体**（演示断网不挂） |

### 7.4 性能与可访问性约束
- 所有动画 GPU 友好；Canvas 粒子数上限；标签页隐藏时暂停动画（`document.hidden`）
- 尊重 `prefers-reduced-motion`（用户系统关闭动效时全部静止）
- 不引入任何 JS 库（保持零依赖卖点）

### 7.5 涉及文件
`frontend/index.html`（CSS 动画）、`frontend/js/app.js`（粒子/轨迹/撒花/数字滚动）、`frontend/js/fx.js`（新，动效模块：starfield/cursorTrail/confetti/countUp）、`frontend/img/`（下载资源）

---

## 8. 评分标准问号提示

### 8.1 需求
所有**有评分的页面**角落放置小问号标识（`?`），鼠标悬浮显示评分标准文字框。

### 8.2 覆盖位置
1. 判断结果（submitJudgment 后系统消息旁的评分处）
2. 对局详情弹窗（分数行）
3. 学习档案页（总分/五维雷达图旁）
4. 前后测结果（得分旁）

### 8.3 实现
- 纯 CSS：`.score-hint`（10px 灰色圆形 ?，`position:relative`；hover 时 `::after` 或子元素 tooltip 弹出，`position:absolute` 文字框，z-index 高于弹窗）
- 文案（统一维护在一处 JS 常量 `SCORE_STANDARD_TEXT`）：
  > 评分标准：最终判断 40% · 调查行为 25%（独立核实渠道为关键加分）· 警觉度 20% · 手法细节发现 10% · 调查效率 5%。等级：S≥90 / A≥75 / B≥60 / C≥40 / D<40。向钓鱼页面提交敏感信息将被判"被骗"，评分上限 15 分。
- 前端复用 `renderScoreHint()` 函数插入各评分处；无 JS 依赖（纯 CSS hover）

### 8.4 涉及文件
`frontend/index.html`（CSS）、`frontend/js/ui.js`（`renderScoreHint` + 常量）、`frontend/js/app.js`（调用点）

---

## 9. 实施顺序与里程碑

| 阶段 | 内容 | 里程碑 | 预估 |
|---|---|---|---|
| Phase A | #6 Agent 日志（含历史入口）→ #4 单玩家性能 → #3 约束生成 | 测试全绿，冒烟 | 3 天 |
| Phase B | #1 学习档案 + #2 前后测（存档扩展 + quizzes 表） | 档案页/前后测/重测覆盖可用 | 3~4 天 |
| Phase C | #5 配置文件化 | JSON 加载生效，回归全绿 | 1~2 天 |
| Phase D | #7 前端美化 + #8 评分问号 | 动效上线，无性能回退 | 2~3 天 |
| 收尾 | README 更新 + 演示脚本 + 架构图页 | 文档齐备 | 1 天 |

## 10. 风险与验证

| 风险 | 缓解 |
|---|---|
| 存档表结构变更破坏旧数据 | 幂等 ALTER TABLE + 默认 'local'；旧数据可读 |
| 前后测题目质量 | 参考公开反诈题库改编 + 人工校对，每题带解析；重测可覆盖纠错 |
| 约束生成重试增加成本 | 重试上限 2 + fallback 链；正常路径 1 次调用 |
| 动效影响性能/可用性 | GPU 动画 + 粒子上限 + prefers-reduced-motion + 标签页隐藏暂停 |
| 配置 JSON 化字段遗漏 | 加载器必填校验 fail fast + 74 测试回归 |
| 推理日志膨胀 | 截断 500 字 + 5MB 轮转 + 开关可关 |

## 11. 比赛叙事建议

- **教育闭环**：前后测（可跳过/可重测/覆盖式）+ 学习档案曲线 = "训练效果可度量"
- **Agent 深度**：JSON 契约 + 重试 = 工程化约束；推理日志 + 历史弹窗入口 = 黑盒打开给你看
- **数据驱动**：JSON 配置化 = 内容与代码分离
- **观感**：复古动效（星空/轨迹/glitch）与 QQ 风格呼应，演示记忆点
- **演示脚本**：新 learner → 前测（演示跳过→主页"参加测试"→未完成标识）→ 玩 3 局（故意失误 1 局）→ 后测 → 档案页提升曲线 + 薄弱手法 → 对局详情"查看 agent 推理过程" → 评分处悬浮 ? 看评分标准
