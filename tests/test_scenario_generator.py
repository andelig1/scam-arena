"""L1 随机场景生成器测试"""
import random
import unittest

from data.scenario_generator import generate_random_scenario
from data.fraud_techniques import TECHNIQUE_LIBRARY
from data.scenarios import SCENARIOS, get_scenario


class TestScenarioGenerator(unittest.TestCase):

    def tearDown(self):
        # 清理测试生成的随机场景，避免污染场景库
        for sid in list(SCENARIOS.keys()):
            if sid.startswith("random_"):
                SCENARIOS.pop(sid)

    def test_generate_structure_complete(self):
        """随机场景结构完整：ground_truth / 难度 / 轮数"""
        random.seed(42)
        for _ in range(6):
            sc = generate_random_scenario()
            self.assertTrue(sc.id.startswith("random_"))
            self.assertIn(sc.id, SCENARIOS)  # 已注册
            self.assertGreaterEqual(sc.difficulty, 1)
            self.assertLessEqual(sc.difficulty, 5)
            self.assertGreaterEqual(sc.max_rounds, 4)
            gt = sc.ground_truth
            self.assertTrue(gt.real_institution_name)
            self.assertTrue(gt.real_phone)
            self.assertTrue(gt.real_website)
            self.assertTrue(gt.real_process)
            self.assertTrue(gt.official_statement)
            self.assertTrue(sc.intro_story)
            self.assertTrue(sc.environment_events)

    def test_fraud_scenario_has_roles_and_techniques(self):
        random.seed(7)
        for _ in range(4):
            sc = generate_random_scenario(is_fraud=True)
            self.assertTrue(sc.fraudster_roles, "诈骗场景必须有角色")
            self.assertTrue(sc.primary_techniques, "诈骗场景必须有手法")
            for t in sc.primary_techniques:
                self.assertIn(t, TECHNIQUE_LIBRARY)
            for role in sc.fraudster_roles:
                self.assertTrue(role.role_name)
                self.assertTrue(role.persona)
                self.assertTrue(role.intro_message or role.intro_message == "")

    def test_legit_scenario_has_no_roles(self):
        random.seed(9)
        sc = generate_random_scenario(is_fraud=False, difficulty=3)
        self.assertEqual(len(sc.fraudster_roles), 0)
        self.assertEqual(sc.primary_techniques, [])
        self.assertEqual(sc.difficulty, 3)

    def test_scenario_ids_unique(self):
        random.seed(1)
        ids = [generate_random_scenario().id for _ in range(5)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fraud_intro_uses_applicable_scenario(self):
        """回归：intro 文案必须合理（不再出现'声称随机生成的诈骗场景'等拼接语病）"""
        random.seed(11)
        for _ in range(6):
            sc = generate_random_scenario(is_fraud=True)
            intro = sc.intro_story
            self.assertNotIn("随机生成", intro)
            self.assertNotIn("声称随机", intro)
            self.assertNotIn("诈骗", intro)  # 中性开场，不剧透类型
            # 只提第一个角色名，不把多个角色并列塞进开场
            first_role = sc.fraudster_roles[0].role_name
            self.assertIn(first_role, intro)
            if len(sc.fraudster_roles) > 1:
                self.assertNotIn(sc.fraudster_roles[1].role_name, intro)

    def test_legit_scenario_copy_is_concrete(self):
        """合法场景文案必须具体：交代是什么事项、要做什么（回归：曾只写"本次通知由XX组织"）"""
        random.seed(17)
        for _ in range(6):
            sc = generate_random_scenario(is_fraud=False)
            intro = sc.intro_story
            stmt = sc.ground_truth.official_statement
            self.assertGreater(len(intro), 30)
            self.assertGreater(len(stmt), 40)
            # 通知带具体行动词，而非空泛的"由XX统一组织"
            action_words = ["登录", "填写", "提交", "确认", "核对", "登记", "激活"]
            self.assertTrue(
                any(w in stmt for w in action_words),
                f"合法通知缺少具体行动：{stmt[:60]}...")
            # 交代事项主题
            topic_words = ["助学金", "评优", "选修课", "预选", "实习", "登记", "座位"]
            self.assertTrue(
                any(w in stmt or w in intro for w in topic_words),
                f"通知未交代事项主题：{stmt[:60]}...")
            # 占位符已替换
            self.assertNotIn("{website}", stmt + intro)
            self.assertNotIn("{teacher}", stmt + intro)
            # intro 与 statement 提及同一事项关键词
            common = [w for w in topic_words if w in intro and w in stmt]
            self.assertTrue(common, f"开场与通知各说各话：intro={intro[:40]}... stmt={stmt[:40]}...")

    def test_random_scenario_name_is_neutral(self):
        """回归：随机场景名称不泄露诈骗/合法类型（避免直接给玩家答案）"""
        random.seed(13)
        for _ in range(6):
            sc = generate_random_scenario()
            self.assertNotIn("诈骗", sc.name)
            self.assertNotIn("合法", sc.name)
            self.assertTrue(sc.name.startswith("随机场景"))

    def test_engine_can_init_random_scenario(self):
        """引擎可以直接初始化随机场景（init 不调用 LLM）"""
        from core.game_engine import AntiFraudGameEngine
        random.seed(3)
        sc = generate_random_scenario()
        e = AntiFraudGameEngine()
        state = e.init_game(sc.id)
        self.assertEqual(state["scenario"]["id"], sc.id)
        self.assertEqual(state["scenario"]["is_fraud"], sc.is_fraud)
        # 随机场景也能正常取到
        self.assertIs(get_scenario(sc.id), sc)


if __name__ == "__main__":
    unittest.main()
