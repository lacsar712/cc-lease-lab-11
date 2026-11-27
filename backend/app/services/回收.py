from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 租约, 校验, 说明, 切流


def _留痕(conn, 操作, 租约号="", 详情=""):
    conn.execute(
        "INSERT INTO 操作留痕(时刻,操作,租约号,详情) VALUES (?,?,?,?)",
        (校验.此刻(), 操作, 租约号, 详情),
    )


def 入匣(body: dict) -> dict:
    租约号 = 校验.租约号(body.get("租约号"))
    原因 = str(body.get("原因") or "到期未续")
    row = 说明.租约一条(租约号)
    if not row:
        raise ValueError("无此租约")
    回收号 = str(body.get("回收号") or f"rc-{uuid.uuid4().hex[:8]}")
    conn = 连接()
    try:
        已有 = conn.execute(
            "SELECT 回收号 FROM 回收匣 WHERE 租约号=? AND 状态='待回收'", (租约号,)
        ).fetchone()
        if 已有:
            return dict(
                conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (已有["回收号"],)).fetchone()
            )
        conn.execute(
            """INSERT INTO 回收匣(回收号,租约号,池键,租户,原因,状态,入匣时,处置时,敏感,标签指纹,队列)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                回收号,
                租约号,
                row["池键"],
                row["租户"],
                原因,
                "待回收",
                校验.此刻(),
                "",
                int(row["敏感"]),
                row["标签指纹"],
                row["队列"],
            ),
        )
        _留痕(conn, "租约入回收匣", 租约号, f"{原因} 队列={row['队列']}")
        conn.commit()
        return dict(conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone())
    finally:
        conn.close()


def 确认回收(回收号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone()
        if not row:
            raise ValueError("无此回收记录")
        if row["状态"] != "待回收":
            raise ValueError("仅待回收可确认")
        conn.execute(
            "UPDATE 回收匣 SET 状态='已回收', 处置时=? WHERE 回收号=?",
            (校验.此刻(), 回收号),
        )
        租约.标记回收(row["租约号"])
        _留痕(conn, "确认回收", row["租约号"], 回收号)
        conn.commit()
        return dict(conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone())
    finally:
        conn.close()


def 出队确认(body: dict) -> dict:
    """带敏感标签的回收出队：锁内裁定队列，确认与记账册同一临界区。"""
    回收号 = 校验.非空("回收号", body.get("回收号"))
    申请队列 = 切流.校验队列(body.get("队列"))
    with 切流.裁定锁():
        conn = 连接()
        try:
            匣 = conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone()
            if not 匣:
                raise ValueError("无此回收记录")
            # 先裁定标签队列：混排即拒回刷（裁定内部自行落拒回刷与影子）
            切流.裁定出队(匣["租约号"], 申请队列, "回收匣")
            if 匣["状态"] != "待回收":
                raise ValueError("仅待回收可确认")
            conn.execute(
                "UPDATE 回收匣 SET 状态='已回收', 处置时=?, 出队口=? WHERE 回收号=?",
                (校验.此刻(), 申请队列, 回收号),
            )
            租约.标记回收(匣["租约号"], conn)
            切流.记账册(
                conn,
                链路="回收匣",
                队列=申请队列,
                租约号=匣["租约号"],
                结果="已回收",
                标签指纹=匣["标签指纹"],
                详情=回收号,
            )
            _留痕(conn, "隔离确认回收", 匣["租约号"], f"{回收号} 出队口={申请队列}")
            conn.commit()
            out = dict(
                conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone()
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    out["出队口"] = 申请队列
    return out


def 作废(回收号: str, 原因: str = "误回收") -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone()
        if not row:
            raise ValueError("无此回收记录")
        if row["状态"] != "待回收":
            raise ValueError("仅待回收可作废")
        conn.execute(
            "UPDATE 回收匣 SET 状态='已作废', 处置时=?, 原因=? WHERE 回收号=?",
            (校验.此刻(), 原因, 回收号),
        )
        _留痕(conn, "回收作废", row["租约号"], 原因)
        conn.commit()
        return dict(conn.execute("SELECT * FROM 回收匣 WHERE 回收号=?", (回收号,)).fetchone())
    finally:
        conn.close()


def 扫描并入匣() -> list:
    return 租约.扫描逾期()
