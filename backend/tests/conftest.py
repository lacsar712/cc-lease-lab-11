import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_FIXTURES = ROOT.parent / "fixtures"


@pytest.fixture(scope="module", autouse=True)
def _模块独立库():
    """每个测试模块一个独立 SQLite 目录，避免固定租约号跨模块撞库与状态串扰。"""
    旧库 = os.environ.get("数据目录")
    旧夹具 = os.environ.get("夹具目录")
    os.environ["数据目录"] = tempfile.mkdtemp(prefix="lease-module-")
    os.environ["夹具目录"] = str(_FIXTURES)
    os.environ.setdefault("会话密钥", "test-lease-key")
    from app import seed

    seed.初始化库()
    try:
        yield
    finally:
        if 旧库 is None:
            os.environ.pop("数据目录", None)
        else:
            os.environ["数据目录"] = 旧库
        if 旧夹具 is None:
            os.environ.pop("夹具目录", None)
        else:
            os.environ["夹具目录"] = 旧夹具
