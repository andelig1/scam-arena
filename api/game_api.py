"""游戏 API — REST + SSE 流式输出"""
import json
import uuid
import time
from flask import Response, request
from core.game_engine import AntiFraudGameEngine


# 全局游戏实例存储
_games: dict[str, AntiFraudGameEngine] = {}


def _get_engine(game_id: str) -> AntiFraudGameEngine:
    if game_id not in _games:
        raise ValueError(f"Game {game_id} not found")
    return _games[game_id]


def sse_event(event_type: str, data: dict) -> str:
    """生成 SSE 事件字符串"""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ================================================================
# REST 端点
# ================================================================

def init_game():
    """POST /api/game/init"""
    data = request.get_json() or {}
    scenario_id = data.get("scenario_id", "fake_scholarship")

    engine = AntiFraudGameEngine()
    game_id = str(uuid.uuid4())[:8]
    _games[game_id] = engine

    state = engine.init_game(scenario_id)
    state["game_id"] = game_id

    return {"success": True, "data": state}


def get_state(game_id: str):
    """GET /api/game/state/<game_id>"""
    engine = _get_engine(game_id)
    return {"success": True, "data": engine.get_state()}


def get_contacts(game_id: str):
    """GET /api/game/contacts/<game_id>"""
    engine = _get_engine(game_id)
    return {"success": True, "data": engine.get_contacts()}


def student_action(game_id: str):
    """POST /api/game/student-action"""
    data = request.get_json() or {}
    engine = _get_engine(game_id)

    action_type = data.get("action_type", "reply")
    content = data.get("content", "")
    params = data.get("params", {})

    result = engine.handle_student_action(action_type, content, **params)

    supervisor_analysis = None
    env_event = None

    if action_type == "reply" and engine.scenario.is_fraud:
        supervisor_analysis = engine.run_supervisor_analysis()
        env_event = engine.check_environment_event()

    new_links = engine.get_new_links()

    return {
        "success": True,
        "data": {
            "action_result": result,
            "supervisor_analysis": supervisor_analysis,
            "environment_event": env_event,
            "state": engine.get_state(),
            "new_links": new_links,
        }
    }


def player_judge(game_id: str):
    """POST /api/game/judgment"""
    data = request.get_json() or {}
    engine = _get_engine(game_id)

    student_choice = data.get("choice", "fraud")
    result = engine.run_judgment(student_choice)
    debrief = engine.run_debrief()
    report = engine.generate_report()

    return {
        "success": True,
        "data": {
            "judgment": result,
            "debrief": debrief,
            "report": report,
        }
    }


def get_report(game_id: str):
    """GET /api/game/report/<game_id>"""
    engine = _get_engine(game_id)
    report = engine.generate_report()
    return {"success": True, "data": {"report": report}}


# ================================================================
# SSE 流式端点
# ================================================================

def round_stream():
    """POST /api/game/round-stream — SSE 流式一轮交互"""
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    student_action = data.get("student_action", None)

    engine = _get_engine(game_id)

    def generate():
        # 1. 诈骗方行动
        if engine.scenario.is_fraud:
            result = engine.start_interaction()
            yield sse_event("fraudster_action", result)

            # 发送已注册链接
            links = engine.contact_registry.get_all_links()
            if links:
                yield sse_event("links_updated", {"links": links})

            # 等待学生行动
            yield sse_event("awaiting_student", {
                "round": engine.controller.current_round,
                "available_actions": engine.controller.get_available_actions(),
            })
        else:
            engine.controller.start_round()
            yield sse_event("awaiting_student", {
                "round": engine.controller.current_round,
                "available_actions": engine.controller.get_available_actions(),
                "hint": "这是一个合法场景的通知，请做出回应",
            })

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


def round_continue(game_id: str):
    """POST /api/game/round-continue — 继续流式输出（学生已回复）"""
    data = request.get_json() or {}
    engine = _get_engine(game_id)

    student_action = data.get("student_action", {})
    action_type = student_action.get("type", "reply")
    content = student_action.get("content", "")
    params = student_action.get("params", {})

    def generate():
        # 处理学生行动
        result = engine.handle_student_action(action_type, content, **params)
        yield sse_event("student_action_result", result)

        # 督导分析
        if engine.scenario.is_fraud:
            analysis = engine.run_supervisor_analysis()
            yield sse_event("supervisor_analysis", {"content": analysis})

        # 环境事件
        event = engine.check_environment_event()
        if event:
            yield sse_event("environment_event", event)

        # 状态更新
        yield sse_event("state_update", engine.get_state())

        # 是否应该进入判断
        if engine.controller.should_enter_judgment():
            yield sse_event("ready_for_judgment", {"message": "请做出最终判断"})

        yield sse_event("round_complete", {"round": engine.controller.current_round})

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
