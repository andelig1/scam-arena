"""SQLite 存档模块 — 对局记录持久化

保存每局游戏的完整数据（场景信息、每轮对话/督导分析、评分明细、复盘报告），
供"历史对局查看"使用：查看 agent 对玩家历史行为的分析和评分。
"""
import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "games.db"

# 写串行化锁（单玩家环境下防止 dev server 多线程偶发竞态）
_write_lock = threading.Lock()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    game_id      TEXT PRIMARY KEY,
    learner_id   TEXT DEFAULT 'local',
    scenario_id  TEXT NOT NULL,
    scenario_name TEXT NOT NULL,
    is_fraud     INTEGER NOT NULL,
    difficulty   INTEGER NOT NULL,
    created_at   REAL NOT NULL,
    finished_at  REAL,
    phase        TEXT NOT NULL,
    score        REAL,
    grade        TEXT,
    correct      INTEGER,
    student_choice TEXT,
    score_detail TEXT,          -- 评分明细 JSON
    dimension_scores TEXT,      -- 五维得分 JSON（学习档案雷达图）
    techniques_identified TEXT, -- 识别到的手法摘要 JSON
    improvement_areas TEXT,     -- 改进建议 JSON
    report       TEXT,
    confession   TEXT,
    debrief      TEXT
);

CREATE TABLE IF NOT EXISTS turns (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id            TEXT NOT NULL,
    round              INTEGER NOT NULL,
    fraudster_role     TEXT,
    fraudster_message  TEXT,
    student_actions    TEXT,   -- JSON 数组
    supervisor_analysis TEXT,
    environment_event  TEXT
);

CREATE TABLE IF NOT EXISTS quizzes (
    learner_id   TEXT NOT NULL,
    type         TEXT NOT NULL,          -- 'pre' / 'post'
    score        INTEGER NOT NULL,
    total        INTEGER NOT NULL,
    answers      TEXT NOT NULL,          -- 作答 JSON
    created_at   REAL NOT NULL,
    PRIMARY KEY (learner_id, type)
);

CREATE TABLE IF NOT EXISTS learner_reports (
    learner_id   TEXT PRIMARY KEY,
    report       TEXT NOT NULL,          -- AI 整体分析报告（新报告覆盖旧报告）
    created_at   REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_turns_game ON turns(game_id);
CREATE INDEX IF NOT EXISTS idx_games_created ON games(created_at);
"""


def _migrate(conn: sqlite3.Connection):
    """幂等迁移：为旧库补充新增列"""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(games)")}
    if "learner_id" not in cols:
        conn.execute("ALTER TABLE games ADD COLUMN learner_id TEXT DEFAULT 'local'")
    if "dimension_scores" not in cols:
        conn.execute("ALTER TABLE games ADD COLUMN dimension_scores TEXT")
    if "techniques_identified" not in cols:
        conn.execute("ALTER TABLE games ADD COLUMN techniques_identified TEXT")


def _connect() -> sqlite3.Connection:
    """获取数据库连接（每次调用独立连接，线程安全）"""
    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def _db():
    """带自动提交与关闭的数据库连接上下文"""
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """初始化数据库表结构（幂等，兼容旧库迁移）"""
    with _db() as conn:
        conn.executescript(_SCHEMA)
        _migrate(conn)
        # learner 索引依赖迁移后的列，必须在此之后创建
        conn.execute("CREATE INDEX IF NOT EXISTS idx_games_learner ON games(learner_id)")


def create_game(game_id: str, scenario_id: str, scenario_name: str,
                is_fraud: bool, difficulty: int, learner_id: str = "local"):
    """创建对局记录"""
    with _write_lock, _db() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO games
               (game_id, learner_id, scenario_id, scenario_name, is_fraud,
                difficulty, created_at, phase)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (game_id, learner_id, scenario_id, scenario_name, int(is_fraud),
             difficulty, time.time(), "playing"),
        )


def sync_turns(game_id: str, dialogue_history: list):
    """同步对话轮次记录（只插入新增的轮次）

    写锁内完成 COUNT + INSERT（原子化），避免多线程下重复插入。
    """
    with _write_lock, _db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM turns WHERE game_id = ?", (game_id,)
        ).fetchone()
        saved = row["n"] if row else 0
        new_turns = dialogue_history[saved:]
        for t in new_turns:
            conn.execute(
                """INSERT INTO turns
                   (game_id, round, fraudster_role, fraudster_message,
                    student_actions, supervisor_analysis, environment_event)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (game_id, t.get("round", 0), t.get("fraudster_role", ""),
                 t.get("fraudster_message", ""),
                 json.dumps(t.get("student_actions", []), ensure_ascii=False),
                 t.get("supervisor_analysis", ""),
                 json.dumps(t.get("environment_event", None), ensure_ascii=False)),
            )


def finish_game(game_id: str, phase: str, score=None, grade=None, correct=None,
                student_choice=None, score_detail=None, improvement_areas=None,
                report=None, confession=None, debrief=None,
                dimension_scores=None, techniques_identified=None):
    """对局结束，写入评分与复盘"""
    with _write_lock, _db() as conn:
        conn.execute(
            """UPDATE games SET
               phase = ?, finished_at = ?, score = ?, grade = ?, correct = ?,
               student_choice = ?, score_detail = ?, improvement_areas = ?,
               dimension_scores = ?, techniques_identified = ?,
               report = ?, confession = ?, debrief = ?
               WHERE game_id = ?""",
            (phase, time.time(), score, grade, correct, student_choice,
             json.dumps(score_detail, ensure_ascii=False) if score_detail else None,
             json.dumps(improvement_areas, ensure_ascii=False) if improvement_areas else None,
             json.dumps(dimension_scores, ensure_ascii=False) if dimension_scores else None,
             json.dumps(techniques_identified, ensure_ascii=False) if techniques_identified else None,
             report, confession, debrief, game_id),
        )


def list_games(limit: int = 50, finished_only: bool = False,
               learner_id: str = None) -> list[dict]:
    """获取最近对局列表

    Args:
        limit: 返回条数上限
        finished_only: 只返回已完成（phase=finished）的对局
        learner_id: 按学习者过滤（None=不过滤）
    """
    sql = ("SELECT game_id, learner_id, scenario_id, scenario_name, is_fraud,"
           " difficulty, created_at, finished_at, phase, score, grade, correct"
           " FROM games")
    where = []
    if finished_only:
        where.append("phase = 'finished'")
    if learner_id is not None:
        where.append("learner_id = ?")
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params = ([learner_id] if learner_id is not None else []) + [limit]
    with _db() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def delete_game(game_id: str):
    """删除对局及其全部轮次（放弃未完成局时调用）"""
    with _write_lock, _db() as conn:
        conn.execute("DELETE FROM turns WHERE game_id = ?", (game_id,))
        conn.execute("DELETE FROM games WHERE game_id = ?", (game_id,))


def get_game(game_id: str) -> dict | None:
    """获取对局详情（含每轮记录）"""
    with _db() as conn:
        game = conn.execute(
            "SELECT * FROM games WHERE game_id = ?", (game_id,)
        ).fetchone()
        if game is None:
            return None
        turns = conn.execute(
            """SELECT round, fraudster_role, fraudster_message, student_actions,
                      supervisor_analysis, environment_event
               FROM turns WHERE game_id = ? ORDER BY round ASC""",
            (game_id,),
        ).fetchall()
        result = dict(game)
        result["is_fraud"] = bool(game["is_fraud"])
        result["correct"] = bool(game["correct"]) if game["correct"] is not None else None
        result["score_detail"] = json.loads(result["score_detail"]) if result.get("score_detail") else None
        result["dimension_scores"] = json.loads(result["dimension_scores"]) if result.get("dimension_scores") else None
        result["techniques_identified"] = json.loads(result["techniques_identified"]) if result.get("techniques_identified") else None
        result["improvement_areas"] = json.loads(result["improvement_areas"]) if result.get("improvement_areas") else None
        result["turns"] = []
        for t in turns:
            turn = dict(t)
            try:
                turn["student_actions"] = json.loads(turn["student_actions"] or "[]")
            except (json.JSONDecodeError, TypeError):
                turn["student_actions"] = []
            result["turns"].append(turn)
        return result


def cleanup(ttl_days: int = 30):
    """清理超过 TTL 的旧对局（幂等）"""
    cutoff = time.time() - ttl_days * 86400
    with _db() as conn:
        conn.execute("DELETE FROM turns WHERE game_id IN "
                     "(SELECT game_id FROM games WHERE created_at < ?)", (cutoff,))
        conn.execute("DELETE FROM games WHERE created_at < ?", (cutoff,))


def reset_db():
    """清空所有对局（调试用）"""
    with _db() as conn:
        conn.execute("DELETE FROM turns")
        conn.execute("DELETE FROM games")
        conn.execute("DELETE FROM quizzes")


# ================================================================
# 前后测（quizzes）
# ================================================================

def save_quiz(learner_id: str, quiz_type: str, score: int, total: int,
              answers: dict):
    """保存测试结果；同一 learner+type 直接覆盖（重测规则）"""
    with _write_lock, _db() as conn:
        conn.execute(
            """INSERT INTO quizzes (learner_id, type, score, total, answers, created_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(learner_id, type) DO UPDATE SET
                 score = excluded.score,
                 total = excluded.total,
                 answers = excluded.answers,
                 created_at = excluded.created_at""",
            (learner_id, quiz_type, score, total,
             json.dumps(answers, ensure_ascii=False), time.time()),
        )


def get_quiz(learner_id: str, quiz_type: str) -> dict | None:
    """读取测试结果（无记录返回 None）"""
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM quizzes WHERE learner_id = ? AND type = ?",
            (learner_id, quiz_type),
        ).fetchone()
        if row is None:
            return None
        r = dict(row)
        r["answers"] = json.loads(r["answers"]) if r.get("answers") else {}
        return r


def get_learner_games(learner_id: str, limit: int = 100) -> list[dict]:
    """某学习者的全部已完成对局（学习档案数据源）"""
    with _db() as conn:
        rows = conn.execute(
            """SELECT game_id, scenario_id, scenario_name, is_fraud, difficulty,
                      created_at, score, grade, correct, student_choice,
                      dimension_scores, techniques_identified, improvement_areas
               FROM games
               WHERE learner_id = ? AND phase = 'finished'
               ORDER BY created_at ASC LIMIT ?""",
            (learner_id, limit),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["is_fraud"] = bool(r["is_fraud"])
            item["correct"] = bool(r["correct"]) if r["correct"] is not None else None
            item["dimension_scores"] = json.loads(item["dimension_scores"]) if item.get("dimension_scores") else None
            item["techniques_identified"] = json.loads(item["techniques_identified"]) if item.get("techniques_identified") else None
            item["improvement_areas"] = json.loads(item["improvement_areas"]) if item.get("improvement_areas") else None
            result.append(item)
        return result


def clear_learner_games(learner_id: str, include_local: bool = False) -> int:
    """清除某学习者的全部对局记录（games + turns），返回删除局数

    include_local=True 时连带清理 learner 功能上线前遗留的 'local' 记录
    （单机演示语义：避免"历史可见但清不掉"的孤儿数据）。
    """
    with _write_lock, _db() as conn:
        if include_local and learner_id != "local":
            targets = (learner_id, "local")
            placeholders = "?, ?"
        else:
            targets = (learner_id,)
            placeholders = "?"
        row = conn.execute(
            f"SELECT COUNT(*) AS n FROM games WHERE learner_id IN ({placeholders})",
            targets,
        ).fetchone()
        count = row["n"] if row else 0
        conn.execute(
            f"DELETE FROM turns WHERE game_id IN "
            f"(SELECT game_id FROM games WHERE learner_id IN ({placeholders}))",
            targets,
        )
        conn.execute(
            f"DELETE FROM games WHERE learner_id IN ({placeholders})", targets)
        return count


def clear_learner_all(learner_id: str, include_local: bool = False) -> dict:
    """清空学习者的全部个人数据：对局 + 前后测 + AI 报告，返回删除计数

    include_local=True 时连带清理遗留的 'local' 对局记录。
    """
    with _write_lock, _db() as conn:
        if include_local and learner_id != "local":
            targets = (learner_id, "local")
            placeholders = "?, ?"
        else:
            targets = (learner_id,)
            placeholders = "?"

        counts = {}
        row = conn.execute(
            f"SELECT COUNT(*) AS n FROM games WHERE learner_id IN ({placeholders})",
            targets,
        ).fetchone()
        counts["games"] = row["n"] if row else 0
        conn.execute(
            f"DELETE FROM turns WHERE game_id IN "
            f"(SELECT game_id FROM games WHERE learner_id IN ({placeholders}))",
            targets,
        )
        conn.execute(
            f"DELETE FROM games WHERE learner_id IN ({placeholders})", targets)

        row = conn.execute(
            "SELECT COUNT(*) AS n FROM quizzes WHERE learner_id = ?", (learner_id,)
        ).fetchone()
        counts["quizzes"] = row["n"] if row else 0
        conn.execute("DELETE FROM quizzes WHERE learner_id = ?", (learner_id,))

        row = conn.execute(
            "SELECT COUNT(*) AS n FROM learner_reports WHERE learner_id = ?", (learner_id,)
        ).fetchone()
        counts["reports"] = row["n"] if row else 0
        conn.execute("DELETE FROM learner_reports WHERE learner_id = ?", (learner_id,))
        return counts


# ================================================================
# AI 整体分析报告（learner_reports，覆盖式）
# ================================================================

def save_learner_report(learner_id: str, report: str) -> None:
    """保存 AI 整体分析报告（同 learner 直接覆盖）"""
    with _write_lock, _db() as conn:
        conn.execute(
            """INSERT INTO learner_reports (learner_id, report, created_at)
               VALUES (?, ?, ?)
               ON CONFLICT(learner_id) DO UPDATE SET
                 report = excluded.report,
                 created_at = excluded.created_at""",
            (learner_id, report, time.time()),
        )


def get_learner_report(learner_id: str) -> dict | None:
    """读取 AI 整体分析报告（无记录返回 None）"""
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM learner_reports WHERE learner_id = ?", (learner_id,)
        ).fetchone()
        return dict(row) if row else None


init_db()
