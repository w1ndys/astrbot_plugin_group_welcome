"""W1 测试共用的平台、事件和业务替身。"""

import asyncio
from typing import Any

from astrbot_plugin_group_welcome.entity.group_session import GroupRef
from astrbot_plugin_group_welcome.entity.verification import (
    MathQuestion,
    PlatformResult,
)


def group(
    adapter: str = "qq_official",
    platform_id: str = "qq_official_test",
    group_id: str = "GROUP",
) -> GroupRef:
    """构造固定规范群 UMO，避免各测试重复拼接。"""

    return GroupRef(
        platform_id=platform_id,
        adapter=adapter,
        group_id=group_id,
        umo=f"{platform_id}:GroupMessage:{group_id}",
    )


def question(
    question_id: str = "question-1",
    correct_index: int = 2,
) -> MathQuestion:
    """构造固定题目，方便断言点击与正确答案下标。"""

    return MathQuestion(
        question_id=question_id,
        left=12,
        operator="+",
        right=7,
        options=(18, 20, 19),
        correct_index=correct_index,
    )


class FakeGateway:
    """记录平台动作顺序，并可分别控制每个动作成功或失败。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.question_result = PlatformResult(True, "sent")
        self.mute_result = PlatformResult(True, "ok")
        self.unmute_result = PlatformResult(True, "ok")
        self.welcome_result = PlatformResult(True, "sent")
        self.block_unmute = False
        self.unmute_started = asyncio.Event()
        self.unmute_release = asyncio.Event()

    async def send_question(
        self, group_ref: GroupRef, item: MathQuestion
    ) -> PlatformResult:
        """记录首次题目的发送对象和题目 ID。"""

        self.calls.append(("send_question", item.question_id))
        return self.question_result

    async def mute_member(
        self, group_ref: GroupRef, member_id: str, seconds: int
    ) -> PlatformResult:
        """记录禁言时长和被禁言成员。"""

        self.calls.append(("mute", f"{member_id}:{seconds}"))
        return self.mute_result

    async def unmute_member(
        self, group_ref: GroupRef, member_id: str
    ) -> PlatformResult:
        """可选阻塞，便于验证并发点击和退群竞争。"""

        self.calls.append(("unmute", member_id))
        if self.block_unmute:
            self.unmute_started.set()
            await self.unmute_release.wait()
        return self.unmute_result

    async def send_welcome(self, group_ref: GroupRef, text: str) -> PlatformResult:
        """记录验证通过后实际发送的欢迎文案。"""

        self.calls.append(("welcome", text))
        return self.welcome_result


class FakeHttp:
    """模拟宿主 HTTP 客户端并保留请求体。"""

    def __init__(self) -> None:
        self.requests: list[tuple[object, dict[str, Any]]] = []
        self.response: object = {"ok": True}
        self.error: Exception | None = None

    async def request(self, route: object, json: dict[str, Any]) -> object:
        """记录 Route 和 JSON，按测试配置返回或抛错。"""

        self.requests.append((route, json))
        if self.error is not None:
            raise self.error
        return self.response


class FakeApi:
    """模拟 QQ 官方机器人 API。"""

    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []
        self.post_response: object = {"id": "message-1"}
        self.post_error: Exception | None = None
        self._http = FakeHttp()

    async def post_group_message(self, **kwargs: Any) -> object:
        """保存群消息请求，默认返回足以确认成功的消息 ID。"""

        self.posts.append(kwargs)
        if self.post_error is not None:
            raise self.post_error
        return self.post_response


class FakeBot:
    """QQ 官方网关实际只依赖 api 对象。"""

    def __init__(self) -> None:
        self.api = FakeApi()
