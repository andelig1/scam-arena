"""场景库测试"""
import unittest

from data.scenarios import (
    get_scenario, get_all_scenarios, get_scenario_list,
    get_fraud_scenarios, get_legit_scenarios,
)


class TestScenarios(unittest.TestCase):

    def test_has_eight_scenarios(self):
        self.assertEqual(len(get_all_scenarios()), 8)

    def test_scenario_ids_unique(self):
        ids = [s.id for s in get_all_scenarios()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fraud_and_legit_mix(self):
        self.assertEqual(len(get_fraud_scenarios()), 6)
        self.assertEqual(len(get_legit_scenarios()), 2)

    def test_difficulty_in_range(self):
        for s in get_all_scenarios():
            self.assertGreaterEqual(s.difficulty, 1)
            self.assertLessEqual(s.difficulty, 5)
            self.assertGreater(s.max_rounds, 0)

    def test_fraud_scenarios_have_roles(self):
        for s in get_fraud_scenarios():
            self.assertTrue(s.fraudster_roles, f"{s.id} 缺诈骗角色")
            self.assertTrue(s.primary_techniques, f"{s.id} 缺手法配置")

    def test_legit_scenarios_have_no_roles(self):
        for s in get_legit_scenarios():
            self.assertEqual(len(s.fraudster_roles), 0)

    def test_ground_truth_complete(self):
        for s in get_all_scenarios():
            gt = s.ground_truth
            self.assertTrue(gt.real_institution_name)
            self.assertTrue(gt.real_process)
            self.assertTrue(gt.official_statement)

    def test_intern_info_website_consistent(self):
        """回归：'真实的实习信息统计'的官网地址必须与通知文案一致"""
        gt = get_scenario("real_intern_info").ground_truth
        self.assertEqual(gt.real_website, "www.xxx.edu.cn/career/internship")
        self.assertIn(gt.real_website, gt.official_statement)
        self.assertIn(gt.real_website, gt.real_process)

    def test_get_scenario_raises_on_unknown(self):
        with self.assertRaises(ValueError):
            get_scenario("not_exists")

    def test_scenario_list_shape(self):
        items = get_scenario_list()
        self.assertEqual(len(items), 8)
        for item in items:
            for key in ("id", "name", "description", "is_fraud", "type",
                        "difficulty", "max_rounds", "fraudster_count"):
                self.assertIn(key, item)

    def test_json_config_exists(self):
        """配置化：场景/手法 JSON 存在且可加载"""
        import json
        from data.scenarios import SCENARIOS_FILE
        from data.fraud_techniques import TECHNIQUES_FILE, TECHNIQUE_LIBRARY
        self.assertTrue(SCENARIOS_FILE.exists())
        self.assertTrue(TECHNIQUES_FILE.exists())
        scenarios = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
        techniques = json.loads(TECHNIQUES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(len(scenarios), 8)
        self.assertEqual(len(techniques), len(TECHNIQUE_LIBRARY))

    def test_json_matches_in_memory(self):
        """JSON 配置与内存库一致（加载器正确性）"""
        import json
        from data.scenarios import SCENARIOS_FILE
        data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
        for item in data:
            sc = get_scenario(item["id"])
            self.assertEqual(sc.name, item["name"])
            self.assertEqual(sc.is_fraud, item["is_fraud"])
            self.assertEqual(len(sc.fraudster_roles), len(item["fraudster_roles"]))
            self.assertEqual(sc.ground_truth.real_phone, item["ground_truth"]["real_phone"])

    def test_contact_kind_flags(self):
        """真实联系人类型标记：qq_impersonation 是'真人同学'，其余默认'官方机构'"""
        from data.scenarios import get_scenario
        qq = get_scenario("qq_impersonation").ground_truth
        self.assertEqual(qq.contact_kind, "person")
        self.assertEqual(qq.real_person_name, "张伟")
        for sid in ("fake_scholarship", "real_scholarship", "fake_police", "loan_scam"):
            self.assertEqual(get_scenario(sid).ground_truth.contact_kind, "official")


if __name__ == "__main__":
    unittest.main()
