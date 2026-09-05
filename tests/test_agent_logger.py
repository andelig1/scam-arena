"""Agent 推理日志模块测试"""
import json
import os
import unittest
from pathlib import Path

from utils import agent_logger


class TestAgentLogger(unittest.TestCase):

    def setUp(self):
        # 使用临时目录，避免污染真实日志；每次清空保证幂等
        import shutil
        self._orig_dir = agent_logger.LOG_DIR
        self._orig_enabled = os.environ.get("AGENT_TRAJECTORY_LOG", "1")
        os.environ["AGENT_TRAJECTORY_LOG"] = "1"
        agent_logger.LOG_DIR = Path("logs") / "test_traj"
        if agent_logger.LOG_DIR.exists():
            shutil.rmtree(agent_logger.LOG_DIR)
        agent_logger.LOG_DIR.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        os.environ["AGENT_TRAJECTORY_LOG"] = self._orig_enabled
        agent_logger.LOG_DIR = self._orig_dir

    def _make_messages(self):
        """构造模拟的 LangGraph 消息列表（dict 形式）"""
        return [
            {"type": "ai", "content": "我需要先注册一个假电话", "tool_calls": [
                {"name": "register_fake_contact",
                 "args": {"phone_number": "400-1234", "institution": "财务处"}},
            ]},
            {"type": "tool", "name": "register_fake_contact",
             "content": "已注册假电话：400-1234（财务处）"},
            {"type": "ai", "content": "<<<FINAL>>>\n同学你好，请尽快提供银行卡信息。\n<<<END>>>"},
        ]

    def test_write_and_read(self):
        agent_logger.log_agent_trajectory("fraudster", "testgame1", 2, self._make_messages())
        records = agent_logger.read_trajectory("testgame1")
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["agent"], "fraudster")
        self.assertEqual(records[0]["game"], "testgame1")
        self.assertEqual(records[0]["round"], 2)
        self.assertEqual(records[0]["type"], "ai")
        self.assertIn("tool_calls", records[0])
        self.assertEqual(records[0]["tool_calls"][0]["name"], "register_fake_contact")

    def test_truncation(self):
        long_msg = "长" * 1000
        agent_logger.log_agent_trajectory("supervisor", "testgame2", 1,
                                          [{"type": "ai", "content": long_msg}])
        records = agent_logger.read_trajectory("testgame2")
        self.assertLessEqual(len(records[0]["content"]), 500 + 5)  # 截断 + 后缀

    def test_disabled_switch(self):
        os.environ["AGENT_TRAJECTORY_LOG"] = "0"
        agent_logger.log_agent_trajectory("director", "testgame3", 1, self._make_messages())
        self.assertEqual(agent_logger.read_trajectory("testgame3"), [])

    def test_missing_file_returns_empty(self):
        self.assertEqual(agent_logger.read_trajectory("no_such_game"), [])

    def test_serialize_dict_and_object_messages(self):
        """dict 与对象形式消息都能序列化"""
        class FakeMsg:
            type = "ai"
            content = "对象消息"
            tool_calls = []
            name = None
        entry = agent_logger._serialize_message(FakeMsg())
        self.assertEqual(entry["type"], "ai")
        self.assertEqual(entry["content"], "对象消息")
        entry2 = agent_logger._serialize_message({"type": "tool", "name": "x", "content": "y"})
        self.assertEqual(entry2["tool_name"], "x")


if __name__ == "__main__":
    unittest.main()
