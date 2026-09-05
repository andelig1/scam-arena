"""消息清洗（结构化输出）测试"""
import unittest

from agents.fraudster_agent import FraudsterAgent
from agents.supervisor_agent import SupervisorAgent


class TestFraudsterMessageClean(unittest.TestCase):
    """诈骗分子 <<<FINAL>>> 标记提取"""

    def test_extract_marked_message(self):
        content = """我先调用工具分析一下。

<<<FINAL>>>
同学你好，我是财务处的李老师，奖学金已经获批，请尽快确认信息。
<<<END>>>"""
        self.assertEqual(
            FraudsterAgent._extract_final_marker(content),
            "同学你好，我是财务处的李老师，奖学金已经获批，请尽快确认信息。",
        )

    def test_extract_without_end_marker(self):
        content = "<<<FINAL>>>\n你好，请核实一下。"
        self.assertEqual(
            FraudsterAgent._extract_final_marker(content),
            "你好，请核实一下。",
        )

    def test_no_marker_returns_empty(self):
        self.assertEqual(FraudsterAgent._extract_final_marker("没有标记的消息"), "")

    def test_marker_rejects_tool_output(self):
        content = "<<<FINAL>>>\n已注册假电话：400-1234\n<<<END>>>"
        self.assertEqual(FraudsterAgent._extract_final_marker(content), "")


class TestSupervisorMessageClean(unittest.TestCase):
    """督导 <<<FINAL>>> 标记提取"""

    def test_extract_marked_analysis(self):
        content = """让我先调用工具识别手法。

<<<FINAL>>>
【本轮诈骗手法分析】
诈骗类型：冒充学校
⚠ 破绽指标：私人电话通知
✓ 正确应对：联系辅导员核实
<<<END>>>"""
        result = SupervisorAgent._extract_final_marker(content)
        self.assertIn("诈骗类型：冒充学校", result)
        self.assertNotIn("让我先调用", result)

    def test_no_marker_returns_empty(self):
        self.assertEqual(SupervisorAgent._extract_final_marker("普通文本"), "")


if __name__ == "__main__":
    unittest.main()
