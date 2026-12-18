"""规范群 UMO 只由平台元数据和原始群 ID 构造。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))

from astrbot_plugin_group_welcome.business.group_session import resolve_group_ref
from astrbot_plugin_group_welcome.business.member_notice import (
    is_group_member_add,
    is_group_member_remove,
)


class FakeSession:
    """模拟宿主的 MessageSession 构造和字符串格式。"""

    def __init__(
        self,
        platform_name: str,
        message_type: object,
        session_id: str,
    ) -> None:
        self.platform_name = platform_name
        self.message_type = message_type
        self.session_id = session_id

    def __str__(self) -> str:
        """按 AstrBot 的完整 UMO 格式输出。"""

        return f"{self.platform_name}:GroupMessage:{self.session_id}"


class FakeEvent:
    """只提供群身份解析需要的字段。"""

    def __init__(
        self,
        platform_id: str,
        adapter: str,
        group_id: str,
        isolated_session_id: str = "",
    ) -> None:
        self.platform_id = platform_id
        self.adapter = adapter
        self.group_id = group_id
        self.session = FakeSession(
            platform_id,
            "GroupMessage",
            isolated_session_id or group_id,
        )

    def get_platform_id(self) -> str:
        """返回当前平台实例 ID。"""

        return self.platform_id

    def get_platform_name(self) -> str:
        """返回适配器类型。"""

        return self.adapter

    def get_group_id(self) -> str:
        """返回适配器提供的原始群标识。"""

        return self.group_id


def build_session(platform_id: str, group_id: str) -> FakeSession:
    """模拟入口通过宿主会话类型构造规范 UMO。"""

    return FakeSession(platform_id, "GroupMessage", group_id)


class GroupSessionTest(unittest.TestCase):
    """验证 unique_session 不改变插件使用的稳定群键。"""

    def test_isolated_and_plain_events_give_same_group_umo(self) -> None:
        """同群两个成员即使事件 UMO 不同，也得到同一个规范群 UMO。"""

        plain = FakeEvent("qq_official_test", "qq_official", "GROUP")
        isolated_a = FakeEvent(
            "qq_official_test",
            "qq_official",
            "GROUP",
            "MEMBER_A_GROUP",
        )
        isolated_b = FakeEvent(
            "qq_official_test",
            "qq_official",
            "GROUP",
            "MEMBER_B_GROUP",
        )

        plain_ref = resolve_group_ref(plain, build_session)
        a_ref = resolve_group_ref(isolated_a, build_session)
        b_ref = resolve_group_ref(isolated_b, build_session)

        self.assertIsNotNone(plain_ref)
        self.assertEqual(plain_ref.umo, "qq_official_test:GroupMessage:GROUP")
        self.assertEqual(a_ref.umo, plain_ref.umo)
        self.assertEqual(b_ref.umo, plain_ref.umo)
        self.assertEqual(a_ref.group_id, "GROUP")

    def test_raw_group_id_is_not_split_on_underscores(self) -> None:
        """带下划线的原始群标识原样进入规范 UMO，不做字符串剥离。"""

        event = FakeEvent("custom", "qq_official", "GROUP_WITH_UNDERSCORE")
        ref = resolve_group_ref(event, build_session)

        self.assertEqual(
            ref.umo,
            "custom:GroupMessage:GROUP_WITH_UNDERSCORE",
        )
        self.assertEqual(ref.group_id, "GROUP_WITH_UNDERSCORE")

    def test_missing_group_id_returns_none(self) -> None:
        """拿不到原始群 ID 时宁可跳过，不拿成员会话顶替。"""

        event = FakeEvent("qq_official_test", "qq_official", "")
        self.assertIsNone(resolve_group_ref(event, build_session))

    def test_notice_kind_accepts_mapping_and_attribute_raw(self) -> None:
        """QQ 补丁的两种 raw 形态都能识别入群与退群。"""

        class Event:
            """携带最小 message_obj 的通知事件。"""

            def __init__(self, raw: object) -> None:
                self.message_obj = type("Message", (), {"raw_message": raw})()

        add = Event({"notice_type": "group_increase"})
        leave = Event(type("Raw", (), {"notice_type": "group_decrease"})())
        self.assertTrue(is_group_member_add(add))
        self.assertTrue(is_group_member_remove(leave))


if __name__ == "__main__":
    unittest.main()
