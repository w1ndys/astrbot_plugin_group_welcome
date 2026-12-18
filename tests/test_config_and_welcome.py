"""配置读取和欢迎文案选择遵守 W1 已确认规则。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))

from astrbot_plugin_group_welcome.business.config_values import (
    verify_mute_seconds,
)
from astrbot_plugin_group_welcome.business.welcome_policy import pick_welcome
from astrbot_plugin_group_welcome.entity.constants import (
    DEFAULT_VERIFY_MUTE_SECONDS,
    DEFAULT_WELCOME_TEXT,
)


class ConfigAndWelcomeTest(unittest.TestCase):
    """覆盖名单、默认文案、空串覆盖和 30 天禁言边界。"""

    def test_welcome_falls_back_and_respects_empty_override(self) -> None:
        """空覆盖关闭，名单外关闭，未覆盖群回落全局或默认文案。"""

        config = {
            "welcome_groups": ["p:GroupMessage:G"],
            "welcome_text": "  自定义欢迎  ",
        }
        self.assertEqual(
            pick_welcome(config, "p:GroupMessage:G"),
            "自定义欢迎",
        )
        self.assertEqual(
            pick_welcome(config, "p:GroupMessage:G", ""),
            "",
        )
        self.assertEqual(
            pick_welcome(config, "p:GroupMessage:OTHER"),
            "",
        )

        no_text = {"welcome_groups": ["p:GroupMessage:G"], "welcome_text": ""}
        self.assertEqual(
            pick_welcome(no_text, "p:GroupMessage:G"),
            DEFAULT_WELCOME_TEXT,
        )

    def test_mute_seconds_defaults_and_clamps_to_thirty_days(self) -> None:
        """缺失或坏值回落默认，负值禁用，超过 30 天取上限。"""

        self.assertEqual(verify_mute_seconds({}), DEFAULT_VERIFY_MUTE_SECONDS)
        self.assertEqual(verify_mute_seconds({"verify_mute_seconds": "bad"}), 2592000)
        self.assertEqual(verify_mute_seconds({"verify_mute_seconds": -1}), 0)
        self.assertEqual(verify_mute_seconds({"verify_mute_seconds": 0}), 0)
        self.assertEqual(
            verify_mute_seconds({"verify_mute_seconds": 9999999}),
            2592000,
        )


if __name__ == "__main__":
    unittest.main()
