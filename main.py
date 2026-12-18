"""入群欢迎插件入口：只转交 W1 的 QQ 官方验证事件。"""

from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.platform import MessageType
from astrbot.api.star import Context, Star
from astrbot.api.star import StarTools

from .business.callback_guard import CallbackGuard, question_id_from_data
from .business.group_session import resolve_group_ref
from .business.member_notice import is_group_member_add, is_group_member_remove
from .business.qq_official_gateway import QqOfficialGateway
from .business.verify_flow import (
    answer_question,
    clear_member_pending,
    start_verification,
)
from .data.verify_store import VerifyStore
from .entity.constants import ANSWER_BUTTON_IDS, DB_FILE_NAME, PLUGIN_NAME
from .entity.group_session import GroupRef


class GroupWelcomePlugin(Star):
    """QQ 官方数学题按钮验证插件，后续适配器按独立任务接入。"""

    def __init__(self, context: Context, config=None) -> None:
        super().__init__(context)
        self.config = config
        data_dir = Path(StarTools.get_data_dir(PLUGIN_NAME))
        self.store = VerifyStore(data_dir / DB_FILE_NAME)
        self.callback_guard = CallbackGuard()

    @filter.event_message_type(filter.EventMessageType.GROUP_MESSAGE)
    async def on_group_member_notice(self, event: AstrMessageEvent) -> None:
        """入群时启动验证，退群时使旧题失效；普通群消息直接放行。"""

        if is_group_member_add(event):
            _stop_event(event)
            await self._start_for_event(event)
            return
        if is_group_member_remove(event):
            _stop_event(event)
            self._clear_for_event(event)

    @filter.button_action(ANSWER_BUTTON_IDS[0])
    async def on_first_answer(self, event: AstrMessageEvent) -> None:
        """接收第一个按钮，实际身份和题目由业务层校验收口。"""

        await self._answer_for_event(event, 0)

    @filter.button_action(ANSWER_BUTTON_IDS[1])
    async def on_second_answer(self, event: AstrMessageEvent) -> None:
        """接收第二个按钮，实际身份和题目由业务层校验收口。"""

        await self._answer_for_event(event, 1)

    @filter.button_action(ANSWER_BUTTON_IDS[2])
    async def on_third_answer(self, event: AstrMessageEvent) -> None:
        """接收第三个按钮，实际身份和题目由业务层校验收口。"""

        await self._answer_for_event(event, 2)

    async def _start_for_event(self, event: object) -> None:
        """解析 QQ 官方群身份并启动验证，失败只记结果不补发群消息。"""

        group = self._group_from_event(event)
        if group is None:
            logger.warning("[入群欢迎] 跳过验证：规范群身份不可用")
            return
        if group.adapter != "qq_official":
            return
        bot = getattr(event, "bot", None)
        if bot is None:
            logger.warning("[入群欢迎] QQ 官方验证跳过：机器人客户端不可用")
            return
        member_id = _sender_id(event)
        try:
            outcome = await start_verification(
                self.store,
                QqOfficialGateway(bot),
                group,
                member_id,
                self.config,
                _self_id(event),
            )
        except Exception as exc:  # noqa: BLE001 - 单条事件不能拖垮入口
            logger.error("[入群欢迎] 启动验证异常：%s", type(exc).__name__)
            return
        self._log_start(outcome)

    async def _answer_for_event(self, event: object, option_index: int) -> None:
        """确认回调来源后交给业务层；任何非通过结果都不发送群消息。"""

        _stop_event(event)
        group = self._group_from_event(event)
        interaction = _button_interaction(event)
        if group is None or group.adapter != "qq_official" or interaction is None:
            return
        interaction_id = str(getattr(interaction, "interaction_id", "") or "")
        callback_key = f"{group.platform_id}:{interaction_id}"
        if not self.callback_guard.accept(callback_key):
            return
        question_id = question_id_from_data(getattr(interaction, "data", None))
        if not question_id:
            return
        bot = getattr(event, "bot", None)
        if bot is None:
            logger.warning("[入群欢迎] 按钮处理跳过：机器人客户端不可用")
            return
        try:
            outcome = await answer_question(
                self.store,
                QqOfficialGateway(bot),
                group,
                _sender_id(event),
                question_id,
                option_index,
                self.config,
            )
        except Exception as exc:  # noqa: BLE001 - 单条互动不能拖垮入口
            logger.error("[入群欢迎] 处理按钮异常：%s", type(exc).__name__)
            return
        self._log_answer(outcome.status, getattr(outcome, "failure", ""))

    def _clear_for_event(self, event: object) -> None:
        """成员退群时按规范群和成员删除 pending。"""

        group = self._group_from_event(event)
        if group is None or group.adapter != "qq_official":
            return
        try:
            removed = clear_member_pending(self.store, group, _sender_id(event))
        except Exception as exc:  # noqa: BLE001 - 退群清理失败不阻塞事件
            logger.error("[入群欢迎] 清理 pending 异常：%s", type(exc).__name__)
            return
        if removed:
            logger.info("[入群欢迎] 退群清理 pending：removed=true")

    def _group_from_event(self, event: object) -> GroupRef | None:
        """让宿主 MessageSession 序列化规范 UMO，入口不拼接 UMO。"""

        session_type = type(getattr(event, "session", None))

        def build_session(platform_id: str, group_id: str) -> object:
            return session_type(
                platform_name=platform_id,
                message_type=MessageType.GROUP_MESSAGE,
                session_id=group_id,
            )

        return resolve_group_ref(event, build_session)

    @staticmethod
    def _log_start(outcome: object) -> None:
        """日志只记录动作结果，不写验证码、答案或成员 openid。"""

        status = getattr(outcome, "status", "")
        if status == "send_failed":
            logger.warning("[入群欢迎] QQ 官方验证题未发送：not_muted=true")
        elif getattr(outcome, "mute_failed", False):
            logger.warning(
                "[入群欢迎] QQ 官方验证题已发送，禁言失败：%s pending=true",
                _failure_reason(getattr(outcome, "mute_failure", "")),
            )
        elif status == "started":
            logger.info(
                "[入群欢迎] QQ 官方验证已启动：muted=%s",
                bool(getattr(outcome, "muted", False)),
            )

    @staticmethod
    def _log_answer(status: str, failure: str) -> None:
        """只在需要管理员关注的结果上记日志，错误点击保持静默。"""

        if status == "passed":
            logger.info("[入群欢迎] QQ 官方成员验证通过")
        elif status in {"unmute_failed", "welcome_failed"}:
            logger.warning(
                "[入群欢迎] QQ 官方验证后续步骤失败：%s（%s）",
                status,
                _failure_reason(failure),
            )


def _stop_event(event: object) -> None:
    """阻止已识别的验证事件继续进入默认模型流程。"""

    stop = getattr(event, "stop_event", None)
    if callable(stop):
        stop()


def _sender_id(event: object) -> str:
    """读取适配器统一后的成员标识。"""

    getter = getattr(event, "get_sender_id", None)
    return str(getter() or "") if callable(getter) else ""


def _self_id(event: object) -> str:
    """读取机器人标识，用于入群时跳过机器人自己。"""

    getter = getattr(event, "get_self_id", None)
    return str(getter() or "") if callable(getter) else ""


def _button_interaction(event: object) -> object | None:
    """读取 AstrBot 归一化后的按钮互动组件。"""

    getter = getattr(event, "get_button_interaction", None)
    return getter() if callable(getter) else None


def _failure_reason(code: str) -> str:
    """把平台错误分类写成固定中文，便于管理员直接处理。"""

    if code == "not_group_admin":
        return "机器人不是群管理员"
    if code == "permission_denied":
        return "机器人缺少操作权限"
    if code == "empty_response":
        return "平台未返回结果"
    return "平台请求失败"
