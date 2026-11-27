import os
import sqlite3
from pathlib import Path

_默认数据目录 = Path(__file__).resolve().parent.parent / "data"
_默认夹具目录 = Path(__file__).resolve().parent.parent.parent / "fixtures"


def 数据目录() -> Path:
    return Path(os.environ.get("数据目录", _默认数据目录))


def 夹具目录() -> Path:
    return Path(os.environ.get("夹具目录", _默认夹具目录))


def 连接() -> sqlite3.Connection:
    目录 = 数据目录()
    目录.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(目录 / "租约台.db", check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 30000")
    except sqlite3.OperationalError:
        pass
    return conn