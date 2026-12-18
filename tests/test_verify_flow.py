"""W1 主路径和失败边界：先出题后禁言，答对才解禁并欢迎。"""

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from astrbot_plugin_group_welcome.business.verify_flow import (
    answer_question,
    clear_member_pending,
    start_verification,
)
from astrbot_plugin_group_welcome.data.verify_store import VerifyStore
from astrbot_plugin_group_welcome.entity.verification import PlatformResult
from fakes import FakeGateway, group, question


class VerifyFlowTest(unittest.IsolatedAsyncioTestCase):
    """不依赖 AstrBot 或真实 QQ 的完整业务状态测试。"""

    async def asyncSetUp(self) -> None:
        """为每个用例建立独立数据库和可控平台替身。"""

        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = VerifyStore(Path(self.temporary.name) / "welcome.db")
        self.gateway = FakeGateway()
        self.group = group()
        self.config = {
            "verify_groups": [self.group.umo],
            "welcome_groups": [self.group.umo],
            "welcome_text": "欢迎新成员",
            "verify_mute_seconds": 2592000,
        }

    async def test_start_sends_prompt_before_muting(self) -> None:
        """成功启动时平台动作顺序是先发题再禁言，并留下 active pending。"""

        outcome = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            self.config,
        )

        self.assertEqual(outcome.status, "started")
        self.assertTrue(outcome.prompt_sent)
        self.assertTrue(outcome.muted)
        self.assertEqual(
            [name for name, _ in self.gateway.calls],
            ["send_question", "mute"],
        )
        pending = self.store.get_active(self.group, "member-a")
        self.assertIsNotNone(pending)

    async def test_disabled_group_or_self_does_not_write(self) -> None:
        """未开启群和机器人自己不产生 pending 或平台动作。"""

        disabled = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            {"verify_groups": []},
        )
        self_bot = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "self",
            self.config,
            self_id="self",
        )

        self.assertEqual(disabled.status, "ignored")
        self.assertEqual(self_bot.status, "ignored")
        self.assertIsNone(self.store.get_active(self.group, "member-a"))
        self.assertEqual(self.gateway.calls, [])

    async def test_prompt_failure_never_mutes(self) -> None:
        """首次题目未确认发送时不调用禁言，但保留可重试的 pending。"""

        self.gateway.question_result = PlatformResult(False, "failed")
        outcome = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            self.config,
        )

        self.assertEqual(outcome.status, "send_failed")
        self.assertFalse(outcome.prompt_sent)
        self.assertEqual([name for name, _ in self.gateway.calls], ["send_question"])
        self.assertIsNotNone(self.store.get_active(self.group, "member-a"))

    async def test_mute_failure_keeps_member_able_to_answer(self) -> None:
        """禁言失败只标记失败，不关闭 pending 或浏览器端题目。"""

        self.gateway.mute_result = PlatformResult(False, "not_group_admin")
        outcome = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            self.config,
        )

        self.assertEqual(outcome.status, "started")
        self.assertTrue(outcome.prompt_sent)
        self.assertFalse(outcome.muted)
        self.assertTrue(outcome.mute_failed)
        self.assertEqual(outcome.mute_failure, "not_group_admin")
        pending = self.store.get_active(self.group, "member-a")
        self.assertIsNotNone(pending)

        answer = await answer_question(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            pending.question.question_id,
            pending.question.correct_index,
            self.config,
        )
        self.assertEqual(answer.status, "passed")
        self.assertNotIn("unmute", [name for name, _ in self.gateway.calls])

    async def test_zero_mute_seconds_skips_mute_call(self) -> None:
        """配置为 0 时仍验证，但不请求禁言。"""

        self.config["verify_mute_seconds"] = 0
        outcome = await start_verification(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            self.config,
        )

        self.assertEqual(outcome.status, "started")
        self.assertFalse(outcome.muted)
        self.assertEqual([name for name, _ in self.gateway.calls], ["send_question"])

    async def test_wrong_other_member_and_old_question_are_silent(self) -> None:
        """错误答案、同群其他成员和旧题号均不调用平台动作。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.assertEqual(
            (
                await answer_question(
                    self.store,
                    self.gateway,
                    self.group,
                    "member-a",
                    "current",
                    0,
                    self.config,
                )
            ).status,
            "wrong",
        )
        self.assertEqual(
            (
                await answer_question(
                    self.store,
                    self.gateway,
                    self.group,
                    "member-b",
                    "current",
                    pending.question.correct_index,
                    self.config,
                )
            ).status,
            "ignored",
        )
        self.assertEqual(
            (
                await answer_question(
                    self.store,
                    self.gateway,
                    self.group,
                    "member-a",
                    "old",
                    pending.question.correct_index,
                    self.config,
                )
            ).status,
            "ignored",
        )
        self.assertEqual(self.gateway.calls, [])
        self.assertIsNotNone(self.store.get_active(self.group, "member-a"))

    async def test_correct_answer_unmutes_closes_then_welcomes(self) -> None:
        """正确答案按解禁、关闭、欢迎的顺序执行，最后不再有 pending。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.store.set_muted(pending.pending_id, True)
        outcome = await answer_question(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            "current",
            pending.question.correct_index,
            self.config,
        )

        self.assertEqual(outcome.status, "passed")
        self.assertEqual(
            self.gateway.calls,
            [("unmute", "member-a"), ("welcome", "欢迎新成员")],
        )
        self.assertIsNone(self.store.get_active(self.group, "member-a"))

    async def test_unmute_failure_restores_pending_without_welcome(self) -> None:
        """解禁失败必须恢复可重试状态，不能提前欢迎。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.store.set_muted(pending.pending_id, True)
        self.gateway.unmute_result = PlatformResult(False, "failed")
        outcome = await answer_question(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            "current",
            pending.question.correct_index,
            self.config,
        )

        self.assertEqual(outcome.status, "unmute_failed")
        self.assertEqual([name for name, _ in self.gateway.calls], ["unmute"])
        self.assertIsNotNone(self.store.get_active(self.group, "member-a"))
        self.assertNotIn("welcome", [name for name, _ in self.gateway.calls])

    async def test_concurrent_correct_clicks_have_single_winner(self) -> None:
        """同一 pending 的两个正确点击只有一个能执行解禁和欢迎。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.store.set_muted(pending.pending_id, True)
        self.gateway.block_unmute = True
        first = asyncio.create_task(
            answer_question(
                self.store,
                self.gateway,
                self.group,
                "member-a",
                "current",
                pending.question.correct_index,
                self.config,
            )
        )
        await self.gateway.unmute_started.wait()
        second = await answer_question(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            "current",
            pending.question.correct_index,
            self.config,
        )
        self.gateway.unmute_release.set()
        first_outcome = await first

        self.assertEqual(second.status, "ignored")
        self.assertEqual(first_outcome.status, "passed")
        self.assertEqual(
            [name for name, _ in self.gateway.calls],
            ["unmute", "welcome"],
        )

    async def test_leave_during_unmute_prevents_welcome(self) -> None:
        """解禁在途时退群会删 pending，后续完成不得再发欢迎语。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.store.set_muted(pending.pending_id, True)
        self.gateway.block_unmute = True
        task = asyncio.create_task(
            answer_question(
                self.store,
                self.gateway,
                self.group,
                "member-a",
                "current",
                pending.question.correct_index,
                self.config,
            )
        )
        await self.gateway.unmute_started.wait()
        self.assertTrue(clear_member_pending(self.store, self.group, "member-a"))
        self.gateway.unmute_release.set()
        outcome = await task

        self.assertEqual(outcome.status, "ignored")
        self.assertEqual([name for name, _ in self.gateway.calls], ["unmute"])

    async def test_welcome_failure_does_not_restore_pending(self) -> None:
        """欢迎语发送失败时验证事实仍是已通过，但日志可看到失败结果。"""

        pending = self.store.replace_pending(
            self.group,
            "member-a",
            question("current"),
        )
        self.store.set_muted(pending.pending_id, True)
        self.gateway.welcome_result = PlatformResult(False, "failed")
        outcome = await answer_question(
            self.store,
            self.gateway,
            self.group,
            "member-a",
            "current",
            pending.question.correct_index,
            self.config,
        )

        self.assertEqual(outcome.status, "welcome_failed")
        self.assertIsNone(self.store.get_active(self.group, "member-a"))


if __name__ == "__main__":
    unittest.main()
