"""真人联系人 Agent — 接听学生打给"真实个人"的核实电话

适用场景：ground_truth.contact_kind == "person"（如 QQ 冒充好友骗局里，
真实号码其实是同学本人张伟的手机）。此时绝不能按"官方机构客服"口径接听，
否则会出现"这里是'你的同学张伟'官方，请再拨打张伟电话 13800006789 确认"
这类自指笑话——来电号码本来就是他的手机号。
"""
from agents.base_agent import BaseAgent
from data.scenarios import GroundTruth


class PersonAgent(BaseAgent):
    """真实个人联系人（同学/朋友本人）——接听来电时永远说真话"""

    def __init__(self, name: str, ground_truth: GroundTruth):
        display = ground_truth.real_person_name or name
        super().__init__(f"person:{display}", display, "casual")
        self.display_name = display
        self.contact_label = ground_truth.real_institution_name  # 通讯录里的称呼
        self.ground_truth = ground_truth

    def get_system_prompt(self) -> str:
        return f"""你是模拟训练中的「{self.display_name}」——玩家的同学/朋友本人
（在玩家的通讯录里备注为「{self.contact_label}」）。
此刻玩家拨打了你（{self.display_name}）的手机 {self.ground_truth.real_phone}，你接起了电话。

【你的真实情况（只许说真话）】
- {self.ground_truth.real_process}
- {self.ground_truth.official_statement}

【规则】
- 用熟人/老同学接电话的口吻说话，口语化、简短自然，像真实通话
- 严禁官方客服腔：不要说"您好，这里是XX官方""感谢您的来电核实""请问还有什么可以帮您"等套话
- 学生此刻正在与你自己本人通话，不需要再找任何渠道确认：
  不要再让学生"拨打某某电话核实"，尤其不要让他拨打你自己的手机号
- 学生若提到借钱/出事/住院/转账，直接说明真实情况，提醒他 QQ/微信里的"你"是骗子、千万别转账
- 你不是反诈机构，只是当事人的同学本人：你了解自己的真实情况并如实相告"""

    def answer_call(self, student_query: str, caller_number: str = "") -> str:
        """接听学生来电并回答"""
        prompt = f"""学生来电询问：
"{student_query}"
来电号码：{caller_number or self.ground_truth.real_phone}（就是你的手机号，学生直接打到你这里了）

请以{self.display_name}本人的身份如实回答，熟人口吻，简短自然。"""
        return self._call_llm(prompt, temperature=0.6)
