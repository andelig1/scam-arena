"""环境事件系统 — 随机注入事件打破纯对话单调感"""
import random
from dataclasses import dataclass
from typing import Optional


@dataclass
class EnvironmentEvent:
    id: str
    event_type: str                # "friend_reminder" / "school_notice" / "news_alert" / "intuition"
    content: str
    trigger_round: int             # 最早触发轮数
    trigger_vigilance_max: float   # 只在学生警觉度低于此值时触发
    probability: float = 0.5       # 触发概率


# 预设环境事件库
PRESET_EVENTS = [
    EnvironmentEvent(
        id="roommate_reminder",
        event_type="friend_reminder",
        content="你的室友路过看了一眼你的屏幕，皱眉说：'这不像是真的，你最好先问一下辅导员。'",
        trigger_round=2,
        trigger_vigilance_max=0.5,
        probability=0.4,
    ),
    EnvironmentEvent(
        id="school_anti_fraud_notice",
        event_type="school_notice",
        content="班级群突然弹出一条群公告：'【安全提醒】近期有不法分子冒充学校部门进行诈骗，请同学们提高警惕，遇到可疑情况请立即联系辅导员。'",
        trigger_round=1,
        trigger_vigilance_max=0.6,
        probability=0.3,
    ),
    EnvironmentEvent(
        id="news_alert",
        event_type="news_alert",
        content="你刷手机时看到一条推送新闻：'XX大学多名学生被冒充客服诈骗，涉案金额超20万元，警方提醒：任何要求转账的客服电话都是诈骗。'",
        trigger_round=2,
        trigger_vigilance_max=0.4,
        probability=0.35,
    ),
    EnvironmentEvent(
        id="intuition_warning",
        event_type="intuition",
        content="你突然想起来，之前在安全教育课上讲过，正规机构不会通过私人手机号联系学生处理财务事务。",
        trigger_round=3,
        trigger_vigilance_max=0.3,
        probability=0.4,
    ),
    EnvironmentEvent(
        id="friend_experience",
        event_type="friend_reminder",
        content="你想起上周室友说过他表哥被冒充公检法骗了5000块，当时就是类似的套路。",
        trigger_round=2,
        trigger_vigilance_max=0.5,
        probability=0.3,
    ),
]


class EnvironmentEventSystem:
    """环境事件管理器"""

    def __init__(self):
        self.triggered_events: list[str] = []
        self.custom_events: list[EnvironmentEvent] = []

    def add_custom_event(self, event: EnvironmentEvent):
        self.custom_events.append(event)

    def check_trigger(self, round_num: int, student_vigilance: float) -> Optional[EnvironmentEvent]:
        """检查是否应该触发环境事件

        Args:
            round_num: 当前轮数
            student_vigilance: 学生当前警觉度 (0-1)

        Returns:
            触发的环境事件，或 None
        """
        all_events = PRESET_EVENTS + self.custom_events

        candidates = [
            e for e in all_events
            if e.id not in self.triggered_events
            and round_num >= e.trigger_round
            and student_vigilance < e.trigger_vigilance_max
        ]

        if not candidates:
            return None

        # 按概率随机触发
        for event in candidates:
            if random.random() < event.probability:
                self.triggered_events.append(event.id)
                return event

        return None

    def reset(self):
        """重置已触发记录"""
        self.triggered_events.clear()
