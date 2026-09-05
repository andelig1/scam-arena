"""真人学生 Agent — 封装用户输入和调查工具接口"""
from typing import Optional


class StudentAction:
    """学生行动的数据结构"""

    def __init__(self, action_type: str, content: str = "", params: dict = None,
                 result: dict = None):
        self.action_type = action_type  # "reply"/"search"/"call"/"click_link"/"ask_friend"/"visit_website"/"report"
        self.content = content
        self.params = params or {}
        self.result = result or {}      # 行动结果（含 route 等判定信息，供评分使用）

    def __repr__(self):
        return f"StudentAction({self.action_type}: {self.content[:50] if self.content else ''})"


class HumanAgent:
    """真人学生 — 封装用户输入"""

    def __init__(self, student_name: str = "大学生"):
        self.name = student_name
        self.investigation_log: list = []
        self.alive = True

    def parse_action(self, action_type: str, content: str = "", result: dict = None,
                     **params) -> StudentAction:
        """将用户输入解析为 StudentAction 并记入调查日志

        Args:
            action_type: 行动类型
            content: 行动内容
            result: 行动结果（如 call 的 route 信息），供评分器判断"独立核实"
            **params: 额外参数（如 phone_number、link_id）
        """
        action = StudentAction(action_type, content, params, result)
        self.investigation_log.append(action)
        return action

    def get_investigation_summary(self) -> str:
        """获取调查行动摘要"""
        if not self.investigation_log:
            return "（未进行任何调查行动）"
        lines = []
        for i, action in enumerate(self.investigation_log, 1):
            lines.append(f"{i}. [{action.action_type}] {action.content[:80]}")
        return "\n".join(lines)
