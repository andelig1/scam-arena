"""官方机构 Agent — 接听学生核实电话

基于场景 ground_truth 作答，永远说真话。
"""
from agents.base_agent import BaseAgent
from agents.prompts.official_prompts import get_official_system_prompt
from data.scenarios import GroundTruth


class OfficialAgent(BaseAgent):
    """真实官方机构工作人员"""

    def __init__(self, institution_name: str, ground_truth: GroundTruth):
        super().__init__("official", institution_name, "professional")
        self.institution = institution_name
        self.ground_truth = ground_truth

    def get_system_prompt(self) -> str:
        truth_info = f"""机构名称：{self.ground_truth.real_institution_name}
官方电话：{self.ground_truth.real_phone}
官方网站：{self.ground_truth.real_website}
真实流程：{self.ground_truth.real_process}
官方声明：{self.ground_truth.official_statement}"""
        return get_official_system_prompt(self.institution, truth_info)

    def answer_call(self, student_query: str, caller_number: str = "") -> str:
        """接听学生来电并回答

        Args:
            student_query: 学生的询问内容
            caller_number: 学生拨打的号码（用于确认他们拨对了）
        """
        prompt = f"""学生来电询问：
"{student_query}"

学生拨打的号码：{caller_number or self.ground_truth.real_phone}

请以{self.institution}工作人员的身份专业地回答。如果学生询问的事项与你知道的真实信息不符，直接告知真相。

注意：学生正在拨打的就是本机构官方电话（{self.ground_truth.real_phone}），他已经在你面前、处于正确核实渠道——
不要建议他"再拨打官方电话/再换渠道核实"，直接回答即可。"""
        return self._call_llm(prompt, temperature=0.5)

    def chat_reply(self, student_message: str, context: str = "") -> str:
        """回复学生的聊天消息（如微信/QQ 上咨询辅导员）

        与接电话一样：基于真实信息作答，永远说真话。
        """
        prompt = f"""学生发来消息：
"{student_message}"

{context}

请以{self.institution}工作人员的身份通过消息回复。要求：
- 语气专业、耐心，像真实的官方工作人员在消息里答疑
- 如果学生询问的事项与真实信息不符，直接告知真相，并给出正确流程
- 回复口语化一些（消息沟通），但保持正式得体，控制在 100 字以内"""
        return self._call_llm(prompt, temperature=0.5)
