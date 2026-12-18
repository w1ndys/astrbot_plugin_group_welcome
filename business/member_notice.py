"""只识别 W1 需要的群成员加入和退出通知。"""


def is_group_member_add(event: object) -> bool:
    """判断事件是否为适配器统一后的入群通知。"""

    return _notice_type(event) == "group_increase"


def is_group_member_remove(event: object) -> bool:
    """判断事件是否为适配器统一后的退群通知。"""

    return _notice_type(event) == "group_decrease"


def _notice_type(event: object) -> str:
    """读取 raw notice，兼容映射和属性两种形态。"""

    message_obj = getattr(event, "message_obj", None)
    raw = getattr(message_obj, "raw_message", None)
    if raw is None:
        return ""
    getter = getattr(raw, "get", None)
    if callable(getter):
        return str(getter("notice_type") or "")
    return str(getattr(raw, "notice_type", "") or "")
