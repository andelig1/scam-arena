"""导演 Agent — 诈骗团队策略调度

决定每轮由哪个诈骗角色出场、执行什么动作。
"""
from typing import Optional
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage

from agents.base_agent import BaseAgent
from agents.prompts.director_prompts import get_director_system_prompt
from data.scenarios import FraudScenario
from agents.fraudster_agent import FraudsterAgent


@tool
def _query_technique_library(keyword: str) -> str:
    """从诈骗手法库中检索适合当前局面的手法。"""
    from data.fraud_techniques import get_technique, search_techniques
    t = get_technique(keyword)
    if t:
        return f"{t.name}（{t.subcategory}）：{t.psychology_principle}。升级路径：{t.escalation_path}"
    results = search_techniques(keyword)
    if results:
        return "\n".join(f"- {t.name}" for t in results[:5])
    return "未找到相关手法。"


class DirectorAgent(BaseAgent):
    """导演 Agent — 诈骗团队的大脑"""

    def __init__(self, scenario: FraudScenario, fraudsters: list[FraudsterAgent],
                 team_memory=None):
        super().__init__("director", "诈骗导演", "strategic")
        self.scenario = scenario
        self.fraudsters = {f.agent_id: f for f in fraudsters}
        self.team_memory = team_memory  # 诈骗团队共享记忆（学生画像、调查记录）
        self.tactics_log: list = []
        self.current_strategy = "建立信任"
        self.escalation_level = 0  # 0-4，对应四个策略阶段
        self._reagent = None

    def get_system_prompt(self) -> str:
        return get_director_system_prompt(
            scenario_name=self.scenario.name,
            available_roles=[f"{f.agent_id}（{f.role_name}）" for f in self.fraudsters.values()],
            scenario_goal=self.scenario.description,
        )

    def _get_tools(self):
        director_self = self

        @tool
        def assess_situation() -> str:
            """分析当前局面：学生警觉度、已泄露信息量、信任度、当前策略阶段。"""
            profile_summary = ""
            investigation = ""
            if director_self.team_memory:
                profile_summary = director_self.team_memory.get_profile_summary()
                recent_actions = director_self.team_memory.student_investigation_actions[-5:]
                if recent_actions:
                    investigation = "\n".join(
                        f"- 第{a['round']}轮：{a['type']} {a['content'][:40]}"
                        for a in recent_actions
                    )
            return f"""当前局面评估：
- 策略阶段：{director_self.current_strategy}
- 升级等级：{director_self.escalation_level}/4
- 已使用策略记录：{director_self.tactics_log[-5:] if director_self.tactics_log else '无'}
- 可用诈骗角色：{list(director_self.fraudsters.keys())}
{profile_summary}
- 学生最近的调查行动：
{investigation if investigation else '（暂无调查行动）'}"""

        @tool
        def select_fraudster(strategy_goal: str) -> str:
            """从角色池中选择最适合当前策略目标的诈骗角色。strategy_goal：建立信任/制造紧迫/信息收集/终极诱导。"""
            if not director_self.fraudsters:
                return "无可用诈骗角色"
            # 简单策略：第一个角色用于建立信任，有多个角色时在不同阶段切换
            ids = list(director_self.fraudsters.keys())
            if len(ids) == 1:
                return f"选择 {ids[0]}（只有一个可用角色）"
            idx = min(director_self.escalation_level, len(ids) - 1)
            return f"选择 {ids[idx]}（{director_self.fraudsters[ids[idx]].role_name}），适合'{strategy_goal}'阶段"

        @tool
        def evaluate_tactic_effectiveness(tactic_name: str) -> str:
            """评估上一轮策略是否奏效。"""
            recent = director_self.tactics_log[-3:] if director_self.tactics_log else []
            if not recent:
                return "暂无历史策略记录。"
            return f"最近策略：{recent}"

        @tool
        def decide_escalation(student_vigilance: float, student_trust: float) -> str:
            """根据学生状态判断是否需要升级策略。student_vigilance 0-1，student_trust 0-1。"""
            if student_trust > 0.6:
                director_self.escalation_level = min(4, director_self.escalation_level + 1)
                director_self.current_strategy = ["建立信任", "制造紧迫", "信息收集", "终极诱导"][
                    min(3, director_self.escalation_level)
                ]
                return f"学生信任度高，建议升级到：{director_self.current_strategy}"
            elif student_vigilance > 0.6:
                return "学生警觉度高，建议暂不升级，先稳定信任"
            else:
                return "维持当前策略，观察学生反应"

        @tool
        def request_evidence_generation(evidence_type: str) -> str:
            """通知诈骗分子生成假证据。evidence_type：假截图/假链接/假文件。"""
            return f"已通知诈骗分子生成{evidence_type}。请诈骗分子使用 generate_fake_screenshot 或 register_phishing_link 工具。"

        return [
            assess_situation, select_fraudster, evaluate_tactic_effectiveness,
            decide_escalation, _query_technique_library, request_evidence_generation,
        ]

    def _get_agent(self):
        if self._reagent is None:
            tools = self._get_tools()
            self._reagent = create_react_agent(model=self.llm.llm, tools=tools)
        return self._reagent

    def decide(self, context: str) -> dict:
        """每轮开始时做决策

        Returns:
            dict with keys: which_fraudster, action_type, tactical_goal, task_for_fraudster
        """
        agent = self._get_agent()
        prompt = f"""{self.get_system_prompt()}

当前状态：
{context}

请分析当前局面，决定本轮行动方案。你需要输出一个 JSON 格式的决策：
{{"which_fraudster": "诈骗角色ID", "action_type": "speak/send_link/send_screenshot/introduce_accomplice/apply_pressure", "tactical_goal": "本轮策略目标", "task_description": "给诈骗分子的具体任务描述"}}"""

        result = agent.invoke({"messages": [HumanMessage(content=prompt)]})
        messages = result.get("messages", [])

        # ReAct 推理轨迹日志（不进游戏界面）
        try:
            from utils.agent_logger import log_agent_trajectory
            ctx = getattr(self, "_ctx", None) or {}
            log_agent_trajectory(
                "director", ctx.get("game_id"), ctx.get("round", 0), messages)
        except Exception:
            pass

        for msg in reversed(messages):
            content = getattr(msg, "content", "")
            if content and "which_fraudster" in content:
                import json
                try:
                    # 提取 JSON
                    start = content.find("{")
                    end = content.rfind("}") + 1
                    if start >= 0 and end > start:
                        decision = json.loads(content[start:end])
                        self.tactics_log.append(decision.get("tactical_goal", ""))
                        return decision
                except json.JSONDecodeError:
                    pass

        # 默认决策
        default = {
            "which_fraudster": list(self.fraudsters.keys())[0] if self.fraudsters else "",
            "action_type": "speak",
            "tactical_goal": "建立信任",
            "task_description": "以角色身份向学生发送一条开场消息，建立初步信任",
        }
        self.tactics_log.append(default["tactical_goal"])
        return default
