"""结构化输出（JSON 契约 + 校验 + 重试）测试"""
import unittest

from utils.structured_output import (
    extract_json, generate_with_retry, validate_analysis, validate_messages,
)


class TestExtractJson(unittest.TestCase):

    def test_plain_json(self):
        self.assertEqual(extract_json('{"messages": ["你好"]}'),
                         {"messages": ["你好"]})

    def test_code_fence(self):
        text = '```json\n{"analysis": "讲解"}\n```'
        self.assertEqual(extract_json(text), {"analysis": "讲解"})

    def test_noise_around(self):
        text = '好的，我来分析。\n{"messages": ["a"]}\n以上就是我的回答。'
        self.assertEqual(extract_json(text), {"messages": ["a"]})

    def test_invalid(self):
        self.assertIsNone(extract_json("这不是 JSON"))
        self.assertIsNone(extract_json('{"messages": [broken'))
        self.assertIsNone(extract_json(""))


class TestValidators(unittest.TestCase):

    def test_messages_ok(self):
        self.assertEqual(validate_messages({"messages": ["a", "b"]}), ["a", "b"])

    def test_messages_single(self):
        self.assertEqual(validate_messages({"messages": ["只有一条"]}), ["只有一条"])

    def test_messages_too_many(self):
        self.assertIsNone(validate_messages({"messages": ["a", "b", "c", "d"]}))

    def test_messages_empty(self):
        self.assertIsNone(validate_messages({"messages": []}))
        self.assertIsNone(validate_messages({"messages": ["  "]}))

    def test_messages_not_dict(self):
        self.assertIsNone(validate_messages(["a"]))
        self.assertIsNone(validate_messages(None))

    def test_messages_too_long(self):
        self.assertIsNone(validate_messages({"messages": ["长" * 501]}))

    def test_analysis_ok(self):
        self.assertEqual(validate_analysis({"analysis": "讲解内容"}), "讲解内容")

    def test_analysis_invalid(self):
        self.assertIsNone(validate_analysis({"analysis": ""}))
        self.assertIsNone(validate_analysis({"other": "x"}))
        self.assertIsNone(validate_analysis("string"))


class TestGenerateWithRetry(unittest.TestCase):

    def test_first_try_valid(self):
        calls = []
        def invoke(hint):
            calls.append(hint)
            return '{"messages": ["你好"]}'
        result, raw = generate_with_retry(invoke, validate_messages)
        self.assertEqual(result, ["你好"])
        self.assertEqual(len(calls), 1)

    def test_retry_until_valid(self):
        calls = []
        def invoke(hint):
            calls.append(hint)
            if len(calls) == 1:
                return "抱歉，我直接说：同学你好"  # 非法
            return '{"messages": ["同学你好", "在吗？"]}'
        result, _ = generate_with_retry(invoke, validate_messages)
        self.assertEqual(result, ["同学你好", "在吗？"])
        self.assertEqual(len(calls), 2)
        self.assertIn("格式", calls[1])  # 重试提示已附加

    def test_all_fail_returns_none(self):
        calls = []
        def invoke(hint):
            calls.append(hint)
            return "始终不是 JSON"
        result, raw = generate_with_retry(invoke, validate_messages, max_retries=2)
        self.assertIsNone(result)
        self.assertEqual(len(calls), 3)  # 1 次 + 2 次重试
        self.assertEqual(raw, "始终不是 JSON")

    def test_analysis_validator(self):
        def invoke(hint):
            return '{"analysis": "【合法场景复盘】流程评估：规范"}'
        result, _ = generate_with_retry(invoke, validate_analysis)
        self.assertIn("流程评估", result)


if __name__ == "__main__":
    unittest.main()
