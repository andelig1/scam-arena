"""Agent ReAct 推理日志 — 记录思考/工具调用/工具结果（不进游戏界面）

写入 logs/agent_trajectories/{game_id}.jsonl（JSON Lines）。
用于答辩展示与质量分析。开关：.env 的 AGENT_TRAJECTORY_LOG（默认 1）。
"""
import json
import logging
import os
import time
from pathlib import Path

from utils.config import ROOT_DIR

logger = logging.getLogger(__name__)

LOG_DIR = ROOT_DIR / "logs" / "agent_trajectories"
MAX_ENTRY_LEN = 500      # 单条内容截断长度
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5MB 轮转


def _enabled() -> bool:
    return os.getenv("AGENT_TRAJECTORY_LOG", "1") == "1"


def _truncate(text: str, limit: int = MAX_ENTRY_LEN) -> str:
    text = (text or "").strip()
    if len(text) > limit:
        return text[:limit] + "…(截断)"
    return text


def _serialize_message(msg) -> dict:
    """把 LangChain 消息序列化为日志条目"""
    msg_type = getattr(msg, "type", "") or ""
    content = getattr(msg, "content", "") or ""
    entry = {"type": msg_type, "content": _truncate(str(content))}

    # 工具调用参数
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        calls = []
        for tc in tool_calls:
            calls.append({
                "name": tc.get("name", ""),
                "args": _truncate(json.dumps(tc.get("args", {}), ensure_ascii=False)),
            })
        entry["tool_calls"] = calls

    # 工具结果（ToolMessage 的 name）
    name = getattr(msg, "name", None)
    if name:
        entry["tool_name"] = name

    # 兼容 dict 形式的消息
    if isinstance(msg, dict):
        entry = {
            "type": msg.get("type", "unknown"),
            "content": _truncate(str(msg.get("content", ""))),
        }
        name = msg.get("name")
        if name:
            entry["tool_name"] = name
        tc = msg.get("tool_calls")
        if tc:
            entry["tool_calls"] = [
                {"name": c.get("name", ""),
                 "args": _truncate(json.dumps(c.get("args", {}), ensure_ascii=False))}
                for c in tc
            ]
    return entry


def log_agent_trajectory(agent_name: str, game_id: str, round_no, messages) -> None:
    """记录一次 ReAct 调用的完整推理轨迹

    Args:
        agent_name: 智能体名（fraudster/director/supervisor）
        game_id: 对局 ID（未知传 "unknown"）
        round_no: 轮次（未知传 0）
        messages: LangGraph invoke 结果中的 messages 列表
    """
    if not _enabled() or not messages:
        return

    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_path = LOG_DIR / f"{game_id or 'unknown'}.jsonl"
        if file_path.exists() and file_path.stat().st_size > MAX_FILE_BYTES:
            # 简单轮转：旧文件改名 .1.jsonl
            rotated = LOG_DIR / f"{game_id or 'unknown'}.1.jsonl"
            try:
                file_path.replace(rotated)
            except OSError:
                pass

        ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
        lines = []
        for msg in messages:
            entry = _serialize_message(msg)
            record = {
                "ts": ts,
                "agent": agent_name,
                "game": game_id or "unknown",
                "round": int(round_no or 0),
                **entry,
            }
            lines.append(json.dumps(record, ensure_ascii=False))

        with open(file_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        logger.exception("Agent 轨迹日志写入失败")


def read_trajectory(game_id: str, limit: int = 2000) -> list[dict]:
    """读取对局的推理轨迹（供历史弹窗展示）"""
    file_path = LOG_DIR / f"{game_id}.jsonl"
    if not file_path.exists():
        return []
    records = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
                if len(records) >= limit:
                    break
    except OSError:
        return []
    return records
