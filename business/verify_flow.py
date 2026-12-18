"""入群验证的启动、按钮作答、通过和退群状态转移。"""

import secrets
from typing import Protocol

from ..data.verify_store import VerifyStore
from ..entity.constants import QQ_OFFICIAL_ADAPTER
from ..entity.group_session import GroupRef
from ..entity.verification import (
    AnswerOutcome,
    MathQuestion,
    PlatformResult,
    StartOutcome,
)
from .config_values import verify_group_enabled, verify_mute_seconds
from .math_question import create_question
from .welcome_policy import pick_welcome


class VerifyGateway(Protocol):
    """验证业务需要的平台动作；QQ 和测试替身实现同一组方法。"""

    async def send_question(
        self, group: GroupRef, question: MathQuestion
    ) -> PlatformResult: ...

    async def send_welcome(self, group: GroupRef, text: str) -> PlatformResult: ...

    async def mute_member(
        self, group: GroupRef, member_id: str, seconds: int
    ) -> PlatformResult: ...

    async def unmute_member(
        self, group: GroupRef, member_id: str
    ) -> PlatformResult: ...


async def start_verification(
    store: VerifyStore,
    gateway: VerifyGateway,
    group: GroupRef,
    member_id: str,
    config: object,
    self_id: str = "",
) -> StartOutcome:
    """为新成员保存题目；先确认题目发出，再执行禁言。"""

    if not _eligible(group, member_id, self_id, config):
        return StartOutcome("ignored")
    question = create_question()
    pending = store.replace_pending(group, member_id, question)
    sent = await gateway.send_question(group, pending.question)
    if not sent.ok:
        return StartOutcome("send_failed")
    seconds = verify_mute_seconds(config)
    if seconds <= 0:
        return StartOutcome("started", prompt_sent=True)
    muted = await gateway.mute_member(group, member_id, seconds)
    if not muted.ok:
        return StartOutcome(
            "started",
            prompt_sent=True,
            mute_failed=True,
            mute_failure=muted.code,
        )
    store.set_muted(pending.pending_id, True)
    return StartOutcome("started", prompt_sent=True, muted=True)


async def answer_question(
    store: VerifyStore,
    gateway: VerifyGateway,
    group: GroupRef,
    member_id: str,
    question_id: str,
    option_index: int,
    config: object,
) -> AnswerOutcome:
    """校验点击者；只有正确选项才在解禁后关闭 pending 并欢迎。"""

    pending = store.get_active(group, member_id)
    if pending is None or pending.question.question_id != question_id:
        return AnswerOutcome("ignored")
    if option_index < 0 or option_index >= len(pending.question.options):
        return AnswerOutcome("ignored")
    if option_index != pending.question.correct_index:
        return AnswerOutcome("wrong")

    token = secrets.token_urlsafe(18)
    if not store.claim_passing(pending.pending_id, question_id, token):
        return AnswerOutcome("ignored")
    if pending.muted:
        unmuted = await gateway.unmute_member(group, member_id)
        if not unmuted.ok:
            store.release_passing(pending.pending_id, token)
            return AnswerOutcome("unmute_failed", unmuted.code)
    if not store.delete_if_passing(pending.pending_id, token):
        return AnswerOutcome("ignored")
    welcome = pick_welcome(config, group.umo)
    welcome_result = (
        await gateway.send_welcome(group, welcome) if welcome else None
    )
    if welcome_result is not None and not welcome_result.ok:
        return AnswerOutcome("welcome_failed", welcome_result.code)
    return AnswerOutcome("passed")


def clear_member_pending(
    store: VerifyStore, group: GroupRef, member_id: str
) -> bool:
    """成员退群后立即使旧题和旧按钮失效。"""

    if group.adapter != QQ_OFFICIAL_ADAPTER or not member_id:
        return False
    return store.delete_member(group, member_id)


def _eligible(
    group: GroupRef,
    member_id: str,
    self_id: str,
    config: object,
) -> bool:
    """只对已开启验证的 QQ 官方群、非空且非机器人的成员创建 pending。"""

    return bool(
        group.adapter == QQ_OFFICIAL_ADAPTER
        and verify_group_enabled(config, group.umo)
        and member_id
        and (not self_id or member_id != self_id)
    )
