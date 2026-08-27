"""ScamArena（多智能体校园防诈骗）— Flask Web 服务入口"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from api.game_api import (
    _games, init_game, get_state, get_contacts,
    student_action, player_judge, get_report,
    round_stream, round_continue,
)
from data.scenarios import get_scenario_list

app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)


# ================================================================
# 前端页面
# ================================================================

@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


@app.route("/<path:path>")
def static_files(path):
    return send_from_directory("frontend", path)


# ================================================================
# REST API
# ================================================================

@app.route("/api/test")
def test():
    return jsonify({"status": "ok", "message": "多智能体校园防诈骗 API"})


@app.route("/api/scenarios")
def list_scenarios():
    return jsonify({"success": True, "data": get_scenario_list()})


@app.route("/api/game/init", methods=["POST"])
def api_init():
    try:
        result = init_game()
        return jsonify(result)
    except Exception as e:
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
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/round-continue/<game_id>", methods=["POST"])
def api_round_continue(game_id):
    """SSE 流式继续（学生回复 → 督导分析 → 事件）"""
    try:
        return round_continue(game_id)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/student-action", methods=["POST"])
def api_student_action():
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    try:
        return jsonify(student_action(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/judgment", methods=["POST"])
def api_judge():
    data = request.get_json() or {}
    game_id = data.get("game_id", "")
    try:
        return jsonify(player_judge(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/game/report/<game_id>")
def api_report(game_id):
    try:
        return jsonify(get_report(game_id))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 404


# ================================================================
# 启动
# ================================================================

if __name__ == "__main__":
    print("=" * 50)
    print("  ScamArena 多智能体校园防诈骗 Web 服务")
    print("  http://localhost:8080")
    print("=" * 50)
    app.run(host="0.0.0.0", port=8080, debug=True)
