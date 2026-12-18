"""QQ 官方网关的协议载荷、成功判定和失败返回。"""

import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from astrbot_plugin_group_welcome.business.qq_official_gateway import (
    QqOfficialGateway,
)
from astrbot_plugin_group_welcome.entity.constants import ANSWER_BUTTON_IDS
from fakes import FakeBot, group, question


class QqOfficialGatewayTest(unittest.IsolatedAsyncioTestCase):
    """用假客户端验证 W1 实际发送的原生协议结构。"""

    async def test_question_uses_markdown_and_three_callback_buttons(self) -> None:
        """题面走 Markdown，三按钮可点但只携带题目 ID。"""

        bot = FakeBot()
        gateway = QqOfficialGateway(bot)
        result = await gateway.send_question(group(), question("QID"))

        self.assertTrue(result.ok)
        request = bot.api.posts[0]
        self.assertEqual(request["group_openid"], "GROUP")
        self.assertEqual(request["msg_type"], 2)
        self.assertIn("12 + 7 = ?", request["markdown"]["content"])
        buttons = request["keyboard"]["content"]["rows"][0]["buttons"]
        self.assertEqual(len(buttons), 3)
        self.assertEqual(
            tuple(button["id"] for button in buttons),
            ANSWER_BUTTON_IDS,
        )
        for button in buttons:
            action = button["action"]
            self.assertEqual(action["type"], 1)
            self.assertEqual(action["permission"], {"type": 2})
            self.assertEqual(json.loads(action["data"]), {"q": "QID"})
            self.assertNotIn("correct", action["data"])
            self.assertNotIn("answer", action["data"])

    async def test_welcome_is_plain_group_message(self) -> None:
        """欢迎语不附带按钮，作为群纯文本消息发送。"""

        bot = FakeBot()
        result = await QqOfficialGateway(bot).send_welcome(group(), "欢迎")

        self.assertTrue(result.ok)
        self.assertEqual(
            bot.api.posts[0],
            {
                "group_openid": "GROUP",
                "msg_seq": 1,
                "msg_type": 0,
                "content": "欢迎",
            },
        )

    async def test_message_without_id_is_not_confirmed_success(self) -> None:
        """接口不抛异常但没有消息 ID 时，命令仍不能视为已发送成功。"""

        bot = FakeBot()
        bot.api.post_response = None
        result = await QqOfficialGateway(bot).send_question(group(), question())

        self.assertFalse(result.ok)
        self.assertEqual(result.code, "missing_message_id")

    async def test_mute_and_unmute_use_official_restrict_route(self) -> None:
        """禁言 op=add 带 30 天 UTC 到期时间，解禁 op=del 传空串。"""

        bot = FakeBot()
        routes: list[tuple[object, ...]] = []

        def route_factory(method: str, path: str, **params: str) -> object:
            """记录 Route 参数并返回可比较的元组。"""

            routes.append((method, path, params))
            return "route"

        fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
        gateway = QqOfficialGateway(
            bot,
            route_factory=route_factory,
            clock=lambda: fixed,
        )
        muted = await gateway.mute_member(group(), "MEMBER", 2592000)
        unmuted = await gateway.unmute_member(group(), "MEMBER")

        self.assertTrue(muted.ok)
        self.assertTrue(unmuted.ok)
        self.assertEqual(
            routes,
            [
                (
                    "POST",
                    "/v2/groups/{group_openid}/restrict_chat_setting",
                    {"group_openid": "GROUP"},
                ),
                (
                    "POST",
                    "/v2/groups/{group_openid}/restrict_chat_setting",
                    {"group_openid": "GROUP"},
                ),
            ],
        )
        bodies = [item[1] for item in bot.api._http.requests]
        self.assertEqual(bodies[0]["members"][0]["op"], "add")
        self.assertEqual(bodies[0]["members"][0]["member_openid"], "MEMBER")
        self.assertEqual(
            bodies[0]["members"][0]["mute_expire_at"],
            "2026-01-31T00:00:00Z",
        )
        self.assertEqual(bodies[1]["members"][0]["op"], "del")
        self.assertEqual(bodies[1]["members"][0]["mute_expire_at"], "")

    async def test_empty_or_failed_protocol_response_returns_failure(self) -> None:
        """空响应和异常都转为失败结果，不把请求发出当作成功。"""

        bot = FakeBot()
        gateway = QqOfficialGateway(bot, route_factory=lambda *args, **kwargs: args)
        bot.api._http.response = None
        empty = await gateway.unmute_member(group(), "MEMBER")
        self.assertFalse(empty.ok)

        bot.api._http.error = RuntimeError("network")
        failed = await gateway.unmute_member(group(), "MEMBER")
        self.assertFalse(failed.ok)
        self.assertEqual(failed.code, "request_failed")

    async def test_permission_error_is_reduced_to_safe_reason(self) -> None:
        """平台权限异常只保留固定分类，不把完整响应写进业务结果。"""

        bot = FakeBot()
        bot.api._http.error = RuntimeError("机器人不是群管理员")
        gateway = QqOfficialGateway(bot, route_factory=lambda *args, **kwargs: args)
        failed = await gateway.mute_member(
            group(),
            "MEMBER",
            120,
        )

        self.assertFalse(failed.ok)
        self.assertEqual(failed.code, "not_group_admin")


if __name__ == "__main__":
    unittest.main()
