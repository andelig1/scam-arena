"""ScamArena（多智能体校园防诈骗）— Flask Web 服务入口"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from api.game_api import (
    _games, init_game, get_state, get_contacts,
    student_action, player_judge, get_report,
    round_stream, round_continue,
    group_chat, history_list, history_detail, trajectory,
    abandon_game, get_api_key, set_api_key,
    learner_profile, learner_curve, learner_radar, learner_weaknesses,
    learner_clear_games, learner_report_get, learner_report_generate,
    learner_clear_all,
    quiz_get, quiz_submit,
)
from data.scenarios import get_scenario_list
from storage import game_store
from utils.config import ROOT_DIR

# ---- 日志配置 ----
(ROOT_DIR / "logs").mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(ROOT_DIR / "logs" / "server.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("server")

app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)

# 启动时初始化存档库并清理过期数据
try:
    game_store.init_db()
    game_store.cleanup(ttl_days=30)
    logger.info("存档库就绪：%s", game_store.DB_PATH)
except Exception:
    logger.exception("存档库初始化失败（不影响游戏运行）")


# ================================================================
# 前端页面
# ================================================================

@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


@app.route("/<path:path>")
def static_files(path):
    resp = send_from_directory("frontend", path)
    # 静态资源（图片/JS/CSS）浏览器缓存 1 小时；index.html 不缓存
    if not path.startswith("index.html"):
        resp.headers.set("Cache-Control", "public, max-age=3600")
    return resp


# ================================================================
# REST API
# ================================================================

@app.route("/api/test")
def test():
    return jsonify({"status": "ok", "message": "ScamArena 多智能体校园防诈骗 API"})


@app.route("/api/scenarios")
def list_scenarios():
    return jsonify({"success": True, "data": get_scenario_list()})


@app.route("/api/game/init", methods=["POST"])
def api_init():
    try:
        result = init_game()
        return jsonify(result)
    except Exception as e:
        logger.exception("初始化对局失败")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/state/<game_id>")
def api_state(game_id):
    try:
        return jsonify(get_state(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 404


@app.route("/api/game/contacts/<game_id>")
def api_contacts(game_id):
    try:
        return jsonify(get_contacts(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 404


@app.route("/api/game/round-stream", methods=["POST"])
def api_round_stream():
    """SSE 流式一轮交互（诈骗方行动 → 等待学生）"""
    try:
        return round_stream()
    except Exception as e:
        logger.exception("round-stream 失败")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/round-continue/<game_id>", methods=["POST"])
def api_round_continue(game_id):
    """SSE 流式继续（学生回复 → 督导分析 → 事件）"""
    try:
        return round_continue(game_id)
    except Exception as e:
        logger.exception("round-continue 失败")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/student-action", methods=["POST"])
def api_student_action():
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    try:
        return jsonify(student_action(game_id))
    except Exception as e:
        logger.exception("student-action 失败 game=%s", game_id)
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/group-chat", methods=["POST"])
def api_group_chat():
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    try:
        return jsonify(group_chat(game_id))
    except Exception as e:
        logger.exception("group-chat 失败 game=%s", game_id)
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/abandon", methods=["POST"])
def api_abandon():
    """放弃未完成对局（返回主页时调用，不保存存档）"""
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    if not game_id:
        return jsonify({"success": False, "error": "缺少 game_id"}), 400
    try:
        return jsonify(abandon_game(game_id))
    except Exception as e:
        logger.exception("abandon 失败 game=%s", game_id)
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/config/api-key", methods=["GET"])
def api_get_api_key():
    try:
        return jsonify(get_api_key())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/config/api-key", methods=["POST"])
def api_set_api_key():
    try:
        return jsonify(set_api_key())
    except Exception as e:
        logger.exception("设置 API Key 失败")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/judgment", methods=["POST"])
def api_judge():
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    try:
        return jsonify(player_judge(game_id))
    except Exception as e:
        logger.exception("judgment 失败 game=%s", game_id)
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/report/<game_id>")
def api_report(game_id):
    try:
        return jsonify(get_report(game_id))
    except Exception as e:
        logger.exception("report 失败 game=%s", game_id)
        return jsonify({"success": False, "error": str(e)}), 404


# ================================================================
# 历史对局（存档查看）
# ================================================================

@app.route("/api/game/history")
def api_history_list():
    try:
        return jsonify(history_list())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/game/history/<game_id>")
def api_history_detail(game_id):
    try:
        return jsonify(history_detail(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/game/trajectory/<game_id>")
def api_trajectory(game_id):
    """Agent ReAct 推理日志（历史对局详情弹窗入口）"""
    try:
        return jsonify(trajectory(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ================================================================
# 学习档案 / 前后测
# ================================================================

@app.route("/api/learner/profile")
def api_learner_profile():
    return jsonify(learner_profile())


@app.route("/api/learner/curve")
def api_learner_curve():
    return jsonify(learner_curve())


@app.route("/api/learner/radar")
def api_learner_radar():
    return jsonify(learner_radar())


@app.route("/api/learner/weaknesses")
def api_learner_weaknesses():
    return jsonify(learner_weaknesses())


@app.route("/api/learner/clear-games", methods=["POST"])
def api_learner_clear_games():
    try:
        return jsonify(learner_clear_games())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/learner/clear-all", methods=["POST"])
def api_learner_clear_all():
    """清空个人全部记录（对局+前后测+AI报告+API Key）"""
    try:
        return jsonify(learner_clear_all())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/learner/report")
def api_learner_report_get():
    return jsonify(learner_report_get())


@app.route("/api/learner/report", methods=["POST"])
def api_learner_report_generate():
    try:
        return jsonify(learner_report_generate())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/quiz")
def api_quiz_get():
    return jsonify(quiz_get())


@app.route("/api/quiz/submit", methods=["POST"])
def api_quiz_submit():
    try:
        return jsonify(quiz_submit())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


# ================================================================
# 启动
# ================================================================

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    print("=" * 50)
    print("  ScamArena 多智能体校园防诈骗 Web 服务")
    print(f"  http://localhost:{port}  (debug={debug})")
    print("=" * 50)
    app.run(host="0.0.0.0", port=port, debug=debug)
