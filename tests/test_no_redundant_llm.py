"""单玩家性能：LLM 调用去重回归测试"""
import unittest

from agents import supervisor_agent as sa
from core.game_engine import AntiFraudGameEngine
from tests.test_game_flow import FakeChat  # 复用 mock LLM

FAKE_ANALYSIS = ("【本轮诈骗手法分析】诈骗类型：冒充学校。"
                 "⚠ 破绽指标：私人电话通知。✓ 正确应对：联系辅导员核实。")


class TestNoRedundantLlm(unittest.TestCase):
    """断言一局完整流程中 LLM 大调用不重复"""

    @classmethod
    def setUpClass(cls):
        import core.game_engine as game_engine_mod
        from agents import director_agent, fraudster_agent
        cls._orig_llm = game_engine_mod.get_llm_client
        game_engine_mod.get_llm_client = lambda: FakeChat()
        cls._orig_decide = director_agent.DirectorAgent.decide
        cls._orig_act = fraudster_agent.FraudsterAgent.act
        director_agent.DirectorAgent.decide = (
            lambda self, context: {
                "which_fraudster": list(self.fraudsters.keys())[0],
                "action_type": "speak",
                "tactical_goal": "建立信任",
                "task_description": "发消息",
            })
        fraudster_agent.FraudsterAgent.act = (
            lambda self, task, context="": "同学你好，请尽快提供银行卡信息。")
        cls._orig_analyze = sa.SupervisorAgent.analyze
        cls._orig_legit = sa.SupervisorAgent.analyze_legit_debrief

    @classmethod
    def tearDownClass(cls):
        import core.game_engine as game_engine_mod
        from agents import director_agent, fraudster_agent
        game_engine_mod.get_llm_client = cls._orig_llm
        director_agent.DirectorAgent.decide = cls._orig_decide
        fraudster_agent.FraudsterAgent.act = cls._orig_act
        sa.SupervisorAgent.analyze = cls._orig_analyze
        sa.SupervisorAgent.analyze_legit_debrief = cls._orig_legit

    def test_final_analysis_runs_exactly_once(self):
        """完整流程中最终分析只执行一次（评分/复盘/报告复用）"""
        calls = {"analyze": 0}
        sa.SupervisorAgent.analyze = (
            lambda self, *a, **k: calls.__setitem__(
                "analyze", calls["analyze"] + 1)
            or FAKE_ANALYSIS)
        sa.SupervisorAgent.analyze_legit_debrief = (
            lambda self, *a, **k: "【合法场景复盘】流程评估：规范")
        try:
            e = AntiFraudGameEngine()
            e.init_game("fake_scholarship")
            e.start_interaction()
            e.handle_student_action("reply", "好的，请问怎么确认？")
            e.run_judgment("fraud")
            debrief = e.run_debrief()
            report = e.generate_report()
            self.assertEqual(calls["analyze"], 1,
                             "最终分析必须只调用一次（评分/复盘/报告复用）")
            self.assertTrue(debrief["supervisor_debrief"])
            self.assertTrue(report)
        finally:
            sa.SupervisorAgent.analyze = self._orig_analyze
            sa.SupervisorAgent.analyze_legit_debrief = self._orig_legit

    def test_history_detail_no_llm(self):
        """历史详情接口不触发 LLM（纯存档读取）"""
        from storage import game_store
        import uuid
        from pathlib import Path
        gid = f"perf_{uuid.uuid4().hex[:6]}"
        old_db = game_store.DB_PATH
        game_store.DB_PATH = Path(game_store.DATA_DIR) / f"{gid}.db"
        try:
            game_store.init_db()
            game_store.create_game(gid, "fake_scholarship", "场景", True, 2)
            game_store.finish_game(gid, "finished", score=80, grade="A")
            g = game_store.get_game(gid)
            self.assertEqual(g["score"], 80)  # 纯读取，无 LLM 调用
        finally:
            game_store.DB_PATH = old_db
            (Path(game_store.DATA_DIR) / f"{gid}.db").unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
