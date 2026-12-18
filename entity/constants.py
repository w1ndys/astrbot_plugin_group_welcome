"""欢迎插件在 W1 使用的固定值。"""

PLUGIN_NAME = "astrbot_plugin_group_welcome"
DB_FILE_NAME = "group_welcome.db"

CFG_WELCOME_GROUPS = "welcome_groups"
CFG_VERIFY_GROUPS = "verify_groups"
CFG_WELCOME_TEXT = "welcome_text"
CFG_VERIFY_MUTE_SECONDS = "verify_mute_seconds"

DEFAULT_WELCOME_TEXT = "欢迎入群~"
DEFAULT_VERIFY_MUTE_SECONDS = 2592000
MAX_VERIFY_MUTE_SECONDS = 2592000
WELCOME_MAX_LEN = 500

QQ_OFFICIAL_ADAPTER = "qq_official"
PENDING_ACTIVE = "active"
PENDING_PASSING = "passing"

ANSWER_BUTTON_PREFIX = "astrbot_plugin_group_welcome:answer:"
ANSWER_BUTTON_IDS = tuple(
    f"{ANSWER_BUTTON_PREFIX}{index}" for index in range(3)
)
