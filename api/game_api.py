"""游戏 API — REST + SSE 流式输出"""
import json
import logging
import time
import uuid
from flask import Response, request

from core.game_engine import AntiFraudGameEngine
from storage import game_store

logger = logging.getLogger(__name__)


# 全局游戏实例存储（内存会话缓存；持久化由 game_store 负责）
_games: dict[str, AntiFraudGameEngine] = {}

# 会话 TTL：超过该时长的内存会话将被清理（秒）
_GAME_TTL_SECONDS = 60 * 60 * 6


def _get_engine(game_id: str) -> AntiFraudGameEngine:
    if game_id not in _games:
        raise ValueError(f"Game {game_id} not found")
    return _games[game_id]


def _prune_stale_games():
    """清理过期内存会话"""
    now = time.time()
    stale = [gid for gid, engine in _games.items()
             if getattr(engine, "_created_at", now) < now - _GAME_TTL_SECONDS]
    for gid in stale:
        _games.pop(gid, None)
    if stale:
        logger.info("已清理 %d 个过期内存会话", len(stale))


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
    learner_id = (data.get("learner_id") or "local").strip()[:64] or "local"

    # L1 随机场景：模板池随机生成（不调用 LLM）
    if scenario_id == "__random__":
        from data.scenario_generator import generate_random_scenario
        scenario_id = generate_random_scenario().id

    _prune_stale_games()

    engine = AntiFraudGameEngine()
    engine._created_at = time.time()
    game_id = str(uuid.uuid4())[:8]
    engine._game_id = game_id
    _games[game_id] = engine

    state = engine.init_game(scenario_id)
    state["game_id"] = game_id

    # 存档：创建对局记录
    try:
        game_store.create_game(
            game_id=game_id,
            scenario_id=state["scenario"]["id"],
            scenario_name=state["scenario"]["name"],
            is_fraud=state["scenario"]["is_fraud"],
            difficulty=state["scenario"]["difficulty"],
            learner_id=learner_id,
        )
    except Exception:
        logger.exception("创建对局存档失败")
    state["learner_id"] = learner_id

    logger.info("新对局 %s 场景=%s", game_id, scenario_id)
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

    # 说明：督导分析已改为对局结束时统一进行（见 /api/game/judgment），
    # 每轮不再实时分析，避免打断沉浸体验
    try:
        env_event = engine.check_environment_event()
    except Exception:
        logger.exception("环境事件检查失败 game=%s", game_id)
        env_event = None

    new_links = engine.get_new_links()

    # 存档：同步对话轮次
    try:
        game_store.sync_turns(game_id, engine.controller.dialogue_history)
    except Exception:
        logger.exception("同步轮次存档失败 game=%s", game_id)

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


def group_chat(game_id: str):
    """POST /api/game/group-chat — 班级群发言"""
    data = request.get_json() or {}
    engine = _get_engine(game_id)
    message = data.get("message", "").strip()
    if not message:
        return {"success": False, "error": "消息不能为空"}, 400

    try:
        reply = engine.group_chat_reply(message)
    except Exception:
        logger.exception("群聊回复失败 game=%s", game_id)
        reply = "（群里的同学暂时没有回应）"

    return {"success": True, "data": {"response": reply}}


def player_judge(game_id: str):
    """POST /api/game/judgment"""
    data = request.get_json() or {}
    engine = _get_engine(game_id)

    student_choice = data.get("choice", "fraud")
    result = engine.run_judgment(student_choice)
    debrief = engine.run_debrief()
    report = engine.generate_report()

    # 存档：写入评分与复盘
    try:
        # 识别到的手法摘要（学习档案"薄弱手法"数据源之一）
        techniques = [
            {"round": t.get("round", 0), "content": t.get("content", "")[:100]}
            for t in engine.supervisor.observed_techniques
        ]
        game_store.finish_game(
            game_id=game_id,
            phase="finished",
            score=result["score"],
            grade=result["grade"],
            correct=result["correct"],
            student_choice=result["student_choice"],
            score_detail={
                "judgment": result.get("judgment", ""),
                "scenario_type": result.get("scenario_type", ""),
            },
            dimension_scores=result.get("dimension_scores"),
            techniques_identified=techniques,
            improvement_areas=result.get("improvement_areas", []),
            report=report,
            confession=debrief.get("fraudster_confession", ""),
            debrief=debrief.get("supervisor_debrief", ""),
        )
        game_store.sync_turns(game_id, engine.controller.dialogue_history)
    except Exception:
        logger.exception("写入对局存档失败 game=%s", game_id)

    logger.info("对局 %s 结束 评分=%s 等级=%s", game_id, result["score"], result["grade"])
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


def abandon_game(game_id: str):
    """POST /api/game/abandon — 放弃未完成对局（不保存存档）"""
    _games.pop(game_id, None)
    try:
        game_store.delete_game(game_id)
    except Exception:
        logger.exception("删除对局存档失败 game=%s", game_id)
    logger.info("放弃对局 %s（未保存）", game_id)
    return {"success": True}


# ================================================================
# 配置（API Key）
# ================================================================

def get_api_key():
    """GET /api/config/api-key — 获取当前 API Key"""
    from utils.config import LLMConfig
    return {"success": True, "data": {"api_key": LLMConfig.DEEPSEEK_API_KEY or ""}}


def set_api_key():
    """POST /api/config/api-key — 修改 API Key（运行时生效 + 持久化到 .env）"""
    data = request.get_json() or {}
    key = (data.get("api_key") or "").strip()
    if len(key) < 8:
        return {"success": False, "error": "API Key 格式不正确"}, 400

    from utils import llm_client
    from utils.config import persist_env_value

    llm_client.update_api_key(key)
    try:
        persist_env_value("DEEPSEEK_API_KEY", key)
    except Exception:
        logger.exception("API Key 写入 .env 失败（运行时已生效）")
    logger.info("API Key 已更新")
    return {"success": True, "data": {"api_key": key}}


# ================================================================
# 历史对局（存档查询）
# ================================================================

def history_list():
    """GET /api/game/history — 对局列表（只显示已完成对局，可按 learner 过滤）"""
    learner_id = request.args.get("learner_id")
    try:
        games = game_store.list_games(finished_only=True, learner_id=learner_id)
    except Exception:
        logger.exception("读取对局列表失败")
        games = []
    return {"success": True, "data": {"games": games}}


def history_detail(game_id: str):
    """GET /api/game/history/<game_id> — 对局详情（含每轮 agent 分析与评分）"""
    try:
        game = game_store.get_game(game_id)
    except Exception:
        logger.exception("读取对局详情失败 game=%s", game_id)
        return {"success": False, "error": "读取失败"}, 500
    if game is None:
        return {"success": False, "error": "对局不存在"}, 404
    return {"success": True, "data": game}


def trajectory(game_id: str):
    """GET /api/game/trajectory/<game_id> — 该局的 Agent ReAct 推理日志"""
    from utils.agent_logger import read_trajectory
    try:
        records = read_trajectory(game_id)
    except Exception:
        logger.exception("读取推理日志失败 game=%s", game_id)
        return {"success": False, "error": "读取失败"}, 500
    return {"success": True, "data": {"game_id": game_id, "records": records}}


# ================================================================
# 学习档案（learner）
# ================================================================

def _learner_id_from_request() -> str:
    args = request.args
    return (args.get("learner_id") or "local").strip()[:64] or "local"


def learner_profile():
    """GET /api/learner/profile — 学习者汇总 + 前后测成绩"""
    learner_id = _learner_id_from_request()
    games = game_store.get_learner_games(learner_id)
    finished = [g for g in games if g.get("score") is not None]
    avg = round(sum(g["score"] for g in finished) / len(finished), 1) if finished else 0
    best = max((g["score"] for g in finished), default=0)
    grades = {}
    for g in finished:
        grades[g["grade"]] = grades.get(g["grade"], 0) + 1

    pre = game_store.get_quiz(learner_id, "pre")
    post = game_store.get_quiz(learner_id, "post")
    improve = None
    if pre and post and pre["total"]:
        improve = round((post["score"] - pre["score"]) / pre["total"] * 100, 1)

    return {"success": True, "data": {
        "learner_id": learner_id,
        "total_games": len(finished),
        "avg_score": avg,
        "best_score": best,
        "grade_distribution": grades,
        "pre_test": {"score": pre["score"], "total": pre["total"]} if pre else None,
        "post_test": {"score": post["score"], "total": post["total"]} if post else None,
        "improvement": improve,
    }}


def learner_curve():
    """GET /api/learner/curve — 成绩曲线（按时间升序）"""
    learner_id = _learner_id_from_request()
    games = game_store.get_learner_games(learner_id)
    data = [
        {"created_at": g["created_at"], "score": g["score"],
         "grade": g["grade"], "scenario_name": g["scenario_name"]}
        for g in games if g.get("score") is not None
    ]
    return {"success": True, "data": {"curve": data[-20:]}}


def learner_radar():
    """GET /api/learner/radar — 五维平均分（最近 20 局）"""
    learner_id = _learner_id_from_request()
    games = game_store.get_learner_games(learner_id)[-20:]
    dims = {"judgment": [], "investigation": [], "vigilance": [],
            "details": [], "efficiency": []}
    for g in games:
        ds = g.get("dimension_scores") or {}
        for k in dims:
            if ds.get(k) is not None:
                dims[k].append(ds[k])
    avg = {k: (round(sum(v) / len(v), 1) if v else 0) for k, v in dims.items()}
    return {"success": True, "data": {"radar": avg, "samples": len(games)}}


def learner_weaknesses():
    """GET /api/learner/weaknesses — 误判类型 + 薄弱手法（按场景手法聚合）"""
    learner_id = _learner_id_from_request()
    games = game_store.get_learner_games(learner_id)

    wrong_types = {"false_negative": 0, "false_positive": 0}
    technique_miss = {}   # technique_id -> 误判次数
    from data.scenarios import get_scenario
    from data.fraud_techniques import TECHNIQUE_LIBRARY
    for g in games:
        if g.get("correct") is False:
            sd = g.get("score_detail") or {}
            jt = sd.get("judgment", "")
            if jt in wrong_types:
                wrong_types[jt] += 1
            # 该局场景的手法即"薄弱手法"候选
            try:
                sc = get_scenario(g["scenario_id"])
                for t in sc.primary_techniques:
                    technique_miss[t] = technique_miss.get(t, 0) + 1
            except ValueError:
                pass

    weak = sorted(
        [{"technique_id": t,
          "name": TECHNIQUE_LIBRARY[t].name if t in TECHNIQUE_LIBRARY else t,
          "count": c}
         for t, c in technique_miss.items()],
        key=lambda x: -x["count"],
    )[:10]
    return {"success": True, "data": {"wrong_types": wrong_types, "weak_techniques": weak}}


def learner_clear_games():
    """POST /api/learner/clear-games — 清除该学习者的对局记录（可连带清理遗留 local 记录）"""
    data = request.get_json() or {}
    learner_id = (data.get("learner_id") or "local").strip()[:64] or "local"
    include_local = bool(data.get("include_local", False))
    try:
        count = game_store.clear_learner_games(learner_id, include_local=include_local)
    except Exception:
        logger.exception("清除对局记录失败 learner=%s", learner_id)
        return {"success": False, "error": "清除失败"}, 500
    return {"success": True, "data": {"deleted": count}}


def learner_clear_all():
    """POST /api/learner/clear-all — 清空个人全部记录（对局+前后测+AI报告+API Key）"""
    data = request.get_json() or {}
    learner_id = (data.get("learner_id") or "local").strip()[:64] or "local"
    include_local = bool(data.get("include_local", False))
    try:
        counts = game_store.clear_learner_all(learner_id, include_local=include_local)
    except Exception:
        logger.exception("清除个人数据失败 learner=%s", learner_id)
        return {"success": False, "error": "清除失败"}, 500

    api_key_cleared = False
    if data.get("clear_api_key", True):
        try:
            from utils import llm_client
            from utils.config import persist_env_value
            llm_client.clear_api_key()
            persist_env_value("DEEPSEEK_API_KEY", "")
            api_key_cleared = True
        except Exception:
            logger.exception("清空 API Key 失败（其余数据已清除）")

    logger.info("个人数据已清空 learner=%s counts=%s api_key_cleared=%s",
                learner_id, counts, api_key_cleared)
    return {"success": True, "data": {**counts, "api_key_cleared": api_key_cleared}}


# ---- AI 整体分析报告 ----

def _build_learner_summary(learner_id: str) -> str:
    """把学习者数据组装为给 LLM 的摘要文本"""
    games = game_store.get_learner_games(learner_id)[-10:]
    pre = game_store.get_quiz(learner_id, "pre")
    post = game_store.get_quiz(learner_id, "post")

    lines = [f"学习者 {learner_id} 的训练数据：", ""]
    if not games:
        lines.append("（暂无已完成对局）")
    else:
        for i, g in enumerate(games, 1):
            ds = g.get("dimension_scores") or {}
            dims = "、".join(
                f"{k} {ds.get(k, 0)}" for k in
                ("judgment", "investigation", "vigilance", "details", "efficiency"))
            lines.append(
                f"第{i}局「{g['scenario_name']}」评分 {g['score']}（{g['grade']}），"
                f"判断{'正确' if g.get('correct') else '错误'}，五维：{dims}。"
                + (f"改进建议：{'；'.join(g.get('improvement_areas') or [])}"
                   if g.get('improvement_areas') else ""))
    lines.append("")
    if pre:
        lines.append(f"前测：{pre['score']}/{pre['total']}")
    if post:
        lines.append(f"后测：{post['score']}/{post['total']}")
    if pre and post and pre["total"]:
        imp = round((post["score"] - pre["score"]) / pre["total"] * 100, 1)
        lines.append(f"前后测提升：{imp}%")
    return "\n".join(lines)


def learner_report_get():
    """GET /api/learner/report — 读取已有 AI 整体分析报告"""
    learner_id = _learner_id_from_request()
    report = game_store.get_learner_report(learner_id)
    return {"success": True, "data": {"report": report}}


def learner_report_generate():
    """POST /api/learner/report — 基于全部学习数据生成 AI 总结报告（覆盖旧报告）"""
    data = request.get_json() or {}
    learner_id = (data.get("learner_id") or "local").strip()[:64] or "local"

    summary = _build_learner_summary(learner_id)
    from utils.llm_client import get_llm_client
    llm = get_llm_client()
    prompt = f"""你是一位反诈教育导师。请根据学生的学习数据生成一份【整体学习总结与建议报告】。

{summary}

要求：
1. 用纯文本输出，不要使用任何 Markdown 标记（#、*、- 等符号）
2. 结构：整体表现概述 → 优势 → 薄弱环节（结合具体场景与改进建议）→ 前后测对比结论 → 下一步训练建议（3 条以内，具体可操作）
3. 语气鼓励、客观，面向大学生读者
4. 如果数据太少（不足 2 局），先说明数据不足，再给通用的反诈训练起步建议
5. 控制在 400 字以内"""
    report = llm.chat([{"role": "user", "content": prompt}], temperature=0.5)

    game_store.save_learner_report(learner_id, report)
    return {"success": True, "data": {"report": report}}


# ================================================================
# 前后测（quiz）
# ================================================================

def quiz_get():
    """GET /api/quiz?type=pre|post&learner_id=x — 随机抽题（不含答案）+ 状态"""
    quiz_type = request.args.get("type", "pre")
    if quiz_type not in ("pre", "post"):
        return {"success": False, "error": "type 必须是 pre 或 post"}, 400
    learner_id = _learner_id_from_request()

    import random as _random
    from data.quiz import get_quiz_questions, build_quiz_payload
    rng = _random.Random()
    questions = get_quiz_questions(quiz_type, rng=rng)

    status = game_store.get_quiz(learner_id, quiz_type)
    return {"success": True, "data": {
        "type": quiz_type,
        "questions": build_quiz_payload(questions),
        "status": {
            "done": status is not None,
            "score": status["score"] if status else None,
            "total": status["total"] if status else None,
        },
    }}


def quiz_submit():
    """POST /api/quiz/submit — 提交答案，评分 + 解析 + 覆盖入库"""
    data = request.get_json() or {}
    learner_id = (data.get("learner_id") or "local").strip()[:64] or "local"
    quiz_type = data.get("type", "pre")
    answers = data.get("answers") or {}
    if quiz_type not in ("pre", "post"):
        return {"success": False, "error": "type 必须是 pre 或 post"}, 400
    if not isinstance(answers, dict):
        return {"success": False, "error": "answers 格式错误"}, 400

    import random as _random
    from data.quiz import get_quiz_questions
    rng = _random.Random()
    questions = get_quiz_questions(quiz_type, rng=rng)
    by_id = {q.id: q for q in questions}

    score = 0
    details = []
    for q in questions:
        user_ans = answers.get(q.id)
        correct = user_ans is not None and int(user_ans) == q.answer
        if correct:
            score += 1
        details.append({
            "id": q.id,
            "question": q.question,
            "options": q.options,
            "user_answer": user_ans,
            "correct": correct,
            "answer": q.answer,
            "explain": q.explain,
        })

    game_store.save_quiz(learner_id, quiz_type, score, len(questions), answers)
    return {"success": True, "data": {
        "score": score,
        "total": len(questions),
        "details": details,
        "type": quiz_type,
    }}


# ================================================================
# SSE 流式端点
# ================================================================

def round_stream():
    """POST /api/game/round-stream — SSE 流式一轮交互"""
    data = request.get_json() or {}
    game_id = data.get("game_id", "")

    engine = _get_engine(game_id)

    def generate():
        # 1. 诈骗方行动（容错：失败则发错误事件，不中断连接）
        if engine.scenario.is_fraud:
            try:
                result = engine.start_interaction()
            except Exception:
                logger.exception("诈骗方行动失败 game=%s", game_id)
                yield sse_event("error", {"message": "诈骗方暂时无法回复，请稍候重试"})
                return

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
            # 合法场景：与诈骗场景走同一入口，保证阶段流转一致
            try:
                engine.start_interaction()
            except Exception:
                logger.exception("合法场景开轮失败 game=%s", game_id)
            # 辅导员等官方机构的开场通知（如奖学金确认提醒）
            try:
                notice = engine.scenario.ground_truth.official_statement
                sender = engine.official.institution if engine.official else "官方机构"
                logger.info("合法场景发送官方通知 sender=%s", sender)
                yield sse_event("official_notice", {
                    "sender": sender,
                    "content": notice,
                })
            except Exception:
                logger.exception("合法场景开场通知失败 game=%s", game_id)
            yield sse_event("awaiting_student", {
                "round": engine.controller.current_round,
                "available_actions": engine.controller.get_available_actions(),
                "hint": "你收到了一份通知，请核实其真实性",
                "legit_notice_v2": True,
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
        try:
            result = engine.handle_student_action(action_type, content, **params)
        except Exception:
            logger.exception("学生行动处理失败 game=%s", game_id)
            yield sse_event("error", {"message": "行动处理失败，请重试"})
            return
        yield sse_event("student_action_result", result)

        # 说明：督导分析已改为结束时统一进行，这里不再每轮生成

        # 环境事件
        try:
            event = engine.check_environment_event()
            if event:
                yield sse_event("environment_event", event)
        except Exception:
            logger.exception("环境事件检查失败 game=%s", game_id)

        # 存档：同步对话轮次
        try:
            game_store.sync_turns(game_id, engine.controller.dialogue_history)
        except Exception:
            logger.exception("同步轮次存档失败 game=%s", game_id)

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
