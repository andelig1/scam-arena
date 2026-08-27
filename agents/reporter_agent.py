"""报告生成 Agent — 场景结束后生成反诈报告和定制化建议"""
from agents.base_agent import BaseAgent


class ReporterAgent(BaseAgent):
    """反诈报告生成器"""

    def __init__(self):
        super().__init__("reporter", "反诈报告生成器", "analytical")

    def get_system_prompt(self) -> str:
        return """你是一个反诈骗教育报告生成专家。你的任务是基于互动训练的数据，为大学生生成个性化的反诈能力报告。

【报告要求】
1. 客观公正，既肯定进步也指出不足
2. 语言通俗易懂，适合大学生阅读
3. 建议具体可操作，不是空泛的说教
4. 鼓励为主，但也要明确指出风险点

【报告结构】
1. 场景复盘 — 简要回顾发生了什么
2. 手法分析 — 诈骗方使用了什么手法（如适用）
3. 表现评估 — 学生的优点和不足
4. 薄弱环节 — 需要加强的方面
5. 改进建议 — 具体可操作的下一步行动"""

    def generate_report(
        self,
        scenario_name: str,
        is_fraud: bool,
        difficulty: int,
        dialogue_history: str,
        investigation_summary: str,
        score: float,
        grade: str,
        improvement_areas: list[str],
    ) -> str:
        """生成反诈报告"""
        improvements = "\n".join(f"- {a}" for a in improvement_areas) if improvement_areas else "无具体建议"

        prompt = f"""请生成一份校园反诈互动训练报告。

【基本信息】
场景：{scenario_name}
类型：{'诈骗场景' if is_fraud else '合法场景'}
难度：{difficulty}/5
评分：{score}/100（等级：{grade}）

【对话历史摘要】
{dialogue_history}

【学生调查行动】
{investigation_summary}

【已识别改进点】
{improvements}

请按报告结构生成，控制在 400 字以内。"""
        return self._call_llm(prompt, temperature=0.5)
