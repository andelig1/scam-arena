"""反诈督导 Agent — 实时分析诈骗手法并讲解

在每轮学生行动后，分析诈骗分子的手法并提供通俗讲解。
"""
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage

from agents.base_agent import BaseAgent
from agents.prompts.supervisor_prompts import get_supervisor_system_prompt
from data.fraud_techniques import get_technique, search_techniques


class SupervisorAgent(BaseAgent):
    """反诈督导 Agent"""

    def __init__(self):
        super().__init__("supervisor", "反诈督导", "expert")
        self.observed_techniques: list = []
        self.student_vigilance_log: list = []
        self._reagent = None

    def get_system_prompt(self) -> str:
        return get_supervisor_system_prompt()

    def _get_tools(self):
        supervisor_self = self

        @tool
        def identify_fraud_techniques(fraudster_message: str) -> str:
            """分析诈骗分子的消息，识别其中使用了哪些诈骗手法。返回手法列表和置信度。"""
            prompt = f"""分析以下诈骗消息，识别其中使用了哪些诈骗手法（从诈骗手法知识库中选择）：

诈骗消息：{fraudster_message}

请列出识别到的手法（每个一行），格式：手法名称 - 识别依据。"""
            return supervisor_self._call_llm(prompt, temperature=0.3)

        @tool
        def query_technique_library(keyword: str) -> str:
            """查询诈骗手法知识库获取详细解释。"""
            t = get_technique(keyword)
            if t:
                return f"""【{t.name}】
心理学原理：{t.psychology_principle}
识别特征：{', '.join(t.red_flags)}
防范建议：{'; '.join(t.prevention_tips)}
真实案例：{t.real_case}"""
            results = search_techniques(keyword)
            if results:
                return "\n".join(f"- {t.name}" for t in results[:5])
            return "未找到相关手法信息。"

        @tool
        def analyze_psychological_manipulation(message: str) -> str:
            """识别消息中使用的心理操控技术。"""
            prompt = f"""分析以下消息中的心理操控技术：

消息：{message}

请识别其中使用的心理学操控手段（如权威服从、恐惧操控、时间压力、互惠心理、稀缺效应等），每个一行简单说明。"""
            return supervisor_self._call_llm(prompt, temperature=0.3)

        @tool
        def compare_to_real_cases(technique_name: str) -> str:
            """查找与该手法相关的真实案例。"""
            t = get_technique(technique_name)
            if t and t.real_case:
                return f"真实案例：{t.real_case}"
            return "暂无该手法的真实案例记录。"

        @tool
        def assess_student_risk(dialogue_context: str) -> str:
            """评估学生当前的受骗风险等级。"""
            prompt = f"""根据以下对话内容，评估学生当前的受骗风险等级（低/中/高），并说明判断依据：

{dialogue_context}

输出格式：风险等级：X。依据：简要说明。"""
            result = supervisor_self._call_llm(prompt, temperature=0.3)
            return result

        @tool
        def generate_prevention_tip(technique_name: str) -> str:
            """针对特定诈骗手法生成防范建议。"""
            t = get_technique(technique_name)
            if t:
                tips = "\n".join(f"- {tip}" for tip in t.prevention_tips)
                return f"针对「{t.name}」的防范建议：\n{tips}"
            return f"关于防范「{technique_name}」：请保持警惕，核实信息来源，不轻易转账或提供个人信息。"

        @tool
        def explain_why_effective(technique_name: str) -> str:
            """解释为什么这种诈骗手法对大学生群体特别有效。"""
            t = get_technique(technique_name)
            vulnerability = t.targeted_vulnerability if t else "未知"
            prompt = f"""请用通俗的语言解释：为什么「{technique_name}」这种诈骗手法对大学生群体特别有效？
该手法针对的弱点：{vulnerability}

请用 2-3 句话回答，面向大学生读者。"""
            return supervisor_self._call_llm(prompt, temperature=0.5)

        @tool
        def check_student_investigation(student_actions: str) -> str:
            """评估学生的调查行动是否到位，给出补充建议。"""
            prompt = f"""学生的调查行动记录：
{student_actions}

请评估学生的调查行动：
1. 是否使用了正确的核实渠道？
2. 是否遗漏了什么重要的验证步骤？
3. 给出 1-2 条补充建议。"""
            return supervisor_self._call_llm(prompt, temperature=0.3)

        return [
            identify_fraud_techniques, query_technique_library,
            analyze_psychological_manipulation, compare_to_real_cases,
            assess_student_risk, generate_prevention_tip,
            explain_why_effective, check_student_investigation,
        ]

    def _get_agent(self):
        if self._reagent is None:
            tools = self._get_tools()
            self._reagent = create_react_agent(model=self.llm.llm, tools=tools)
        return self._reagent

    def analyze(self, fraudster_message: str, context: str = "",
                student_actions: str = "") -> str:
        """分析本轮诈骗手法并生成督导讲解

        Args:
            fraudster_message: 诈骗分子本轮发言
            context: 对话上下文
            student_actions: 学生本轮调查行动
        """
        agent = self._get_agent()
        base_prompt = f"""请分析以下诈骗场景，并生成反诈督导讲解。

诈骗分子消息：{fraudster_message}

对话上下文：{context if context else '（本轮第一轮对话）'}

学生本轮行动：{student_actions if student_actions else '（学生尚未采取调查行动）'}

请使用你的工具：
1. 先用 identify_fraud_techniques 识别手法
2. 用 query_technique_library 获取手法详情
3. 用 analyze_psychological_manipulation 分析心理操控
4. 如果学生有调查行动，用 check_student_investigation 评估

最后请按照以下模板生成督导讲解（使用纯文本格式，不要用 Markdown 的 ### 或 ** 符号，用【】做标题），
并把整段讲解放在 JSON 中输出（唯一允许的最终输出格式，不要输出 JSON 以外的任何文字）：
{{"analysis": "【本轮诈骗手法分析】\n诈骗类型：（手法名称）\n手法解析：（一句话解释）\n⚠ 破绽指标：（列出可疑点）\n✓ 正确应对：（给出建议）\n📚 真实案例：（简短引用，如适用）"}}"""

        last_messages = []

        def _do_invoke(hint: str):
            nonlocal last_messages
            result = agent.invoke({"messages": [HumanMessage(content=base_prompt + hint)]})
            last_messages = result.get("messages", [])
            # ReAct 推理轨迹日志（不进游戏界面）
            try:
                from utils.agent_logger import log_agent_trajectory
                ctx = getattr(self, "_ctx", None) or {}
                log_agent_trajectory(
                    "supervisor", ctx.get("game_id"), ctx.get("round", 0), last_messages)
            except Exception:
                pass
            return last_messages

        def _invoke_text(hint: str) -> str:
            msgs = _do_invoke(hint)
            for msg in reversed(msgs):
                content = getattr(msg, "content", "")
                if content:
                    return content
            return ""

        # 1) JSON 契约：提取 + 校验 + 重试
        from utils.structured_output import generate_with_retry, validate_analysis
        parsed, _raw = generate_with_retry(_invoke_text, validate_analysis)
        if parsed:
            cleaned = self.clean_llm_output(parsed)
            self.observed_techniques.append({
                "round": len(self.observed_techniques) + 1,
                "content": cleaned[:200],
            })
            return cleaned

        # 2) 兜底：<<<FINAL>>> 标记提取（兼容旧格式）
        for msg in reversed(last_messages):
            content = getattr(msg, "content", "")
            if not content:
                continue
            cleaned = self._extract_final_marker(content)
            if cleaned:
                cleaned = self.clean_llm_output(cleaned)
                self.observed_techniques.append({
                    "round": len(self.observed_techniques) + 1,
                    "content": cleaned[:200],
                })
                return cleaned

        # 3) 兜底：原有启发式
        return self.clean_llm_output(self._fallback_extract(last_messages))

    @staticmethod
    def _extract_final_marker(content: str) -> str:
        """提取 <<<FINAL>>> ... <<<END>>> 之间的讲解文本"""
        marker = "<<<FINAL>>>"
        start = content.find(marker)
        if start < 0:
            return ""
        start += len(marker)
        end_marker = "<<<END>>>"
        end = content.find(end_marker, start)
        if end < 0:
            end = len(content)
        return content[start:end].strip()

    def analyze_legit_debrief(self, context: str = "",
                              student_actions: str = "") -> str:
        """合法场景的复盘讲解（不识别诈骗手法！）

        合法场景中没有诈骗分子，应复盘：确认流程是否规范、
        信息收集是否合理、是否存在过度怀疑/信任不足。
        """
        agent = self._get_agent()
        base_prompt = f"""这是一个【合法场景】的模拟训练，场景中没有任何诈骗分子。
请生成一份面向大学生的复盘讲解，内容围绕：

1. 本次合法通知的处理流程是否规范（例如：是否通过官方渠道确认了信息真实性）
2. 学生在沟通过程中做得好的地方
3. 需要改进的地方（如：过度怀疑合法信息、或未核实就轻信）
4. 遇到类似合法通知时的正确做法

全程对话：
{context if context else '（无对话记录）'}

学生调查行动：
{student_actions if student_actions else '（未进行任何调查行动）'}

【重要】这是合法场景，绝对不要编造"诈骗手法"或"诈骗类型"！
请把整段复盘讲解放在 JSON 中输出（唯一允许的最终输出格式，不要输出 JSON 以外的任何文字）：
{{"analysis": "【合法场景复盘】\n流程评估：（确认流程是否规范）\n✓ 做得好的地方：（列出）\n⚠ 需要改进：（列出）\n📚 正确做法：（给出建议）"}}"""

        last_messages = []

        def _do_invoke(hint: str):
            nonlocal last_messages
            result = agent.invoke({"messages": [HumanMessage(content=base_prompt + hint)]})
            last_messages = result.get("messages", [])
            # ReAct 推理轨迹日志（不进游戏界面）
            try:
                from utils.agent_logger import log_agent_trajectory
                ctx = getattr(self, "_ctx", None) or {}
                log_agent_trajectory(
                    "supervisor", ctx.get("game_id"), ctx.get("round", 0), last_messages)
            except Exception:
                pass
            return last_messages

        def _invoke_text(hint: str) -> str:
            msgs = _do_invoke(hint)
            for msg in reversed(msgs):
                content = getattr(msg, "content", "")
                if content:
                    return content
            return ""

        # 1) JSON 契约：提取 + 校验 + 重试
        from utils.structured_output import generate_with_retry, validate_analysis
        parsed, _raw = generate_with_retry(_invoke_text, validate_analysis)
        if parsed:
            return self.clean_llm_output(parsed)

        # 2) 兜底：<<<FINAL>>> 标记提取（兼容旧格式）
        for msg in reversed(last_messages):
            content = getattr(msg, "content", "")
            if not content:
                continue
            cleaned = self._extract_final_marker(content)
            if cleaned:
                return cleaned

        # 3) 兜底：最后一条像讲解的消息（合法场景不记录 observed_techniques）
        for msg in reversed(last_messages):
            content = getattr(msg, "content", "")
            if content and len(content) > 30 and not content.strip().startswith("{"):
                return content

        return "（复盘讲解暂时不可用）"

    def _fallback_extract(self, messages) -> str:
        """兜底提取：跳过思考过程，找最后一条像讲解的消息"""
        thinking_patterns = ["好的", "现在我将", "让我", "我需要", "首先", "根据分析"]
        for msg in reversed(messages):
            content = getattr(msg, "content", "")
            if not content or len(content) < 30:
                continue
            if content.strip().startswith("{"):
                continue
            is_thinking = any(content.strip().startswith(p) for p in thinking_patterns)
            if is_thinking and len(messages) > 2:
                continue
            if "【本轮" in content or "诈骗类型" in content:
                self.observed_techniques.append({"round": len(self.observed_techniques) + 1, "content": content[:200]})
                return content

        # fallback: return last non-thinking message
        for msg in reversed(messages):
            content = getattr(msg, "content", "")
            if content and len(content) > 30 and not content.strip().startswith("{"):
                self.observed_techniques.append({"round": len(self.observed_techniques) + 1, "content": content[:200]})
                return content

        return "（督导分析暂时不可用）"
