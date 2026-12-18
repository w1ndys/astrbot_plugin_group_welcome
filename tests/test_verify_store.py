"""pending 的替换、条件领取和关闭必须避免重复处置。"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from astrbot_plugin_group_welcome.data.verify_store import VerifyStore
from fakes import group, question


class VerifyStoreTest(unittest.TestCase):
    """用临时数据库验证 W1 的持久化和原子操作权。"""

    def setUp(self) -> None:
        """每个测试使用独立临时数据库。"""

        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = VerifyStore(Path(self.temporary.name) / "welcome.db")
        self.group = group()

    def test_replace_pending_invalidates_old_question(self) -> None:
        """同一成员重新入群后只保留新题，旧题号查不到。"""

        first = self.store.replace_pending(
            self.group,
            "member",
            question("old"),
            now=100,
        )
        second = self.store.replace_pending(
            self.group,
            "member",
            question("new"),
            now=101,
        )

        active = self.store.get_active(self.group, "member")
        self.assertEqual(active.pending_id, second.pending_id)
        self.assertEqual(active.question.question_id, "new")
        self.assertGreater(second.pending_id, first.pending_id)

    def test_claim_release_and_complete_are_token_guarded(self) -> None:
        """只有当前令牌能关闭；解禁失败可归还 active 再重试。"""

        pending = self.store.replace_pending(
            self.group,
            "member",
            question(),
            now=100,
        )
        self.assertTrue(
            self.store.claim_passing(pending.pending_id, "question-1", "token-1")
        )
        self.assertIsNone(self.store.get_active(self.group, "member"))
        self.assertFalse(
            self.store.claim_passing(pending.pending_id, "question-1", "token-2")
        )
        self.assertFalse(
            self.store.delete_if_passing(pending.pending_id, "wrong-token")
        )

        self.assertTrue(self.store.release_passing(pending.pending_id, "token-1"))
        self.assertIsNotNone(self.store.get_active(self.group, "member"))
        self.assertTrue(
            self.store.claim_passing(pending.pending_id, "question-1", "token-2")
        )
        self.assertTrue(
            self.store.delete_if_passing(pending.pending_id, "token-2")
        )
        self.assertIsNone(self.store.get_active(self.group, "member"))

    def test_leave_deletes_record_even_if_operation_is_in_progress(self) -> None:
        """退群清理删除整行，使正在解禁的旧操作不能发送欢迎语。"""

        pending = self.store.replace_pending(
            self.group,
            "member",
            question(),
            now=100,
        )
        self.assertTrue(
            self.store.claim_passing(pending.pending_id, "question-1", "token")
        )
        self.assertTrue(self.store.delete_member(self.group, "member"))
        self.assertFalse(self.store.delete_if_passing(pending.pending_id, "token"))

    def test_restart_returns_interrupted_pass_to_active(self) -> None:
        """进程中断时处于 passing 的记录可在新实例启动后再次作答。"""

        pending = self.store.replace_pending(
            self.group,
            "member",
            question(),
            now=100,
        )
        self.assertTrue(
            self.store.claim_passing(pending.pending_id, "question-1", "token")
        )

        restarted = VerifyStore(self.store.db_path)

        active = restarted.get_active(self.group, "member")
        self.assertIsNotNone(active)
        self.assertEqual(active.status, "active")


if __name__ == "__main__":
    unittest.main()
