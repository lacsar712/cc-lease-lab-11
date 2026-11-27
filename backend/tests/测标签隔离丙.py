"""争用失败测丙：敏感与普通并塞互盖，混排争用支见红。

两路并发把敏感与普通塞进同一出队口：
- 普通口同时收敏感(应拒)与普通(应放)
- 隔离口同时收敏感(应放)与普通(应拒)
裁定必须在锁内完成，标签不得互盖，账册不得串轨。
"""
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["数据目录"] = _tmp
os.environ["夹具目录"] = str(Path(__file__).resolve().parents[2] / "fixtures")
os.environ["会话密钥"] = "test-lease-key"

import pytest

from app import seed
from app.services import 回收, 续约, 说明, 租约

敏感号 = [f"ls-race-s-{i}" for i in range(6)]
普通号 = [f"ls-race-n-{i}" for i in range(6)]


def setup_module():
    seed.初始化库()
    for lid in 敏感号:
        租约.申领(
            {
                "租约号": lid,
                "池键": "pool-compute",
                "租户": "race-sensitive",
                "租期分钟": 120,
                "敏感": True,
            }
        )
    for lid in 普通号:
        租约.申领(
            {
                "租约号": lid,
                "池键": "pool-storage",
                "租户": "race-normal",
                "租期分钟": 120,
                "敏感": False,
            }
        )


def test_并发混塞同一出队口不串轨():
    指纹前 = {r["租约号"]: r["标签指纹"] for r in 说明.租约列表()}
    标记前 = {r["租约号"]: r["敏感"] for r in 说明.租约列表()}
    barrier = threading.Barrier(len(敏感号) * 2 + len(普通号) * 2)
    任务 = []

    def 冲(租约号, 队列, 应拒):
        barrier.wait()
        try:
            续约.出队心跳(
                {"租约号": 租约号, "队列": 队列, "延长分钟": 5}
            )
            return (租约号, 队列, "放")
        except ValueError:
            return (租约号, 队列, "拒")

    # 每个租约各从两口冲一次：一口应放、一口应拒
    for lid in 敏感号:
        任务.append((lid, "普通", "拒"))
        任务.append((lid, "隔离", "放"))
    for lid in 普通号:
        任务.append((lid, "隔离", "拒"))
        任务.append((lid, "普通", "放"))

    with ThreadPoolExecutor(max_workers=len(任务)) as ex:
        结果 = list(ex.map(lambda t: 冲(*t), 任务))

    裁定 = {(lid, q): verdict for lid, q, verdict in 结果}
    for lid, q, want in 任务:
        assert 裁定[(lid, q)] == want, f"{lid} 走 {q} 口应{want}，实得{裁定[(lid, q)]}"

    # 标签互盖检查：指纹与敏感标记在争用后保持原样
    for r in 说明.租约列表():
        assert r["标签指纹"] == 指纹前[r["租约号"]]
        assert r["敏感"] == 标记前[r["租约号"]]

    隔离账 = 说明.切流账册列表(队列="隔离")
    普通账 = 说明.切流账册列表(队列="普通")
    assert {x["租约号"] for x in 隔离账} <= set(敏感号)
    assert {x["租约号"] for x in 普通账} <= set(普通号)
    assert all(x["出队口"] == "隔离" for x in 隔离账)
    assert all(x["出队口"] == "普通" for x in 普通账)

    # 每个租约恰好成功一次，失败尝试全部进拒回刷
    for lid in 敏感号:
        assert 说明.租约一条(lid)["续约次数"] == 1
    for lid in 普通号:
        assert 说明.租约一条(lid)["续约次数"] == 1
    拒 = 说明.混排拒回刷列表()
    assert len(拒) == len(任务) // 2
    assert {x["裁定"] for x in 拒} == {"混排已拒"}

    隔离列表 = {r["租约号"] for r in 说明.租约列表(队列="隔离")}
    普通列表 = {r["租约号"] for r in 说明.租约列表(队列="普通")}
    assert 隔离列表.isdisjoint(普通列表)
    assert set(敏感号) <= 隔离列表 and set(普通号) <= 普通列表


def test_高重复并发下普通口零混排():
    barrier = threading.Barrier(8)

    def 混冲():
        barrier.wait()
        for i in range(20):
            s = 敏感号[i % len(敏感号)]
            n = 普通号[i % len(普通号)]
            try:
                续约.出队心跳({"租约号": s, "队列": "普通", "延长分钟": 5})
                raise AssertionError("敏感租约混排普通口成功")
            except ValueError:
                pass
            续约.出队心跳({"租约号": n, "队列": "普通", "延长分钟": 5})

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(lambda _: 混冲(), range(8)))

    普通账 = 说明.切流账册列表(队列="普通")
    assert not any(x["租约号"] in set(敏感号) for x in 普通账)
    for r in 说明.租约列表():
        if r["租约号"] in set(敏感号):
            assert r["敏感"] == 1 and r["队列"] == "隔离"
        else:
            assert r["敏感"] == 0 and r["队列"] == "普通"


def test_回收确认并发争用只走隔离口():
    lid = 敏感号[0]
    回收.入匣({"租约号": lid, "原因": "到期未续"})
    匣号 = [r for r in 说明.回收列表() if r["租约号"] == lid][0]["回收号"]
    barrier = threading.Barrier(6)

    def 确认冲(队列):
        barrier.wait()
        try:
            return 回收.出队确认({"回收号": 匣号, "队列": 队列})
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=6) as ex:
        出 = list(
            ex.map(
                lambda q: 确认冲(q),
                ["隔离", "普通", "普通", "普通", "隔离", "普通"],
            )
        )
    成功 = [x for x in 出 if x]
    assert len(成功) == 1, "仅允许一次隔离口确认成功"
    assert 成功[0]["出队口"] == "隔离"
    assert all(
        x["租约号"] != lid or x["链路"] != "回收匣"
        for x in 说明.切流账册列表(队列="普通")
    )
    隔离回收 = [
        x
        for x in 说明.切流账册列表(队列="隔离")
        if x["租约号"] == lid and x["链路"] == "回收匣"
    ]
    assert len(隔离回收) == 1
