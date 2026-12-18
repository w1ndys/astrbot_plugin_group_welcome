"""QQ 按钮回调的短时去重和题目 ID 读取。"""

import json
import time
from collections import OrderedDict
from collections.abc import Callable


class CallbackGuard:
    """适配器可能重复分发同一 interaction，短时记住已接收的回调。"""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        ttl_seconds: float = 600,
        max_items: int = 2048,
    ) -> None:
        self._clock = clock
        self._ttl = ttl_seconds
        self._max_items = max_items
        self._seen: OrderedDict[str, float] = OrderedDict()

    def accept(self, key: str) -> bool:
        """首次见到返回 True；TTL 内的重复回调返回 False。"""

        if not key:
            return True
        now = self._clock()
        self._prune(now)
        if key in self._seen:
            return False
        self._seen[key] = now + self._ttl
        while len(self._seen) > self._max_items:
            self._seen.popitem(last=False)
        return True

    def _prune(self, now: float) -> None:
        """清掉已过期的键，避免长期运行后持续占用内存。"""

        while self._seen:
            _, expires_at = next(iter(self._seen.items()))
            if expires_at > now:
                return
            self._seen.popitem(last=False)


def question_id_from_data(data: object) -> str:
    """从原生 QQ 回调数据或 AstrBot 字典中读取题目 ID。"""

    payload = data
    if isinstance(data, str):
        try:
            payload = json.loads(data)
        except (TypeError, ValueError):
            return ""
    if not isinstance(payload, dict):
        return ""
    question_id = payload.get("q")
    return question_id.strip() if isinstance(question_id, str) else ""
