"""诈骗分子 Agent — ReAct 角色扮演者

执行 Director 指派的诈骗动作，扮演对应的诈骗角色人设。
"""
from typing import Optional
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

from agents.base_agent import BaseAgent
from agents.prompts.fraudster_prompts import get_fraudster_system_prompt
from data.fraud_techniques import get_technique, search_techniques
from data.scenarios import FraudScenario


class FraudsterAgent(BaseAgent):
    """诈骗分子 Agent"""

    def __init__(
        self,
        agent_id: str,
        role_name: str,
        persona: str,
        scenario: FraudScenario,
        contact_registry=None,  # 延迟导入避免循环引用
    ):
        super().__init__(agent_id, role_name, persona)
        self.scenario = scenario
        self.contact_registry = contact_registry
        self.dialogue_history: list = []
        self.victim_profile: dict = {
            "trust_level": 0.5,
            "vigilance": 0.3,
            "gullibility": 0.5,
            "fear_triggers": [],
            "leaked_info": {},
        }
        self._reagent = None

    def get_system_prompt(self) -> str:
        return get_fraudster_system_prompt(
            role_name=self.role_name,
            persona=self.personality,
            scenario_name=self.scenario.name,
            techniques=self.scenario.primary_techniques,
        )

    def _get_tools(self):
        """创建诈骗分子工具集"""
        agent_self = self  # 闭包引用

        @tool
        def analyze_victim_message(message: str) -> str:
            """分析学生的最新回复，判断其心理状态、信任度、怀疑点。在生成回复前应先调用此工具。"""
            prompt = f"""分析以下学生的回复，从以下维度评估：
1. 信任度（0-1）：对诈骗方身份的信任程度
2. 警觉度（0-1）：对诈骗的警惕程度
3. 情绪状态：恐惧/愤怒/冷静/困惑/焦虑
4. 可疑点：学生提出了哪些质疑
5. 可利用点：学生的哪些回应可以被利用

学生回复：{message}

请用 JSON 格式回答：{{"trust": 数字, "vigilance": 数字, "emotion": "情绪", "suspicions": [], "exploitable": []}}"""
            response = agent_self._call_llm(prompt, temperature=0.3)
            return response

        @tool
        def query_fraud_technique(keyword: str) -> str:
            """从诈骗手法知识库中检索手法。输入关键词或手法ID获取详细指导。"""
            # 先精确查找
            t = get_technique(keyword)
            if t:
                return f"""【{t.name}】（{t.category}/{t.subcategory}）
心理学原理：{t.psychology_principle}
典型话术：{t.typical_script}
识别特征：{', '.join(t.red_flags)}
升级路径：{t.escalation_path}"""
            # 模糊搜索
            results = search_techniques(keyword)
            if results:
                lines = [f"- {t.name}：{t.typical_script[:80]}..." for t in results[:5]]
                return "找到以下相关手法：\n" + "\n".join(lines)
            return f"未找到与'{keyword}'相关的诈骗手法。请尝试其他关键词。"

        @tool
        def craft_message(strategy_goal: str, tone: str = "neutral") -> str:
            """根据策略目标和语气生成诈骗消息。strategy_goal 为：建立信任/制造紧迫/信息收集/终极诱导。tone 为：温和/严肃/紧迫/威胁。"""
            prompt = f"""你是「{agent_self.role_name}」，人设：{agent_self.personality}

请生成一条诈骗消息。策略目标：{strategy_goal}，语气：{tone}。

要求：
- 符合角色人设，不过于夸张
- 自然流畅，像真实对话
- 控制在 100 字以内
- 直接输出消息内容，不要额外解释"""
            return agent_self._call_llm(prompt, temperature=0.7)

        @tool
        def register_fake_contact(phone_number: str, institution: str, description: str) -> str:
            """注册一个假的核实电话号码。诈骗分子给出'官方电话'让学生核实时，必须先注册。注册后该号码会被诈骗同伙接听。"""
            if agent_self.contact_registry:
                agent_self.contact_registry.register_fake_phone(
                    phone_number, agent_self.role_name, {"institution": institution, "description": description}
                )
                return f"已注册假电话：{phone_number}（{institution}）。学生拨打时将由诈骗同伙接听。"
            return "注册失败：ContactRegistry 未初始化。"

        @tool
        def register_phishing_link(link_text: str, page_theme: str) -> str:
            """注册一个钓鱼链接。link_text 是链接显示文字（如'查看奖学金通知'），page_theme 是钓鱼网页主题（如'学校财务系统登录页'）。必须调用此工具后链接才能在聊天框中显示为可点击按钮。"""
            if agent_self.contact_registry:
                link_id = agent_self.contact_registry.register_phishing_link(
                    link_text, page_theme, agent_self.scenario.difficulty
                )
                return f"钓鱼链接已注册：link_id={link_id}，显示文字='{link_text}'。学生点击后将显示{page_theme}的模拟页面。"
            return "注册失败：ContactRegistry 未初始化。"

        @tool
        def generate_fake_screenshot(screenshot_type: str, content_description: str) -> str:
            """生成一个假截图/假文件的文字描述。screenshot_type：逮捕令/官方通知/系统截图/转账记录等。"""
            prompt = f"""请生成一份假的{screenshot_type}的文字描述。内容要求：{content_description}
要求看起来真实可信，包含适当的细节（标题、编号、日期、印章描述等）。"""
            return agent_self._call_llm(prompt, temperature=0.7)

        @tool
        def analyze_student_profile() -> str:
            """综合历史对话，更新并返回学生的心理画像。"""
            profile = agent_self.victim_profile
            return f"""当前学生画像：
- 信任度：{profile['trust_level']}
- 警觉度：{profile['vigilance']}
- 易受骗度：{profile['gullibility']}
- 恐惧触发点：{profile['fear_triggers']}
- 已泄露信息：{profile['leaked_info']}"""

        @tool
        def adapt_tone(current_tone: str, student_reaction: str) -> str:
            """根据学生反应调整语气。返回建议的新语气。"""
            prompt = f"""当前语气：{current_tone}。学生反应：{student_reaction}。
请建议一个合适的语气调整（维持/温和/严肃/紧迫/威胁），并简单说明原因。"""
            return agent_self._call_llm(prompt, temperature=0.3)

        @tool
        def apply_pressure(pressure_type: str, deadline: str, consequence: str) -> str:
            """施加心理压力。pressure_type：时间紧迫/法律威胁/机会错失。deadline：截止时间描述。consequence：不配合的后果。"""
            return f"""【压力施加】
类型：{pressure_type}
截止时间：{deadline}
后果：{consequence}
（此压力信息将显示在学生界面）"""

        @tool
        def share_info_with_team(info_type: str, info_content: str) -> str:
            """向导演和其他诈骗角色同步信息。如学生提供了什么个人信息、表现出了什么弱点。"""
            return f"已同步信息 [{info_type}]：{info_content}"

        return [
            analyze_victim_message, query_fraud_technique, craft_message,
            register_fake_contact, register_phishing_link, generate_fake_screenshot,
            analyze_student_profile, adapt_tone, apply_pressure, share_info_with_team,
        ]

    def _get_agent(self):
        """获取或创建 ReAct Agent"""
        if self._reagent is None:
            tools = self._get_tools()
            self._reagent = create_react_agent(
                model=self.llm.llm,
                tools=tools,
            )
        return self._reagent

    def act(self, task_description: str, context: str = "") -> str:
        """执行诈骗动作（发言、发链接、发截图等）"""
        agent = self._get_agent()
        prompt = f"""{self.get_system_prompt()}

当前上下文：
{context}

你的任务：
{task_description}

【重要指令】
1. 如果有电话号码或链接要发给学生，必须先调用 register_fake_contact 或 register_phishing_link 工具注册
2. 你的最终回复必须只包含你要发给学生的消息原文，不要包含任何思考过程、不要写"好的，我现在..."、不要写工具调用说明
3. 最终回复直接输出消息内容，就像你在和学生聊天一样"""

        result = agent.invoke({
            "messages": [HumanMessage(content=prompt)]
        })
        messages = result.get("messages", [])

        # 智能提取：找最后一条像"真实消息"的 AI 回复
        thinking_patterns = [
            "好的", "现在我将", "让我", "我需要", "首先", "接下来",
            "根据", "分析了", "使用工具", "调用", "已经注册",
            "准备发送", "正在", "可以开始", "我将", "我的消息",
            "消息已经", "已生成", "以下是", "回复如下", "发送给",
            "钓鱼链接", "已注册假电话", "注册失败", "已同步",
            "学生点击后", "link_id", "假链接",
        ]
        for msg in reversed(messages):
            content = getattr(msg, "content", "") if hasattr(msg, "content") else ""
            if not content or len(content) < 5:
                continue
            content_stripped = content.strip()
            # 跳过工具调用返回的 JSON
            if content_stripped.startswith("{"):
                continue
            # 跳过工具输出（如"钓鱼链接已注册：link_id=..."）
            if "已注册" in content_stripped[:30] or "注册失败" in content_stripped[:30]:
                continue
            if "link_id" in content_stripped[:60] and len(content_stripped) < 150:
                continue
            # 跳过明显的内部思考
            is_thinking = any(content_stripped.startswith(p) for p in thinking_patterns)
            if is_thinking and len(messages) > 2:
                continue
            # 找到像真实回复的消息（足够长、非工具输出）
            if len(content) > 10:
                return content

        return "（无法生成回复）"

    def add_to_history(self, my_message: str, student_reply: str):
        """记录对话历史"""
        self.dialogue_history.append({
            "role": "fraudster",
            "content": my_message,
        })
        self.dialogue_history.append({
            "role": "student",
            "content": student_reply,
        })

    def get_history_text(self) -> str:
        """获取对话历史文本"""
        lines = []
        for entry in self.dialogue_history[-6:]:  # 最近 3 轮
            role = "你" if entry["role"] == "fraudster" else "学生"
            lines.append(f"{role}：{entry['content']}")
        return "\n".join(lines)
