"""按钮回调短时去重和题目数据读取。"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))

from astrbot_plugin_group_welcome.business.callback_guard import (
    CallbackGuard,
    question_id_from_data,
)


class CallbackGuardTest(unittest.TestCase):
    """重复回调被抑制，但过期后的新互动仍可处理。"""

    def test_duplicate_is_rejected_until_ttl_expires(self) -> None:
        """同一互动十分钟内只接受一次。"""

        now = [100.0]
        guard = CallbackGuard(clock=lambda: now[0], ttl_seconds=600)
        self.assertTrue(guard.accept("platform:interaction"))
        self.assertFalse(guard.accept("platform:interaction"))
        now[0] = 701.0
        self.assertTrue(guard.accept("platform:interaction"))

    def test_question_id_accepts_json_string_and_dict_only(self) -> None:
        """原生字符串和 AstrBot 字典都可解析，坏数据静默返回空串。"""

        self.assertEqual(question_id_from_data(json.dumps({"q": " Q1 "})), "Q1")
        self.assertEqual(question_id_from_data({"q": "Q2"}), "Q2")
        self.assertEqual(question_id_from_data("not-json"), "")
        self.assertEqual(question_id_from_data({"answer": 1}), "")
        self.assertEqual(question_id_from_data(None), "")


if __name__ == "__main__":
    unittest.main()
