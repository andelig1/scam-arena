"""结构化输出 — JSON 契约 + 校验 + 自动重试

Agent 最终输出要求为合法 JSON（如 {"messages": [...]} / {"analysis": "..."}），
提取 → 校验 → 失败重试（≤2 次）→ 仍失败返回 None 由调用方走 fallback 链。
"""
import json
import re


def extract_json(text: str):
    """从 LLM 输出中提取 JSON 对象（剥离代码块/前后噪音）"""
    if not text:
        return None
    t = text.strip()
    # 剥离 ```json ... ``` 代码块
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
        t = t.strip()
    start = t.find("{")
    end = t.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(t[start:end + 1])
    except (json.JSONDecodeError, ValueError):
        return None


def validate_messages(v) -> list | None:
    """校验诈骗分子输出：{"messages": [1~3 条非空 str]}；通过返回消息列表"""
    if not isinstance(v, dict):
        return None
    msgs = v.get("messages")
    if not isinstance(msgs, list) or not msgs:
        return None
    msgs = [str(m).strip() for m in msgs if str(m).strip()]
    if not msgs or len(msgs) > 3:
        return None
    if any(len(m) > 500 for m in msgs):
        return None
    return msgs


def validate_analysis(v) -> str | None:
    """校验督导输出：{"analysis": 非空 str}；通过返回文本"""
    if not isinstance(v, dict):
        return None
    a = v.get("analysis")
    if not isinstance(a, str) or not a.strip():
        return None
    return a.strip()


def generate_with_retry(invoke_fn, validator, max_retries: int = 2):
    """调用 LLM 直到输出通过校验

    Args:
        invoke_fn: callable(hint: str) -> str（返回 LLM 原始输出）
        validator: callable(obj) -> 校验通过的值 或 None
        max_retries: 重试次数上限

    Returns:
        (result, raw_text)：result 为校验通过的值（全部失败为 None），
        raw_text 为最后一次原始输出（供 fallback 链使用）
    """
    raw = ""
    for attempt in range(max_retries + 1):
        if attempt > 0:
            hint = ("\n\n【系统提示】你上一次的输出格式不符合要求！"
                    "请只输出合法的 JSON，不要包含任何其他文字、代码块标记或解释。")
        else:
            hint = ""
        raw = invoke_fn(hint) or ""
        obj = extract_json(raw)
        if obj is not None:
            result = validator(obj)
            if result is not None:
                return result, raw
    return None, raw
