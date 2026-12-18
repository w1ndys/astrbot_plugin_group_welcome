"""从插件配置读取验证和欢迎需要的值。"""

from ..entity.constants import (
    CFG_VERIFY_MUTE_SECONDS,
    CFG_WELCOME_GROUPS,
    CFG_WELCOME_TEXT,
    CFG_VERIFY_GROUPS,
    DEFAULT_VERIFY_MUTE_SECONDS,
    DEFAULT_WELCOME_TEXT,
    MAX_VERIFY_MUTE_SECONDS,
    WELCOME_MAX_LEN,
)


def _raw(config: object, key: str) -> object:
    """兼容 AstrBotConfig 和测试用字典，取不到时返回 None。"""

    getter = getattr(config, "get", None)
    if not callable(getter):
        return None
    return getter(key)


def group_list(config: object, key: str) -> tuple[str, ...]:
    """读取规范群 UMO 名单，去掉空项并保持首次出现的顺序。"""

    value = _raw(config, key)
    if not isinstance(value, (list, tuple)):
        return ()
    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return tuple(result)


def verify_group_enabled(config: object, group_umo: str) -> bool:
    """验证按群开启，空名单即关闭。"""

    return group_umo in group_list(config, CFG_VERIFY_GROUPS)


def welcome_group_enabled(config: object, group_umo: str) -> bool:
    """欢迎语按群开启，空名单即关闭。"""

    return group_umo in group_list(config, CFG_WELCOME_GROUPS)


def verify_mute_seconds(config: object) -> int:
    """读取禁言秒数；缺省值和异常值回到 30 天，平台上限为 30 天。"""

    value = _raw(config, CFG_VERIFY_MUTE_SECONDS)
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        return DEFAULT_VERIFY_MUTE_SECONDS
    if seconds <= 0:
        return 0
    return min(seconds, MAX_VERIFY_MUTE_SECONDS)


def global_welcome_text(config: object) -> str:
    """读取当前全局欢迎语，并限制为现有业务上限。"""

    value = _raw(config, CFG_WELCOME_TEXT)
    text = value.strip() if isinstance(value, str) else ""
    if not text:
        return DEFAULT_WELCOME_TEXT
    return text[:WELCOME_MAX_LEN]
