"""W1 可安装文件和四个配置键必须保持最小范围。"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))


class PluginMetadataTest(unittest.TestCase):
    """确认插件清单和 schema 可以被 AstrBot 识别。"""

    def test_schema_has_only_four_simple_settings(self) -> None:
        """W1 只声明四个简单字段，名单默认关闭，禁言默认 30 天。"""

        schema = json.loads((ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            set(schema),
            {
                "welcome_groups",
                "verify_groups",
                "welcome_text",
                "verify_mute_seconds",
            },
        )
        self.assertEqual(schema["welcome_groups"]["default"], [])
        self.assertEqual(schema["verify_groups"]["default"], [])
        self.assertEqual(schema["verify_mute_seconds"]["default"], 2592000)

    def test_metadata_marks_only_implemented_qq_platform(self) -> None:
        """未实现的 OneBot 不在 W1 metadata 中提前声明。"""

        metadata = (ROOT / "metadata.yaml").read_text(encoding="utf-8")
        self.assertIn("name: astrbot_plugin_group_welcome", metadata)
        self.assertIn("support_platforms:\n  - qq_official", metadata)
        self.assertNotIn("aiocqhttp", metadata)
        self.assertTrue((ROOT / "main.py").is_file())


if __name__ == "__main__":
    unittest.main()
