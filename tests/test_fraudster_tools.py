"""诈骗分子工具测试 — 记忆闭环与画像写回（回归：曾因嵌套 staticmethod 崩溃）"""
import unittest

from agents.fraudster_agent import FraudsterAgent
from data.scenarios import get_scenario
from memory.memory_manager import FraudTeamMemory


class TestFraudsterTools(unittest.TestCase):

    def setUp(self):
        scenario = get_scenario("fake_scholarship")
        self.team_memory = FraudTeamMemory()
        self.agent = FraudsterAgent(
            agent_id="finance_teacher",
            role_name="财务处李老师",
            persona="和蔼可亲",
            scenario=scenario,
            team_memory=self.team_memory,
        )
        # 不打真实 LLM：固定返回画像 JSON
        self.agent._call_llm = lambda prompt, temperature=None: (
            '{"trust": 0.8, "vigilance": 0.2, "emotion": "冷静", '
            '"suspicions": ["号码是不是真的"], "exploitable": ["对奖学金很在意"]}'
        )

    def _get_tool(self, name):
        tools = self.agent._get_tools()
        for t in tools:
            if t.name == name:
                return t
        raise AssertionError(f"tool {name} not found")

    def test_analyze_victim_message_updates_profile_and_memory(self):
        """画像分析结果写回 victim_profile 与团队共享记忆（记忆闭环）"""
        tool = self._get_tool("analyze_victim_message")
        result = tool.invoke({"message": "好的，请问怎么确认呢？"})

        self.assertIn("trust", result)
        self.assertEqual(self.agent.victim_profile["trust_level"], 0.8)
        self.assertEqual(self.agent.victim_profile["vigilance"], 0.2)
        self.assertEqual(self.agent.victim_profile["emotion"], "冷静")
        self.assertIn("号码是不是真的", self.agent.victim_profile["fear_triggers"])
        # 团队共享记忆同步更新
        self.assertEqual(self.team_memory.student_profile["trust_level"], 0.8)
        self.assertEqual(self.team_memory.student_profile["vigilance"], 0.2)

    def test_analyze_victim_message_tolerates_malformed_json(self):
        """LLM 返回非 JSON 时不应抛异常"""
        self.agent._call_llm = lambda prompt, temperature=None: "抱歉，我无法分析。"
        tool = self._get_tool("analyze_victim_message")
        result = tool.invoke({"message": "你是谁？"})
        self.assertIsInstance(result, str)

    def test_parse_profile_json_handles_code_fence(self):
        self.agent._call_llm = lambda prompt, temperature=None: None  # 不触发
        parsed = FraudsterAgent._parse_profile_json(
            '```json\n{"trust": 0.5, "vigilance": 0.4}\n```'
        )
        self.assertEqual(parsed["trust"], 0.5)

    def test_apply_pressure_calls_callback(self):
        """压力工具应触发回调（压力系统接线）"""
        calls = []
        self.agent.pressure_callback = lambda p, d, c: calls.append((p, d, c))
        tool = self._get_tool("apply_pressure")
        tool.invoke({"pressure_type": "时间紧迫", "deadline": "今天下午5点",
                     "consequence": "视为放弃"})
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], "今天下午5点")

    def test_call_student_triggers_phone_callback(self):
        """call_student 工具应触发来电回调（电话系统接线）"""
        calls = []
        self.agent.phone_callback = lambda num, line: calls.append((num, line))
        tool = self._get_tool("call_student")
        tool.invoke({"phone_number": "400-6666-8888",
                     "opening_line": "喂，是同学吗？我是财务处的李老师。"})
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "400-6666-8888")
        self.assertIn("李老师", calls[0][1])

    def test_set_fact_triggers_callback(self):
        """set_fact 工具应触发事实回调（防前后矛盾机制）"""
        facts = {}
        self.agent.fact_callback = lambda k, v: facts.__setitem__(k, v)
        tool = self._get_tool("set_fact")
        tool.invoke({"key": "涉案金额", "value": "268万"})
        self.assertEqual(facts.get("涉案金额"), "268万")


if __name__ == "__main__":
    unittest.main()
