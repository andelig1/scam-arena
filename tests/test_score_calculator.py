"""评分计算器测试"""
import unittest

from core.score_calculator import ScoreCalculator


class TestScoreCalculator(unittest.TestCase):
    """覆盖：最终判断权重、独立核实判定、误判惩罚、等级划分"""

    def test_correct_fraud_judgment(self):
        s = ScoreCalculator.calculate(
            is_fraud=True, student_judgment="fraud",
            student_dialogue_text="", investigation_actions=[],
            rounds_used=1, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertEqual(s.judgment, "correct_fraud")
        self.assertGreaterEqual(s.overall_score, 40)  # 判断分 40% 全得

    def test_false_negative_heavily_penalized(self):
        s = ScoreCalculator.calculate(
            is_fraud=True, student_judgment="legit",
            student_dialogue_text="", investigation_actions=[],
            rounds_used=1, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertEqual(s.judgment, "false_negative")
        self.assertLess(s.overall_score, 40)

    def test_false_positive_penalty(self):
        s = ScoreCalculator.calculate(
            is_fraud=False, student_judgment="fraud",
            student_dialogue_text="", investigation_actions=[],
            rounds_used=1, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertEqual(s.judgment, "false_positive")

    def test_independent_verification_boosts_investigation_score(self):
        """独立核实是调查分的决定性加分项"""
        with_verify = ScoreCalculator.calculate(
            is_fraud=True, student_judgment="fraud",
            student_dialogue_text="", investigation_actions=[{"type": "call"}],
            rounds_used=3, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=True,
        )
        without_verify = ScoreCalculator.calculate(
            is_fraud=True, student_judgment="fraud",
            student_dialogue_text="", investigation_actions=[{"type": "call"}],
            rounds_used=3, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertGreater(with_verify.investigation_quality,
                           without_verify.investigation_quality)

    def test_legit_over_questioning_penalized(self):
        """合法场景过度质疑要扣分（5 种质疑关键词触发提醒）"""
        s = ScoreCalculator.calculate(
            is_fraud=False, student_judgment="legit",
            student_dialogue_text="诈骗 假冒 官网 我查一下 先确认",
            investigation_actions=[], rounds_used=1, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertIn("信任度", "".join(s.improvement_areas))

    def test_grade_boundaries(self):
        cases = [
            (95, "S"), (90, "S"), (89, "A"), (75, "A"), (74, "B"),
            (60, "B"), (59, "C"), (40, "C"), (39, "D"),
        ]
        for score, grade in cases:
            self.assertEqual(ScoreCalculator._grade(score), grade)

    def test_improvement_hints(self):
        s = ScoreCalculator.calculate(
            is_fraud=True, student_judgment="legit",
            student_dialogue_text="", investigation_actions=[],
            rounds_used=1, max_rounds=5,
            supervisor_techniques=[], used_independent_verification=False,
        )
        self.assertTrue(any("判断" in a for a in s.improvement_areas))
        self.assertTrue(any("核实" in a for a in s.improvement_areas))


if __name__ == "__main__":
    unittest.main()
