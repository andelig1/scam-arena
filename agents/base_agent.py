"""Agent 抽象基类"""
from abc import ABC, abstractmethod
from utils.llm_client import get_llm_client


class BaseAgent(ABC):
    """所有 Agent 的抽象基类"""

    def __init__(self, agent_id: str, role_name: str, personality: str = ""):
        self.agent_id = agent_id
        self.role_name = role_name
        self.personality = personality
        self.memory = None  # 子类设置
        self.llm = get_llm_client()

    @abstractmethod
    def get_system_prompt(self) -> str:
        """返回该 Agent 的系统提示词"""
        ...

    def _call_llm(self, user_prompt: str, temperature: float = None) -> str:
        """简单的 LLM 调用（非 ReAct）"""
        messages = [
            {"role": "system", "content": self.get_system_prompt()},
            {"role": "user", "content": user_prompt},
        ]
        return self.llm.chat(messages, temperature=temperature)

    def _build_context(self, extra: dict = None) -> str:
        """构建上下文信息"""
        parts = []
        if self.memory:
            parts.append(str(self.memory))
        if extra:
            for k, v in extra.items():
                parts.append(f"{k}: {v}")
        return "\n".join(parts)
