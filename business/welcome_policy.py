"""验证通过后的欢迎语选择规则。"""

from ..entity.constants import WELCOME_MAX_LEN
from .config_values import global_welcome_text, welcome_group_enabled


def pick_welcome(
    config: object,
    group_umo: str,
    override: str | None = None,
) -> str:
    """空覆盖关闭欢迎语，其次看开启名单，再回落全局和默认文案。"""

    if override is not None:
        override_text = override.strip()
        if not override_text:
            return ""
    if not welcome_group_enabled(config, group_umo):
        return ""
    if override is not None:
        return override_text[:WELCOME_MAX_LEN]
    return global_welcome_text(config)
