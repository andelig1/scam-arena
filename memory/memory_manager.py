"""记忆管理器 — 各 Agent 的私有记忆和共享记忆"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MemoryEntry:
    timestamp: float
    event_type: str
    content: str
    metadata: dict = field(default_factory=dict)


class AgentMemory:
    """单个 Agent 的私有记忆"""

    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.events: list[MemoryEntry] = []
        self.max_events = 50

    def add(self, event_type: str, content: str, metadata: dict = None):
        import time
        entry = MemoryEntry(
            timestamp=time.time(),
            event_type=event_type,
            content=content,
            metadata=metadata or {},
        )
        self.events.append(entry)
        if len(self.events) > self.max_events:
            self.events = self.events[-self.max_events:]

    def get_recent(self, n: int = 10) -> list[MemoryEntry]:
        return self.events[-n:]

    def get_by_type(self, event_type: str) -> list[MemoryEntry]:
        return [e for e in self.events if e.event_type == event_type]

    def __str__(self):
        if not self.events:
            return "（空记忆）"
        recent = self.events[-5:]
        return "\n".join(f"[{e.event_type}] {e.content[:100]}" for e in recent)


class FraudTeamMemory:
    """诈骗团队共享记忆 — Director 和所有 Fraudster 共享"""

    def __init__(self):
        self.full_dialogue: list = []
        self.student_profile: dict = {
            "trust_level": 0.5,
            "vigilance": 0.3,
            "gullibility": 0.5,
            "fear_triggers": [],
            "leaked_info": {},
        }
        self.tactics_log: list = []
        self.active_strategy: str = "建立信任"
        self.student_investigation_actions: list = []

    def add_dialogue(self, role: str, content: str):
        self.full_dialogue.append({"role": role, "content": content})

    def update_profile(self, **kwargs):
        self.student_profile.update(kwargs)

    def log_tactic(self, tactic: str, effect: str = ""):
        self.tactics_log.append({"tactic": tactic, "effect": effect})

    def get_profile_summary(self) -> str:
        p = self.student_profile
        return f"""学生画像：
信任度：{p['trust_level']}
警觉度：{p['vigilance']}
已泄露信息：{p.get('leaked_info', {})}"""


class StudentInvestigationLog:
    """学生调查行动记录"""

    def __init__(self):
        self.actions: list = []
        self.correct_checks: int = 0
        self.missed_checks: list[str] = []

    def add_action(self, action_type: str, query: str, result: str):
        self.actions.append({
            "action_type": action_type,
            "query": query,
            "result": result,
        })

    def get_summary(self) -> str:
        if not self.actions:
            return "（未进行任何调查行动）"
        lines = []
        for i, a in enumerate(self.actions, 1):
            lines.append(f"{i}. [{a['action_type']}] {a['query'][:60]}")
        return "\n".join(lines)
