"""场景控制器 — 管理阶段切换和对话轮数"""
from enum import Enum


class GamePhase(Enum):
    WAITING = "waiting"
    INTRO = "intro"
    INTERACTION = "interaction"
    JUDGMENT = "judgment"
    DEBRIEF = "debrief"
    REPORT = "report"
    FINISHED = "finished"


class SceneController:
    """场景阶段状态机"""

    def __init__(self, max_rounds: int = 5):
        self.state: GamePhase = GamePhase.WAITING
        self.current_round: int = 0
        self.max_rounds: int = max_rounds
        self.dialogue_history: list = []  # [TurnRecord, ...]
        self.pressure_active: bool = False
        self.pressure_deadline: str = ""
        self.student_actions_this_round: int = 0
        self.max_actions_per_round: int = 3  # 压力状态下减少

    def advance_to(self, phase: GamePhase):
        """切换到指定阶段"""
        self.state = phase

    def start_round(self):
        """开始新一轮"""
        self.current_round += 1
        self.student_actions_this_round = 0

    def should_enter_judgment(self) -> bool:
        """是否应该进入判断环节"""
        return self.current_round >= self.max_rounds

    def get_available_actions(self) -> int:
        """获取学生当前可用行动数（压力状态下减少）"""
        if self.pressure_active:
            return max(1, self.max_actions_per_round - 1)
        return self.max_actions_per_round

    def can_student_act(self) -> bool:
        """学生是否可以继续行动"""
        return self.student_actions_this_round < self.get_available_actions()

    def record_action(self):
        """记录一次学生行动"""
        self.student_actions_this_round += 1

    def record_dialogue(self, turn_record: dict):
        """记录一轮对话"""
        self.dialogue_history.append(turn_record)

    def set_pressure(self, active: bool, deadline: str = ""):
        """设置压力状态"""
        self.pressure_active = active
        self.pressure_deadline = deadline

    def get_status_summary(self) -> str:
        """获取状态摘要"""
        return f"""阶段：{self.state.value}
当前轮数：{self.current_round}/{self.max_rounds}
压力状态：{'活跃' if self.pressure_active else '无'}"""
