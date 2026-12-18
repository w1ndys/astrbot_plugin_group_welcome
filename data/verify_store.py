"""验证 pending 的 SQLite 存取和原子状态切换。"""

import json
import sqlite3
import time
from pathlib import Path

from ..entity.constants import PENDING_ACTIVE, PENDING_PASSING
from ..entity.group_session import GroupRef
from ..entity.verification import MathQuestion, PendingRecord
from .db import connect, initialize


class VerifyStore:
    """保存当前待验证成员，并用操作令牌阻止重复处置。"""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        initialize(db_path)
        self.reset_interrupted_operations()

    def reset_interrupted_operations(self) -> None:
        """插件重启后把上次未完成的解禁归还为可重试的 active。"""

        with connect(self.db_path) as connection:
            connection.execute(
                """
                UPDATE verify_pending
                SET status = ?, operation_token = '', updated_at = ?
                WHERE status = ?
                """,
                (PENDING_ACTIVE, int(time.time()), PENDING_PASSING),
            )

    def replace_pending(
        self,
        group: GroupRef,
        member_id: str,
        question: MathQuestion,
        now: int | None = None,
    ) -> PendingRecord:
        """删除同成员的旧 pending，再保存新题和新的 pending ID。"""

        timestamp = int(time.time()) if now is None else now
        question_json = json.dumps(
            {
                "left": question.left,
                "operator": question.operator,
                "right": question.right,
                "options": list(question.options),
                "correct_index": question.correct_index,
            },
            separators=(",", ":"),
        )
        with connect(self.db_path) as connection:
            connection.execute(
                """
                DELETE FROM verify_pending
                WHERE platform_id = ? AND group_umo = ? AND member_id = ?
                """,
                (group.platform_id, group.umo, member_id),
            )
            cursor = connection.execute(
                """
                INSERT INTO verify_pending (
                    platform_id, adapter, group_id, group_umo, member_id,
                    question_id, question_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group.platform_id,
                    group.adapter,
                    group.group_id,
                    group.umo,
                    member_id,
                    question.question_id,
                    question_json,
                    PENDING_ACTIVE,
                    timestamp,
                    timestamp,
                ),
            )
            pending_id = int(cursor.lastrowid)
        return PendingRecord(
            pending_id=pending_id,
            group=group,
            member_id=member_id,
            question=question,
            status=PENDING_ACTIVE,
            muted=False,
        )

    def get_active(
        self, group: GroupRef, member_id: str
    ) -> PendingRecord | None:
        """只返回仍可作答的 pending；正在处置的记录不再接受点击。"""

        with connect(self.db_path) as connection:
            row = connection.execute(
                """
                SELECT * FROM verify_pending
                WHERE platform_id = ? AND group_umo = ?
                  AND member_id = ? AND status = ?
                """,
                (group.platform_id, group.umo, member_id, PENDING_ACTIVE),
            ).fetchone()
        if row is None:
            return None
        return _pending_from_row(row)

    def claim_passing(
        self, pending_id: int, question_id: str, token: str
    ) -> bool:
        """把 active 原子切到 passing；只有一个点击能取得操作权。"""

        with connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE verify_pending
                SET status = ?, operation_token = ?, updated_at = ?
                WHERE id = ? AND question_id = ? AND status = ?
                """,
                (
                    PENDING_PASSING,
                    token,
                    int(time.time()),
                    pending_id,
                    question_id,
                    PENDING_ACTIVE,
                ),
            )
        return cursor.rowcount == 1

    def release_passing(self, pending_id: int, token: str) -> bool:
        """平台解禁失败时，仅归还仍属于本次操作的状态。"""

        with connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE verify_pending
                SET status = ?, operation_token = '', updated_at = ?
                WHERE id = ? AND status = ? AND operation_token = ?
                """,
                (
                    PENDING_ACTIVE,
                    int(time.time()),
                    pending_id,
                    PENDING_PASSING,
                    token,
                ),
            )
        return cursor.rowcount == 1

    def set_muted(self, pending_id: int, muted: bool) -> bool:
        """记录禁言是否确认成功，答对时据此决定是否调用解禁。"""

        with connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE verify_pending
                SET muted = ?, updated_at = ?
                WHERE id = ?
                """,
                (int(muted), int(time.time()), pending_id),
            )
        return cursor.rowcount == 1

    def delete_if_passing(self, pending_id: int, token: str) -> bool:
        """解禁成功后关闭 pending；退群先删除时返回 False 以阻止欢迎语。"""

        with connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                DELETE FROM verify_pending
                WHERE id = ? AND status = ? AND operation_token = ?
                """,
                (pending_id, PENDING_PASSING, token),
            )
        return cursor.rowcount == 1

    def delete_member(self, group: GroupRef, member_id: str) -> bool:
        """退群或重新入群前移除该成员当前全部 pending 状态。"""

        with connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                DELETE FROM verify_pending
                WHERE platform_id = ? AND group_umo = ? AND member_id = ?
                """,
                (group.platform_id, group.umo, member_id),
            )
        return cursor.rowcount > 0


def _pending_from_row(row: sqlite3.Row) -> PendingRecord:
    """把数据库行还原为业务对象，不让入口接触 JSON 编码。"""

    payload = json.loads(row["question_json"])
    question = MathQuestion(
        question_id=str(row["question_id"]),
        left=int(payload["left"]),
        operator=str(payload["operator"]),
        right=int(payload["right"]),
        options=tuple(int(value) for value in payload["options"]),
        correct_index=int(payload["correct_index"]),
    )
    group = GroupRef(
        platform_id=str(row["platform_id"]),
        adapter=str(row["adapter"]),
        group_id=str(row["group_id"]),
        umo=str(row["group_umo"]),
    )
    return PendingRecord(
        pending_id=int(row["id"]),
        group=group,
        member_id=str(row["member_id"]),
        question=question,
        status=str(row["status"]),
        muted=bool(row["muted"]),
    )
