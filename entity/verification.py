"""验证流程的数据形状。"""

from dataclasses import dataclass

from .group_session import GroupRef


@dataclass(frozen=True)
class MathQuestion:
    """一道 QQ 官方入群验证题，正确答案不会发给客户端。"""

    question_id: str
    left: int
    operator: str
    right: int
    options: tuple[int, int, int]
    correct_index: int

    @property
    def expression(self) -> str:
        """返回展示给成员的算式。"""

        return f"{self.left} {self.operator} {self.right} = ?"


@dataclass(frozen=True)
class PendingRecord:
    """当前待验证成员及其题目。"""

    pending_id: int
    group: GroupRef
    member_id: str
    question: MathQuestion
    status: str
    muted: bool = False


@dataclass(frozen=True)
class PlatformResult:
    """平台动作结果；只有明确确认的成功才把 ok 设为 True。"""

    ok: bool
    code: str


@dataclass(frozen=True)
class StartOutcome:
    """入群验证启动后的可观察结果。"""

    status: str
    prompt_sent: bool = False
    muted: bool = False
    mute_failed: bool = False
    mute_failure: str = ""


@dataclass(frozen=True)
class AnswerOutcome:
    """一次按钮作答的结果，不携带题目或成员敏感数据。"""

    status: str
    failure: str = ""
