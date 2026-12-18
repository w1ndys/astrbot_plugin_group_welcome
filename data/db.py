"""欢迎插件 SQLite 的连接和建表入口。"""

import sqlite3
from pathlib import Path


def connect(db_path: Path) -> sqlite3.Connection:
    """打开插件自己的数据库，并让查询返回可按列名读取的行。"""

    connection = sqlite3.connect(db_path, timeout=5)
    connection.row_factory = sqlite3.Row
    return connection


def initialize(db_path: Path) -> None:
    """首次启动时创建 W1 所需的 pending 表。"""

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS verify_pending (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_id TEXT NOT NULL,
                adapter TEXT NOT NULL,
                group_id TEXT NOT NULL,
                group_umo TEXT NOT NULL,
                member_id TEXT NOT NULL,
                question_id TEXT NOT NULL,
                question_json TEXT NOT NULL,
                status TEXT NOT NULL,
                operation_token TEXT NOT NULL DEFAULT '',
                muted INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                UNIQUE (platform_id, group_umo, member_id)
            )
            """
        )
