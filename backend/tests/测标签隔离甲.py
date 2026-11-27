"""失败测甲：敏感租约仍从普通口出队，首红落下（租约服务侧）。

骨签：敏感租约禁止混排普通口。
夹具键：敏感混排。
"""
import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["数据目录"] = _tmp
os.environ["夹具目录"] = str(Path(__file__).resolve().parents[2] / "fixtures")
os.environ["会话密钥"] = "test-lease-key"

import pytest
from fastapi.testclient import TestClient

from app import seed
from app.factory import create_app
from app.services import 夹具, 续约, 回收, 说明, 租约


def setup_module():
    seed.初始化库()
    夹具.批量申领("敏感混排")


def test_申领夹具带敏感指纹():
    s = 说明.租约一条("ls-mix-sensitive")
    n = 说明.租约一条("ls-mix-normal")
    assert s is not None and n is not None
    assert s["敏感"] == 1
    assert n["敏感"] == 0
    assert s["标签指纹"] and s["标签指纹"] != n.get("标签指纹", "")


def test_敏感租约走隔离口出队():
    rep = 续约.出队心跳(
        {"租约号": "ls-mix-sensitive", "队列": "隔离", "延长分钟": 10}
    )
    assert rep["结果"] == "成功"
    assert rep["出队口"] == "隔离"
    隔离口 = [
        x for x in 说明.切流账册列表(队列="隔离")
        if x["租约号"] == "ls-mix-sensitive" and x["链路"] == "续约心跳"
    ]
    assert 隔离口, "敏感租约必须在隔离口账册留痕"
    普通口 = [
        x for x in 说明.切流账册列表(队列="普通")
        if x["租约号"] == "ls-mix-sensitive"
    ]
    assert not 普通口, "敏感租约不得从普通口出队"


def test_敏感租约混排普通口被拒回刷():
    with pytest.raises(ValueError) as ei:
        续约.出队心跳(
            {"租约号": "ls-mix-sensitive", "队列": "普通", "延长分钟": 10}
        )
    assert "混排" in str(ei.value)
    拒 = [
        x for x in 说明.混排拒回刷列表()
        if x["租约号"] == "ls-mix-sensitive" and x["申请队列"] == "普通"
    ]
    assert 拒 and 拒[-1]["裁定"] == "混排已拒"
    assert 说明.租约一条("ls-mix-sensitive")["续约次数"] == 1, "拒回刷不得生效续约"


def test_普通租约不占隔离口():
    rep = 续约.出队心跳(
        {"租约号": "ls-mix-normal", "队列": "普通", "延长分钟": 10}
    )
    assert rep["结果"] == "成功"
    assert rep["出队口"] == "普通"
    混入隔离 = [
        x for x in 说明.切流账册列表(队列="隔离")
        if x["租约号"] == "ls-mix-normal"
    ]
    assert not 混入隔离, "普通租约不得混入隔离口"


def test_敏感回收匣走隔离确认():
    回收.入匣({"租约号": "ls-mix-sensitive", "原因": "到期未续"})
    匣 = [r for r in 说明.回收列表() if r["租约号"] == "ls-mix-sensitive"][0]
    assert 匣["敏感"] == 1
    with pytest.raises(ValueError):
        回收.出队确认({"回收号": 匣["回收号"], "队列": "普通"})
    done = 回收.出队确认({"回收号": 匣["回收号"], "队列": "隔离"})
    assert done["出队口"] == "隔离"
    隔离回收 = [
        x for x in 说明.切流账册列表(队列="隔离")
        if x["租约号"] == "ls-mix-sensitive" and x["链路"] == "回收匣"
    ]
    assert 隔离回收


def test_api_混排请求被拒(client=None):
    client = TestClient(create_app())
    client.post("/api/登录", json={"账号": "admin", "密码": "123456"})
    租约.申领(
        {
            "租约号": "ls-api-sensitive",
            "池键": "pool-compute",
            "租户": "api-team",
            "租期分钟": 30,
            "敏感": True,
        }
    )
    r = client.post(
        "/api/心跳/出队",
        json={"租约号": "ls-api-sensitive", "队列": "普通"},
    )
    assert r.status_code == 400
    assert "混排" in r.json()["错误"]
    r2 = client.post(
        "/api/心跳/出队",
        json={"租约号": "ls-api-sensitive", "队列": "隔离"},
    )
    assert r2.status_code == 200
    assert r2.json()["出队口"] == "隔离"
