"""配置与 API Key 管理测试"""
import tempfile
import unittest
from pathlib import Path

from utils.config import LLMConfig, persist_env_value
from utils import llm_client


class TestPersistEnvValue(unittest.TestCase):

    def setUp(self):
        import uuid
        self.env_path = Path("data") / f"envtest_{uuid.uuid4().hex[:8]}.txt"

    def tearDown(self):
        try:
            self.env_path.unlink(missing_ok=True)
        except OSError:
            pass

    def test_update_existing_key(self):
        self.env_path.write_text("DEEPSEEK_API_KEY=sk-old\nLLM_TEMPERATURE=0.7\n",
                                 encoding="utf-8")
        persist_env_value("DEEPSEEK_API_KEY", "sk-new-123", self.env_path)
        content = self.env_path.read_text(encoding="utf-8")
        self.assertIn("DEEPSEEK_API_KEY=sk-new-123", content)
        self.assertIn("LLM_TEMPERATURE=0.7", content)  # 其他行保留
        self.assertNotIn("sk-old", content)

    def test_append_new_key(self):
        self.env_path.write_text("LLM_TEMPERATURE=0.7\n", encoding="utf-8")
        persist_env_value("DEEPSEEK_API_KEY", "sk-appended", self.env_path)
        content = self.env_path.read_text(encoding="utf-8")
        self.assertIn("DEEPSEEK_API_KEY=sk-appended", content)

    def test_create_missing_file(self):
        persist_env_value("DEEPSEEK_API_KEY", "sk-fresh", self.env_path)
        self.assertTrue(self.env_path.exists())
        self.assertIn("sk-fresh", self.env_path.read_text(encoding="utf-8"))


class TestUpdateApiKey(unittest.TestCase):
    """运行时更新 Key（不写文件）"""

    def setUp(self):
        self._orig_key = LLMConfig.DEEPSEEK_API_KEY

    def tearDown(self):
        # 还原，避免影响其他测试/运行
        LLMConfig.DEEPSEEK_API_KEY = self._orig_key
        llm_client.reset_llm_client()

    def test_update_key_affects_config(self):
        llm_client.update_api_key("sk-test-abc-123")
        self.assertEqual(LLMConfig.DEEPSEEK_API_KEY, "sk-test-abc-123")
        # 客户端被重置，下次 get_llm_client 会用新 Key 重建
        self.assertIsNone(llm_client.DeepSeekClient._llm)

    def test_empty_key_rejected(self):
        with self.assertRaises(ValueError):
            llm_client.update_api_key("   ")

    def test_clear_api_key(self):
        """清空 API Key：进入未配置状态并重置客户端"""
        llm_client.update_api_key("sk-test-abc-123")
        self.assertEqual(LLMConfig.DEEPSEEK_API_KEY, "sk-test-abc-123")
        llm_client.clear_api_key()
        self.assertEqual(LLMConfig.DEEPSEEK_API_KEY, "")
        self.assertIsNone(llm_client.DeepSeekClient._llm)


if __name__ == "__main__":
    unittest.main()
