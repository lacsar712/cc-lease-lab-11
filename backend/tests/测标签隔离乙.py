"""失败测乙：互证把混排影子误标成已隔离，次红落下（列表/互证服务侧）。

读边分叉：敏感口列表、普通口列表、互证各走各的读集合，不得串轨。
混排影子只进只读归档，互证只读它，不得把它算作已隔离。
"""
import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["数据目录"] = _tmp
os.environ["夹具目录"] = str(Path(__file__).resolve().parents[2] / "fixtures")
os.environ["会话密钥"] = "test-lease-key"

from app import seed
from app.services import 互证, 夹具, 续约, 说明


def setup_module():
    seed.初始化库()
    夹具.批量申领("敏感混排")
    # 制造一次混排尝试：敏感租约塞普通口，必须被拒并落入影子归档
    try:
        续约.出队心跳(
            {"租约号": "ls-mix-sensitive", "队列": "普通", "延长分钟": 10}
        )
    except ValueError:
        pass
    # 正常两路各出队一次
    续约.出队心跳(
        {"租约号": "ls-mix-sensitive", "队列": "隔离", "延长分钟": 10}
    )
    续约.出队心跳(
        {"租约号": "ls-mix-normal", "队列": "普通", "延长分钟": 10}
    )


def test_敏感口与普通口列表读集合分叉():
    隔离 = 说明.租约列表(队列="隔离")
    普通 = 说明.租约列表(队列="普通")
    隔离号 = {r["租约号"] for r in 隔离}
    普通号 = {r["租约号"] for r in 普通}
    assert "ls-mix-sensitive" in 隔离号
    assert "ls-mix-normal" in 普通号
    assert 隔离号.isdisjoint(普通号), "敏感口列表与普通口列表不得混排"
    assert all(r["敏感"] == 1 for r in 隔离)
    assert all(r["敏感"] == 0 for r in 普通)
    全 = {r["租约号"] for r in 说明.租约列表()}
    assert 隔离号 | 普通号 <= 全


def test_详情带标签指纹与队列归属():
    s = 说明.租约一条("ls-mix-sensitive")
    n = 说明.租约一条("ls-mix-normal")
    assert s["敏感"] == 1 and s["队列"] == "隔离" and s["标签指纹"]
    assert n["敏感"] == 0 and n["队列"] == "普通"
    assert s["标签指纹"] != n["标签指纹"]


def test_混排影子只读归档不被互证算作隔离():
    影子 = 说明.混排影子列表()
    assert 影子, "被拒的混排尝试必须留影子"
    row = [x for x in 影子 if x["租约号"] == "ls-mix-sensitive"][0]
    assert row["归档标记"] == "混排影子-只读归档"
    assert row["申请队列"] == "普通"

    before = {(x["编号"], x["归档标记"]) for x in 说明.混排影子列表()}
    rep = 互证.跑一次()
    after = {(x["编号"], x["归档标记"]) for x in 说明.混排影子列表()}
    assert before == after, "互证只读影子，不得改写影子归档"

    assert rep["混排影子数"] == len(影子)
    assert rep["混排拒回刷数"] >= 1
    # 关键断言：影子里的租约不得被计入隔离口生效数
    隔离账 = [
        x for x in 说明.切流账册列表(队列="隔离")
        if x["租约号"] == "ls-mix-sensitive"
    ]
    assert all(x["结果"] == "成功" for x in 隔离账)
    assert rep["隔离口数"] == len(说明.租约列表(队列="隔离"))
    assert rep["普通口数"] == len(说明.租约列表(队列="普通"))


def test_互证报告带分轨计数且不串轨():
    rep = 互证.跑一次()
    for k in ("隔离口数", "普通口数", "混排拒回刷数", "混排影子数"):
        assert k in rep
    报告 = 说明.互证列表()[0]
    assert 报告["隔离口数"] == rep["隔离口数"]
    assert 报告["普通口数"] == rep["普通口数"]
    assert rep["隔离口数"] >= 1 and rep["普通口数"] >= 1

    # 切流账册自身也不得串轨
    for x in 说明.切流账册列表(队列="隔离"):
        assert x["队列"] == "隔离" and x["出队口"] == "隔离"
    for x in 说明.切流账册列表(队列="普通"):
        assert x["队列"] == "普通" and x["出队口"] == "普通"
