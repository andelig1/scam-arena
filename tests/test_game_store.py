"""SQLite 存档模块测试"""
import unittest
import uuid
from pathlib import Path

from storage import game_store


class TestGameStore(unittest.TestCase):
    """使用项目 data 目录下的临时数据库文件，避免污染真实存档"""

    def setUp(self):
        self._tmp_name = f"test_{uuid.uuid4().hex[:8]}.db"
        game_store.DB_PATH = Path(game_store.DATA_DIR) / self._tmp_name
        game_store.init_db()

    def tearDown(self):
        try:
            game_store.DB_PATH.unlink(missing_ok=True)
        except OSError:
            pass

    def test_create_and_get_game(self):
        game_store.create_game("g1", "fake_scholarship", "假冒奖学金", True, 2)
        g = game_store.get_game("g1")
        self.assertIsNotNone(g)
        self.assertEqual(g["scenario_id"], "fake_scholarship")
        self.assertTrue(g["is_fraud"])
        self.assertEqual(g["phase"], "playing")

    def test_sync_turns_appends_only_new(self):
        game_store.create_game("g2", "fake_scholarship", "场景", True, 2)
        turns = [
            {"round": 1, "fraudster_role": "a", "fraudster_message": "m1",
             "student_actions": [], "supervisor_analysis": "s1"},
            {"round": 2, "fraudster_role": "b", "fraudster_message": "m2",
             "student_actions": [], "supervisor_analysis": "s2"},
        ]
        game_store.sync_turns("g2", turns)
        game_store.sync_turns("g2", turns)  # 重复同步不产生重复记录
        g = game_store.get_game("g2")
        self.assertEqual(len(g["turns"]), 2)
        self.assertEqual(g["turns"][0]["fraudster_message"], "m1")

    def test_finish_game(self):
        game_store.create_game("g3", "fake_police", "公检法", True, 5)
        game_store.finish_game(
            "g3", "finished", score=88, grade="A", correct=True,
            student_choice="fraud",
            score_detail={"judgment": "correct_fraud"},
            improvement_areas=["调查习惯"],
            report="报告内容", confession="自白", debrief="复盘",
        )
        g = game_store.get_game("g3")
        self.assertEqual(g["score"], 88)
        self.assertEqual(g["grade"], "A")
        self.assertTrue(g["correct"])
        self.assertEqual(g["report"], "报告内容")
        self.assertEqual(g["score_detail"]["judgment"], "correct_fraud")

    def test_list_games_ordered_by_created(self):
        game_store.create_game("g4", "a", "场景A", True, 2)
        game_store.create_game("g5", "b", "场景B", False, 3)
        games = game_store.list_games()
        self.assertEqual(len(games), 2)
        self.assertEqual(games[0]["game_id"], "g5")  # 后创建的在前面

    def test_list_games_finished_only(self):
        """历史列表只显示已完成对局（未完成局不保存）"""
        game_store.create_game("g7", "a", "进行中", True, 2)
        game_store.finish_game("g7", "finished", score=80, grade="A")
        game_store.create_game("g8", "b", "未完成", True, 3)
        games = game_store.list_games(finished_only=True)
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0]["game_id"], "g7")
        # 不带过滤时两者都出现
        self.assertEqual(len(game_store.list_games()), 2)

    def test_delete_game(self):
        """放弃对局：删除对局与全部轮次"""
        game_store.create_game("g9", "a", "场景", True, 2)
        game_store.sync_turns("g9", [
            {"round": 1, "fraudster_role": "x", "fraudster_message": "m",
             "student_actions": [], "supervisor_analysis": "s"},
        ])
        game_store.delete_game("g9")
        self.assertIsNone(game_store.get_game("g9"))
        self.assertEqual(len(game_store.list_games()), 0)

    def test_get_missing_game(self):
        self.assertIsNone(game_store.get_game("no_such"))

    def test_cleanup_removes_old_games(self):
        game_store.create_game("g6", "a", "旧场景", True, 2)
        # 把创建时间改到 40 天前
        import time
        from storage.game_store import _db
        with _db() as conn:
            conn.execute("UPDATE games SET created_at = ? WHERE game_id = 'g6'",
                         (time.time() - 40 * 86400,))
        game_store.cleanup(ttl_days=30)
        self.assertIsNone(game_store.get_game("g6"))


if __name__ == "__main__":
    unittest.main()
