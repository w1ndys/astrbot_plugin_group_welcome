"""生成 0–100 的加减验证题和三个互异选项。"""

import secrets
from typing import Protocol

from ..entity.verification import MathQuestion


class _RandomSource(Protocol):
    """题目生成只需要随机源的选择、抽样和洗牌能力。"""

    def choice(self, sequence: object) -> object: ...

    def randint(self, start: int, end: int) -> int: ...

    def sample(self, population: object, count: int) -> list[int]: ...

    def shuffle(self, values: list[object]) -> None: ...


def create_question(
    rng: _RandomSource | None = None,
    question_id: str | None = None,
) -> MathQuestion:
    """生成一道两数加减题，错误选项也限制在 0–100。"""

    source = rng or secrets.SystemRandom()
    operator, left, right, answer = _make_expression(source)
    chosen: list[object] = [answer]
    chosen.extend(source.sample([n for n in range(101) if n != answer], 2))
    source.shuffle(chosen)
    options = tuple(int(value) for value in chosen)
    return MathQuestion(
        question_id=question_id or secrets.token_urlsafe(12),
        left=left,
        operator=operator,
        right=right,
        options=(options[0], options[1], options[2]),
        correct_index=options.index(answer),
    )


def _make_expression(source: _RandomSource) -> tuple[str, int, int, int]:
    """生成操作数和结果均在 0–100 的加法或非负减法。"""

    if bool(source.randint(0, 1)):
        left = source.randint(0, 100)
        right = source.randint(0, 100 - left)
        return "+", left, right, left + right
    right = source.randint(0, 100)
    answer = source.randint(0, 100 - right)
    return "-", right + answer, right, answer
