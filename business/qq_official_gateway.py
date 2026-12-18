"""QQ 官方群消息、禁言和解禁协议，供验证业务调用。"""

import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from itertools import count
from typing import Any

from ..entity.constants import ANSWER_BUTTON_IDS
from ..entity.group_session import GroupRef
from ..entity.verification import MathQuestion, PlatformResult


class QqOfficialGateway:
    """封装一个 QQ 官方机器人客户端的 W1 原生操作。"""

    def __init__(
        self,
        bot: object,
        route_factory: Callable[..., object] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._api = getattr(bot, "api", None)
        self._route_factory = route_factory
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sequence = count(1)

    async def send_question(
        self, group: GroupRef, question: MathQuestion
    ) -> PlatformResult:
        """发送类型 2 的 Markdown 题和三个回调按钮，不发送正确答案。"""

        markdown = _question_markdown(question)
        keyboard = _question_keyboard(question)
        result = await self._post_group(
            group,
            {
                "msg_type": 2,
                "markdown": {"content": markdown},
                "keyboard": keyboard,
            },
        )
        return result

    async def send_welcome(self, group: GroupRef, text: str) -> PlatformResult:
        """在群里发送验证通过后的纯文本欢迎语。"""

        if not text:
            return PlatformResult(True, "empty")
        return await self._post_group(
            group,
            {"msg_type": 0, "content": text},
        )

    async def mute_member(
        self, group: GroupRef, member_id: str, seconds: int
    ) -> PlatformResult:
        """设置组内普通成员的禁言到期时间。"""

        if seconds <= 0:
            return PlatformResult(True, "skipped")
        expires_at = _rfc3339(self._clock() + timedelta(seconds=seconds))
        return await self._restrict(group, member_id, "add", expires_at)

    async def unmute_member(
        self, group: GroupRef, member_id: str
    ) -> PlatformResult:
        """立即解除成员禁言，任何失败都保留可重试的 pending。"""

        return await self._restrict(group, member_id, "del", "")

    async def _post_group(
        self,
        group: GroupRef,
        payload: dict[str, object],
    ) -> PlatformResult:
        """调用群消息接口，并把缺少消息 ID 也视为未确认成功。"""

        post_group_message = getattr(self._api, "post_group_message", None)
        if not callable(post_group_message):
            return PlatformResult(False, "client_unavailable")
        try:
            response = await post_group_message(
                group_openid=group.group_id,
                msg_seq=next(self._sequence),
                **payload,
            )
        except Exception as exc:  # noqa: BLE001 - 宿主协议异常类型不稳定
            return PlatformResult(False, _failure_code(exc))
        if _message_id(response):
            return PlatformResult(True, "sent")
        return PlatformResult(False, "missing_message_id")

    async def _restrict(
        self,
        group: GroupRef,
        member_id: str,
        operation: str,
        expires_at: str,
    ) -> PlatformResult:
        """调用官方禁言设置接口，明确区分请求失败和成功响应。"""

        http = getattr(self._api, "_http", None)
        request = getattr(http, "request", None)
        if not callable(request):
            return PlatformResult(False, "client_unavailable")
        try:
            route = self._make_route(group.group_id)
            response = await request(
                route,
                json={
                    "members": [
                        {
                            "op": operation,
                            "member_openid": member_id,
                            "mute_expire_at": expires_at,
                        }
                    ]
                },
            )
        except Exception as exc:  # noqa: BLE001 - 宿主协议异常类型不稳定
            return PlatformResult(False, _failure_code(exc))
        if response is None:
            return PlatformResult(False, "empty_response")
        return PlatformResult(True, "ok")

    def _make_route(self, group_id: str) -> object:
        """优先使用宿主 Route；测试和宿主升级时可注入构造器。"""

        factory = self._route_factory or _botpy_route
        return factory(
            "POST",
            "/v2/groups/{group_openid}/restrict_chat_setting",
            group_openid=group_id,
        )


def _botpy_route(method: str, path: str, **params: str) -> object:
    """仅在实际调用平台时加载宿主自带的 botpy Route。"""

    from botpy.http import Route

    return Route(method, path, **params)


def _message_id(response: Any) -> str:
    """从协议响应对象或字典中提取消息 ID。"""

    if isinstance(response, dict):
        value = response.get("id")
    else:
        value = getattr(response, "id", None)
    return str(value or "")


def _question_markdown(question: MathQuestion) -> str:
    """生成只展示题面、不泄露正确选项的 Markdown。"""

    return (
        "入群验证\n\n"
        f"请选择正确答案：**{question.expression}**\n\n"
        "点击下方一个按钮完成验证。"
    )


def _question_keyboard(question: MathQuestion) -> dict[str, object]:
    """构造三个所有人都能点、但由服务端按身份校验的原生按钮。"""

    callback_data = json.dumps(
        {"q": question.question_id},
        separators=(",", ":"),
    )
    buttons: list[dict[str, object]] = []
    for index, option in enumerate(question.options):
        buttons.append(
            {
                "id": ANSWER_BUTTON_IDS[index],
                "render_data": {
                    "label": str(option),
                    "visited_label": str(option),
                    "style": 1,
                },
                "action": {
                    "type": 1,
                    "permission": {"type": 2},
                    "data": callback_data,
                    "unsupport_tips": "当前客户端不支持验证按钮，请升级 QQ。",
                },
            }
        )
    return {"content": {"rows": [{"buttons": buttons}]}}


def _rfc3339(value: datetime) -> str:
    """把 UTC 时间转为 QQ 禁言到期字段要求的 RFC3339 字符串。"""

    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def _failure_code(exc: Exception) -> str:
    """只把已知协议错误映射为固定原因，避免把响应原文写进日志。"""

    message = str(exc)
    if "不是群管理员" in message:
        return "not_group_admin"
    if "权限" in message or "permission" in message.lower():
        return "permission_denied"
    return "request_failed"
