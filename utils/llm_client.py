"""DeepSeek LLM 客户端

使用 LangChain 调用 DeepSeek API
"""
from typing import Optional, List, Dict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, BaseMessage

from utils.config import LLMConfig, GameConfig


class DeepSeekChatOpenAI(ChatOpenAI):
    """兼容 DeepSeek 思考模式的 ChatOpenAI 子类

    DeepSeek 的思考模式模型在响应中返回 reasoning_content，并要求在后续多轮对话中
    传回该字段。LangGraph 的 ReAct Agent 在多轮工具调用中不会保留 reasoning_content，
    导致第二轮及后续 API 调用报 400 错误。

    解决方案：
    1. extra_body 中设置 enable_thinking=False
    2. 在 _generate 中主动剥离消息里的 reasoning_content
    """

    def __init__(self, **kwargs):
        extra_body = kwargs.pop('extra_body', {})
        extra_body.setdefault('enable_thinking', False)
        extra_body.setdefault('thinking', {'type': 'disabled'})
        kwargs['extra_body'] = extra_body
        super().__init__(**kwargs)

    @staticmethod
    def _strip_reasoning_content(msg: BaseMessage) -> BaseMessage:
        ak = getattr(msg, 'additional_kwargs', None) or {}
        if 'reasoning_content' not in ak:
            return msg
        new_ak = {k: v for k, v in ak.items() if k != 'reasoning_content'}
        new_resp = {k: v for k, v in (getattr(msg, 'response_metadata', None) or {}).items()
                    if k != 'reasoning_content'}
        try:
            return msg.model_copy(update={
                'additional_kwargs': new_ak,
                'response_metadata': new_resp,
            })
        except AttributeError:
            msg_copy = msg.copy()
            msg_copy.additional_kwargs = new_ak
            msg_copy.response_metadata = new_resp
            return msg_copy

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        cleaned = [self._strip_reasoning_content(m) for m in messages]
        return super()._generate(cleaned, stop=stop, run_manager=run_manager, **kwargs)


class DeepSeekClient:
    """DeepSeek LLM 客户端"""

    _instance: Optional["DeepSeekClient"] = None
    _llm: Optional[DeepSeekChatOpenAI] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._llm is None:
            self._initialize()

    def _initialize(self):
        api_key = LLMConfig.DEEPSEEK_API_KEY
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY not found. Please set it in .env file")

        self._llm = DeepSeekChatOpenAI(
            model="deepseek-v4-flash",
            api_key=api_key,
            base_url=LLMConfig.DEEPSEEK_API_BASE,
            temperature=GameConfig.LLM_TEMPERATURE,
            timeout=60,
            max_retries=3,
        )

    @property
    def llm(self) -> DeepSeekChatOpenAI:
        if self._llm is None:
            self._initialize()
        return self._llm

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
    ) -> str:
        langchain_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                langchain_messages.append(SystemMessage(content=content))
            elif role == "user":
                langchain_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                langchain_messages.append(AIMessage(content=content))

        if temperature is not None:
            original_temp = self._llm.temperature
            self._llm.temperature = temperature
            try:
                response = self._llm.invoke(langchain_messages)
            finally:
                self._llm.temperature = original_temp
        else:
            response = self._llm.invoke(langchain_messages)

        return response.content


_global_client: Optional[DeepSeekClient] = None


def get_llm_client() -> DeepSeekClient:
    global _global_client
    if _global_client is None:
        _global_client = DeepSeekClient()
    return _global_client


def reset_llm_client():
    global _global_client
    _global_client = None
    DeepSeekClient._llm = None
    DeepSeekClient._instance = None


def update_api_key(api_key: str):
    """运行时更新 API Key（内存生效，新对局使用新 Key）

    Args:
        api_key: 新的 DeepSeek API Key（非空）
    """
    if not api_key or not api_key.strip():
        raise ValueError("API Key 不能为空")
    LLMConfig.DEEPSEEK_API_KEY = api_key.strip()
    reset_llm_client()


def clear_api_key():
    """清空运行时 API Key（进入未配置状态；调用方需同时持久化到 .env）"""
    LLMConfig.DEEPSEEK_API_KEY = ""
    reset_llm_client()
