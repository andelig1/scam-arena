"""前后测与学习档案测试"""
import json
import unittest
import uuid
from pathlib import Path

from storage import game_store


class TestQuizStore(unittest.TestCase):

    def setUp(self):
        self._tmp_name = f"test_{uuid.uuid4().hex[:8]}.db"
        game_store.DB_PATH = Path(game_store.DATA_DIR) / self._tmp_name
        game_store.init_db()

    def tearDown(self):
        try:
            game_store.DB_PATH.unlink(missing_ok=True)
        except OSError:
            pass

    def test_save_and_get_quiz(self):
        game_store.save_quiz("l1", "pre", 6, 8, {"q1": 1})
        q = game_store.get_quiz("l1", "pre")
        self.assertEqual(q["score"], 6)
        self.assertEqual(q["total"], 8)
        self.assertEqual(q["answers"], {"q1": 1})

    def test_retake_overwrites(self):
        """重测直接覆盖旧结果（不保留历史）"""
        game_store.save_quiz("l1", "pre", 3, 8, {"q1": 0})
        game_store.save_quiz("l1", "pre", 7, 8, {"q1": 2})
        q = game_store.get_quiz("l1", "pre")
        self.assertEqual(q["score"], 7)
        # 全表只有一条 pre 记录
        with game_store._db() as conn:
            n = conn.execute(
                "SELECT COUNT(*) AS n FROM quizzes WHERE learner_id='l1' AND type='pre'"
            ).fetchone()["n"]
        self.assertEqual(n, 1)

    def test_missing_quiz(self):
        self.assertIsNone(game_store.get_quiz("nobody", "pre"))

    def test_learner_games_filter(self):
        game_store.create_game("g1", "a", "场景A", True, 2, learner_id="l1")
        game_store.finish_game("g1", "finished", score=80, grade="A",
                               dimension_scores={"judgment": 90, "investigation": 70},
                               techniques_identified=[{"round": 1, "content": "冒充学校"}])
        game_store.create_game("g2", "b", "场景B", True, 3, learner_id="l2")
        game_store.finish_game("g2", "finished", score=60, grade="B")
        games = game_store.get_learner_games("l1")
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0]["score"], 80)
        self.assertEqual(games[0]["dimension_scores"]["judgment"], 90)
        self.assertEqual(games[0]["techniques_identified"][0]["content"], "冒充学校")

    def test_clear_learner_games(self):
        """清除对局记录：只清指定 learner 的局，quizzes 保留"""
        game_store.create_game("g1", "a", "场景A", True, 2, learner_id="l1")
        game_store.create_game("g2", "b", "场景B", True, 3, learner_id="l2")
        game_store.save_quiz("l1", "pre", 5, 8, {})
        deleted = game_store.clear_learner_games("l1")
        self.assertEqual(deleted, 1)
        with game_store._db() as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM games").fetchone()["n"]
        self.assertEqual(n, 1)  # l2 的局仍在
        self.assertIsNotNone(game_store.get_quiz("l1", "pre"))  # 测试成绩保留

    def test_learner_report_overwrite(self):
        """AI 总结报告：新报告覆盖旧报告"""
        game_store.save_learner_report("l1", "第一版报告")
        self.assertEqual(game_store.get_learner_report("l1")["report"], "第一版报告")
        game_store.save_learner_report("l1", "第二版报告（覆盖）")
        rep = game_store.get_learner_report("l1")
        self.assertEqual(rep["report"], "第二版报告（覆盖）")
        with game_store._db() as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM learner_reports WHERE learner_id='l1'").fetchone()["n"]
        self.assertEqual(n, 1)

    def test_clear_learner_all(self):
        """清空个人全部记录：对局 + 前后测 + AI 报告一次清除"""
        game_store.create_game("g1", "a", "场景A", True, 2, learner_id="l1")
        game_store.finish_game("g1", "finished", score=80, grade="A")
        game_store.save_quiz("l1", "pre", 5, 8, {})
        game_store.save_learner_report("l1", "报告")
        counts = game_store.clear_learner_all("l1")
        self.assertEqual(counts["games"], 1)
        self.assertEqual(counts["quizzes"], 1)
        self.assertEqual(counts["reports"], 1)
        self.assertIsNone(game_store.get_quiz("l1", "pre"))
        self.assertIsNone(game_store.get_learner_report("l1"))
        with game_store._db() as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM games").fetchone()["n"]
        self.assertEqual(n, 0)

    def test_clear_with_include_local(self):
        """回归：清空时可连带清理遗留 local 记录（历史可见但删不掉的孤儿数据）"""
        game_store.create_game("l1g", "a", "新记录", True, 2, learner_id="l1")
        game_store.finish_game("l1g", "finished", score=70, grade="B")
        game_store.create_game("old1", "b", "旧记录", True, 2, learner_id="local")
        game_store.finish_game("old1", "finished", score=60, grade="C")
        # 不带 include_local：只清 l1
        game_store.clear_learner_games("l1")
        with game_store._db() as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM games").fetchone()["n"]
        self.assertEqual(n, 1)
        # 带 include_local：local 也一并清
        game_store.create_game("l1g2", "a", "新记录", True, 2, learner_id="l1")
        game_store.finish_game("l1g2", "finished", score=70, grade="B")
        deleted = game_store.clear_learner_games("l1", include_local=True)
        self.assertEqual(deleted, 2)
        with game_store._db() as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM games").fetchone()["n"]
        self.assertEqual(n, 0)

    def test_migration_adds_columns(self):
        """旧库迁移：无 learner_id 列的库 init_db 后自动补列"""
        import sqlite3
        # 构造旧结构库
        with game_store._db() as conn:
            conn.execute("DROP TABLE IF EXISTS games")
            conn.execute("""CREATE TABLE games (
                game_id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL,
                scenario_name TEXT NOT NULL, is_fraud INTEGER NOT NULL,
                difficulty INTEGER NOT NULL, created_at REAL NOT NULL,
                finished_at REAL, phase TEXT NOT NULL, score REAL, grade TEXT,
                correct INTEGER, student_choice TEXT, score_detail TEXT,
                improvement_areas TEXT, report TEXT, confession TEXT, debrief TEXT)""")
            conn.execute("INSERT INTO games (game_id, scenario_id, scenario_name, is_fraud, difficulty, created_at, phase) VALUES ('old1','x','旧局',1,2,1,'finished')")
        game_store.init_db()  # 迁移
        g = game_store.get_game("old1")
        self.assertIsNotNone(g)
        self.assertEqual(g["learner_id"], "local")  # 默认值


class TestQuizQuestions(unittest.TestCase):

    def test_bank_complete(self):
        from data.quiz import QUIZ_BANK
        self.assertGreaterEqual(len(QUIZ_BANK), 10)
        for q in QUIZ_BANK:
            self.assertEqual(len(q.options), 4)
            self.assertGreaterEqual(q.answer, 0)
            self.assertLess(q.answer, 4)
            self.assertTrue(q.explain)
            self.assertTrue(q.technique_id)

    def test_payload_no_answer(self):
        from data.quiz import QUIZ_BANK, build_quiz_payload
        payload = build_quiz_payload(QUIZ_BANK[:3])
        for p in payload:
            self.assertNotIn("answer", p)
            self.assertIn("question", p)


if __name__ == "__main__":
    unittest.main()
