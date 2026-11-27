"""敏感标签染色与隔离出队裁定。

工程形态（读集合双写）：
- 生效边：出队裁定在进程内全局锁内完成，按标签写切流账册；混排写混排拒回刷并抛错回刷。
- 互证边：每次混排另写混排影子归档（只追加、只读），互证只读不改写。
- 读边分叉：隔离口与普通口是两个不相交的读集合，页面与互证各走各的读引用。
"""
from __future__ import annotations

import hashlib
import threading

from app.db import 连接
from app.services import 校验, 说明

隔离口 = "隔离"
普通口 = "普通"

# 两路并塞同一出队口时，裁定必须串行，杜绝标签互盖
_裁定锁 = threading.RLock()


def 裁定锁():
    """供出队入口把「裁定→生效→记账册」整体纳入同一临界区（可重入）。"""
    return _裁定锁


def 标签指纹(租约号: str, 敏感: bool) -> str:
    标记 = "sens" if 敏感 else "norm"
    digest = hashlib.sha256(f"{标记}:{租约号}".encode("utf-8")).hexdigest()[:16]
    return f"{标记}-{digest}"


def 队列归属(敏感: bool) -> str:
    return 隔离口 if 敏感 else 普通口


def 校验队列(队列: str) -> str:
    q = str(队列 or 普通口)
    if q not in (隔离口, 普通口):
        raise ValueError("队列仅支持 隔离/普通")
    return q


def 裁定出队(租约号: str, 申请队列: str, 链路: str) -> dict:
    """锁内裁定：标签与队列不匹配即判混排，拒回刷并留只读影子。

    返回 {"放行": bool, "租约": row, "队列": 裁定口}；混排时抛 ValueError。
    """
    申请队列 = 校验队列(申请队列)
    with _裁定锁:
        row = 说明.租约一条(租约号)
        if row is None:
            raise ValueError("无此租约")
        敏感 = bool(row["敏感"])
        归属 = 队列归属(敏感)
        if 申请队列 != 归属:
            时刻 = 校验.此刻()
            conn = 连接()
            try:
                conn.execute(
                    """INSERT INTO 混排拒回刷(时刻,链路,申请队列,租约号,裁定,标签指纹,详情)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        时刻,
                        链路,
                        申请队列,
                        租约号,
                        "混排已拒",
                        row["标签指纹"],
                        f"敏感={int(敏感)} 归属={归属} 申请={申请队列}",
                    ),
                )
                # 互证边：混排影子转只读归档，仅追加，任何读侧不得改写
                conn.execute(
                    """INSERT INTO 混排影子归档(时刻,链路,申请队列,租约号,归档标记,标签指纹)
                       VALUES (?,?,?,?,?,?)""",
                    (
                        时刻,
                        链路,
                        申请队列,
                        租约号,
                        "混排影子-只读归档",
                        row["标签指纹"],
                    ),
                )
                conn.commit()
            finally:
                conn.close()
            raise ValueError(
                f"混排已拒：{'敏感' if 敏感 else '普通'}租约 {租约号} 禁止从{申请队列}口出队"
            )
        return {"放行": True, "租约": row, "队列": 归属}


def 记账册(conn, 链路: str, 队列: str, 租约号: str, 结果: str, 标签指纹: str = "", 详情: str = "") -> None:
    conn.execute(
        """INSERT INTO 切流账册(时刻,链路,队列,出队口,租约号,结果,标签指纹,详情)
           VALUES (?,?,?,?,?,?,?,?)""",
        (校验.此刻(), 链路, 队列, 队列, 租约号, 结果, 标签指纹, 详情),
    )
