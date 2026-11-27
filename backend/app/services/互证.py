from __future__ import annotations

from app.db import 连接
from app.services import 校验, 说明, 切流


def 跑一次() -> dict:
    conn = 连接()
    try:
        租约总数 = conn.execute("SELECT COUNT(*) FROM 租约").fetchone()[0]
        生效 = conn.execute(
            "SELECT COUNT(*) FROM 租约 WHERE 状态 IN ('生效中','已续约')"
        ).fetchone()[0]
        待回收 = conn.execute("SELECT COUNT(*) FROM 回收匣 WHERE 状态='待回收'").fetchone()[0]
        池已占合计 = conn.execute("SELECT COALESCE(SUM(已占),0) FROM 资源池").fetchone()[0]
        占用按租约 = conn.execute(
            "SELECT COUNT(*) FROM 租约 WHERE 状态 IN ('生效中','已续约','待生效')"
        ).fetchone()[0]
        # 读边分叉：互证按标签读两个不相交的读集合，与页面同口径
        隔离口数 = conn.execute(
            "SELECT COUNT(*) FROM 租约 WHERE 队列=?", (切流.隔离口,)
        ).fetchone()[0]
        普通口数 = conn.execute(
            "SELECT COUNT(*) FROM 租约 WHERE 队列=?", (切流.普通口,)
        ).fetchone()[0]
        混排拒回刷数 = conn.execute("SELECT COUNT(*) FROM 混排拒回刷").fetchone()[0]
        # 只读引用混排影子归档：仅 SELECT，绝不 INSERT/UPDATE/DELETE
        影子行 = conn.execute(
            "SELECT 租约号, 标签指纹 FROM 混排影子归档"
        ).fetchall()
        混排影子数 = len(影子行)
        差异 = []
        if int(池已占合计) != int(占用按租约):
            差异.append(f"池已占合计 {池已占合计} 与未回收租约数 {占用按租约} 不一致")
        禁用池租约 = conn.execute(
            """SELECT l.租约号 FROM 租约 l JOIN 资源池 p ON l.池键=p.池键
               WHERE p.启用=0 AND l.状态 IN ('生效中','已续约')"""
        ).fetchall()
        if 禁用池租约:
            差异.append(
                "禁用池仍有生效租约: " + ",".join(r["租约号"] for r in 禁用池租约)
            )
        待生效过期 = conn.execute(
            """SELECT 租约号 FROM 租约 WHERE 状态='待生效'
               AND 到期时刻 < datetime('now')"""
        ).fetchall()
        if 待生效过期:
            差异.append("待生效但已过期: " + ",".join(r["租约号"] for r in 待生效过期))
        # 次红防线：影子是被拒的混排，不得被算作已隔离。
        # 隔离口径只认租约隔离读集合与隔离账册成功行，影子永不参与计数。
        误隔离 = conn.execute(
            """SELECT DISTINCT y.租约号 FROM 混排影子归档 y
               WHERE NOT EXISTS (
                 SELECT 1 FROM 切流账册 z
                 WHERE z.租约号=y.租约号 AND z.队列=? AND z.结果='成功'
               )
               AND EXISTS (
                 SELECT 1 FROM 租约 l WHERE l.租约号=y.租约号 AND l.队列=?
               )"""
        , (切流.隔离口, 切流.隔离口)).fetchall()
        if 误隔离:
            差异.append("混排影子被误标隔离: " + ",".join(r["租约号"] for r in 误隔离))
        if 隔离口数 + 普通口数 != 租约总数:
            差异.append(
                f"分轨计数不齐: 隔离{隔离口数}+普通{普通口数}!=总{租约总数}"
            )
        对齐 = len(差异) == 0
        结论 = "租账互证通过" if 对齐 else "租账互证发现差异"
        摘要 = "；".join(差异) if 差异 else "资源池占用与租约台账一致，敏感/普通分轨对齐"
        时刻 = 校验.此刻()
        conn.execute(
            """INSERT INTO 互证报告(时刻,结论,差异摘要,租约总数,生效中数,待回收数,池已占合计,是否对齐,
               隔离口数,普通口数,混排拒回刷数,混排影子数)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                时刻,
                结论,
                摘要,
                租约总数,
                生效,
                待回收,
                池已占合计,
                1 if 对齐 else 0,
                隔离口数,
                普通口数,
                混排拒回刷数,
                混排影子数,
            ),
        )
        报告号 = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            "INSERT INTO 操作留痕(时刻,操作,详情) VALUES (?,?,?)",
            (时刻, "跑租账互证", 摘要),
        )
        conn.commit()
        明细 = {
            "报告号": 报告号,
            "时刻": 时刻,
            "结论": 结论,
            "差异摘要": 摘要,
            "是否全部对齐": 对齐,
            "租约总数": 租约总数,
            "生效中数": 生效,
            "待回收数": 待回收,
            "池已占合计": 池已占合计,
            "按租约计占用": 占用按租约,
            "隔离口数": 隔离口数,
            "普通口数": 普通口数,
            "混排拒回刷数": 混排拒回刷数,
            "混排影子数": 混排影子数,
        }
        return 明细
    finally:
        conn.close()
