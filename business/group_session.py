"""从宿主事件解析规范群 UMO，不截取已隔离的会话字符串。"""

from collections.abc import Callable

from ..entity.group_session import GroupRef


def resolve_group_ref(
    event: object,
    session_builder: Callable[[str, str], object],
) -> GroupRef | None:
    """用平台元数据 ID 和适配器原始群 ID 构造完整、稳定的群会话 ID。"""

    platform_id = _event_text(event, "get_platform_id")
    adapter = _event_text(event, "get_platform_name")
    group_id = _event_text(event, "get_group_id")
    if not platform_id or not adapter or not group_id:
        return None
    try:
        session = session_builder(platform_id, group_id)
    except (TypeError, ValueError):
        return None
    umo = str(session or "").strip()
    if not umo:
        return None
    return GroupRef(
        platform_id=platform_id,
        adapter=adapter,
        group_id=group_id,
        umo=umo,
    )


def _event_text(event: object, method_name: str) -> str:
    """安全调用事件提供的原始标识读取方法。"""

    getter = getattr(event, method_name, None)
    if not callable(getter):
        return ""
    try:
        value = getter()
    except (TypeError, ValueError):
        return ""
    return str(value or "").strip()
