"""群会话对象：保存路由字段和稳定的完整 UMO。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class GroupRef:
    """一个群在插件内的稳定身份，同时保留协议所需的原始群标识。"""

    platform_id: str
    adapter: str
    group_id: str
    umo: str
