"""场景控制器测试（阶段状态机）"""
import unittest

from core.scene_controller import SceneController, GamePhase


class TestSceneController(unittest.TestCase):

    def test_initial_state(self):
        c = SceneController(max_rounds=5)
        self.assertEqual(c.state, GamePhase.WAITING)
        self.assertEqual(c.current_round, 0)

    def test_advance_phase(self):
        c = SceneController()
        c.advance_to(GamePhase.INTRO)
        self.assertEqual(c.state, GamePhase.INTRO)
        c.advance_to(GamePhase.INTERACTION)
        self.assertEqual(c.state, GamePhase.INTERACTION)

    def test_round_progression(self):
        c = SceneController(max_rounds=3)
        c.start_round()
        self.assertEqual(c.current_round, 1)
        c.start_round()
        self.assertEqual(c.current_round, 2)

    def test_should_enter_judgment(self):
        c = SceneController(max_rounds=2)
        c.start_round()
        self.assertFalse(c.should_enter_judgment())
        c.start_round()
        self.assertTrue(c.should_enter_judgment())

    def test_action_limits(self):
        c = SceneController()
        self.assertEqual(c.get_available_actions(), 3)
        for _ in range(3):
            self.assertTrue(c.can_student_act())
            c.record_action()
        self.assertFalse(c.can_student_act())

    def test_pressure_reduces_actions(self):
        c = SceneController()
        c.set_pressure(True, "今天下午5点前")
        self.assertTrue(c.pressure_active)
        self.assertEqual(c.pressure_deadline, "今天下午5点前")
        self.assertEqual(c.get_available_actions(), 2)  # 3 - 1

    def test_pressure_reset(self):
        c = SceneController()
        c.set_pressure(True, "x")
        c.set_pressure(False, "")
        self.assertFalse(c.pressure_active)
        self.assertEqual(c.get_available_actions(), 3)

    def test_dialogue_history(self):
        c = SceneController()
        c.record_dialogue({"round": 1, "fraudster_message": "hi"})
        self.assertEqual(len(c.dialogue_history), 1)


if __name__ == "__main__":
    unittest.main()
