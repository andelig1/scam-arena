"""联系方式注册表测试（防幻觉核心）"""
import unittest

from core.contact_registry import ContactRegistry


class TestContactRegistry(unittest.TestCase):

    def setUp(self):
        self.r = ContactRegistry()
        self.r.register_real_contact("XX大学财务处", "010-62781234",
                                     "www.xxx.edu.cn", "官方")
        self.r.register_fake_phone("400-6666-8888", "finance_teacher",
                                   {"institution": "财务处", "description": "假号码"})

    def test_real_phone_route(self):
        result = self.r.resolve_phone("010-62781234")
        self.assertEqual(result["route"], "real")
        self.assertIn("XX大学财务处", result["info"]["institution"])

    def test_fake_phone_route(self):
        result = self.r.resolve_phone("400-6666-8888")
        self.assertEqual(result["route"], "fake")
        self.assertEqual(result["info"]["answered_by"], "finance_teacher")

    def test_unknown_phone_route(self):
        result = self.r.resolve_phone("13800000000")
        self.assertEqual(result["route"], "not_found")

    def test_phishing_link_register_and_resolve(self):
        link_id = self.r.register_phishing_link("查看奖学金通知", "财务系统登录页", 2)
        result = self.r.resolve_link(link_id)
        self.assertTrue(result["exists"])
        self.assertEqual(result["entry"].link_text, "查看奖学金通知")
        self.assertEqual(result["entry"].difficulty, 2)

    def test_unknown_link(self):
        result = self.r.resolve_link("link_999")
        self.assertFalse(result["exists"])

    def test_link_ids_are_unique(self):
        id1 = self.r.register_phishing_link("a", "t", 1)
        id2 = self.r.register_phishing_link("b", "t", 1)
        self.assertNotEqual(id1, id2)

    def test_get_all_links(self):
        self.r.register_phishing_link("链接A", "主题", 3)
        links = self.r.get_all_links()
        self.assertEqual(len(links), 1)
        self.assertIn("link_id", links[0])


if __name__ == "__main__":
    unittest.main()
