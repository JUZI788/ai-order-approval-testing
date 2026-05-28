from __future__ import annotations

from app.core.exceptions import APIException
from app.services.orders import ACTION_TEXT
from app.db import get_connection


def list_operation_logs(
    current_user: dict,
    order_id: int | None,
    operator_id: int | None,
    action: str | None,
    page: int,
    page_size: int,
) -> dict:
    if page < 1:
        raise APIException(400, "请求参数错误", [{"field": "page", "reason": "页码必须大于等于 1"}])
    if page_size < 1 or page_size > 100:
        raise APIException(400, "请求参数错误", [{"field": "page_size", "reason": "每页数量不能超过 100"}])

    where = []
    params: list[object] = []
    role = current_user["role"]
    if role == "enterprise":
        where.append("o.creator_id = ?")
        params.append(current_user["id"])
    elif role == "operator":
        where.append("(o.status = 'pending_operator_review' OR l.operator_id = ?)")
        params.append(current_user["id"])
    elif role != "admin":
        raise APIException(403, "当前角色无权查询操作日志")

    if order_id is not None:
        where.append("l.order_id = ?")
        params.append(order_id)
    if operator_id is not None:
        where.append("l.operator_id = ?")
        params.append(operator_id)
    if action is not None:
        where.append("l.action = ?")
        params.append(action)

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    offset = (page - 1) * page_size
    with get_connection() as connection:
        total = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM approval_logs l
            JOIN orders o ON o.id = l.order_id
            {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT l.*, u.display_name AS operator_name
            FROM approval_logs l
            JOIN orders o ON o.id = l.order_id
            JOIN users u ON u.id = l.operator_id
            {where_sql}
            ORDER BY l.created_at DESC, l.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [_log_from_row(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _log_from_row(row) -> dict:
    data = dict(row)
    data["action_text"] = ACTION_TEXT.get(data["action"], data["action"])
    return data
