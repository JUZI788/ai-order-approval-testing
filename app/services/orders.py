from __future__ import annotations

import json
import sqlite3

from app.core.exceptions import APIException
from app.db import get_connection, now_iso
from app.models import ORDER_STATUS_TEXT, OrderStatus


ACTION_TEXT = {
    "submit": "提交订单",
    "operator_approve": "运营审核通过",
    "operator_reject": "运营驳回",
    "admin_approve": "终审通过",
    "admin_reject": "终审驳回",
    "ai_summary_generate": "AI 订单摘要",
    "ai_approval_suggestion_generate": "AI 审批建议",
    "ai_risk_generate": "AI 风险识别",
}


def _status_text(status: str) -> str:
    return ORDER_STATUS_TEXT[OrderStatus(status)]


def _order_from_row(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["status_text"] = _status_text(data["status"])
    return data


def _approval_log_from_row(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["action_text"] = ACTION_TEXT.get(data["action"], data["action"])
    return data


def _empty_ai_result(result_type: str) -> dict:
    base = {"status": "not_generated", "generated_at": None}
    if result_type == "summary":
        return {**base, "content": None}
    if result_type == "approval_suggestion":
        return {**base, "suggestion": None, "reason": None, "confidence": None}
    return {**base, "risk_level": None, "risk_tags": [], "risk_description": None}


def _ai_result_from_row(row: sqlite3.Row | None, result_type: str) -> dict:
    if row is None:
        return _empty_ai_result(result_type)

    content = json.loads(row["content_json"] or "{}")
    content["status"] = row["status"]
    content["generated_at"] = row["generated_at"]
    return content


def get_order_row_for_ai(order_id: int, current_user: dict) -> dict:
    return get_order_for_user(order_id, current_user)


def create_order(payload: dict, current_user: dict) -> dict:
    if current_user["role"] != "enterprise":
        raise APIException(403, "当前角色无权创建订单")

    timestamp = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO orders (
                title, customer_name, amount, description, remark, status,
                creator_id, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["title"],
                payload["customer_name"],
                payload["amount"],
                payload["description"],
                payload.get("remark"),
                OrderStatus.draft.value,
                current_user["id"],
                timestamp,
                timestamp,
            ),
        )
        order_id = cursor.lastrowid
        row = connection.execute(
            """
            SELECT o.*, u.display_name AS creator_name
            FROM orders o
            JOIN users u ON u.id = o.creator_id
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()

    return _order_from_row(row)


def list_orders(current_user: dict, status: str | None, keyword: str | None, page: int, page_size: int) -> dict:
    if status is not None and status not in {item.value for item in OrderStatus}:
        raise APIException(400, "请求参数错误", [{"field": "status", "reason": "订单状态不存在"}])
    if page < 1:
        raise APIException(400, "请求参数错误", [{"field": "page", "reason": "页码必须大于等于 1"}])
    if page_size < 1 or page_size > 100:
        raise APIException(400, "请求参数错误", [{"field": "page_size", "reason": "每页数量必须在 1 到 100 之间"}])

    where = []
    params: list[object] = []
    role = current_user["role"]

    if role == "enterprise":
        where.append("o.creator_id = ?")
        params.append(current_user["id"])
    elif role == "operator":
        where.append("o.status = ?")
        params.append(OrderStatus.pending_operator_review.value)
    elif role != "admin":
        raise APIException(403, "无权限访问")

    if status is not None:
        where.append("o.status = ?")
        params.append(status)

    if keyword:
        where.append("(o.title LIKE ? OR o.customer_name LIKE ?)")
        like_keyword = f"%{keyword}%"
        params.extend([like_keyword, like_keyword])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    offset = (page - 1) * page_size

    with get_connection() as connection:
        total = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM orders o
            JOIN users u ON u.id = o.creator_id
            {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT o.id, o.title, o.customer_name, o.amount, o.status,
                   o.creator_id, o.created_at, o.updated_at,
                   u.display_name AS creator_name
            FROM orders o
            JOIN users u ON u.id = o.creator_id
            {where_sql}
            ORDER BY o.created_at DESC, o.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [_order_from_row(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def get_order_detail(order_id: int, current_user: dict) -> dict:
    order = get_order_for_user(order_id, current_user)
    with get_connection() as connection:
        log_rows = connection.execute(
            """
            SELECT l.*, u.display_name AS operator_name
            FROM approval_logs l
            JOIN users u ON u.id = l.operator_id
            WHERE l.order_id = ?
            ORDER BY l.created_at ASC, l.id ASC
            """,
            (order_id,),
        ).fetchall()
        ai_rows = connection.execute(
            """
            SELECT result_type, status, content_json, generated_at
            FROM ai_results
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchall()

    ai_by_type = {row["result_type"]: row for row in ai_rows}
    order["approval_logs"] = [_approval_log_from_row(row) for row in log_rows]
    order["ai_summary"] = _ai_result_from_row(ai_by_type.get("summary"), "summary")
    order["ai_approval_suggestion"] = _ai_result_from_row(
        ai_by_type.get("approval_suggestion"),
        "approval_suggestion",
    )
    order["ai_risk"] = _ai_result_from_row(ai_by_type.get("risk"), "risk")
    return order


def update_draft_order(order_id: int, payload: dict, current_user: dict) -> dict:
    if current_user["role"] != "enterprise":
        raise APIException(403, "无权修改该订单")

    order = get_order_for_user(order_id, current_user)
    if order["status"] != OrderStatus.draft.value:
        raise APIException(409, "当前订单状态不允许保存草稿")

    timestamp = now_iso()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE orders
            SET title = ?, customer_name = ?, amount = ?, description = ?,
                remark = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                payload["title"],
                payload["customer_name"],
                payload["amount"],
                payload["description"],
                payload.get("remark"),
                timestamp,
                order_id,
            ),
        )
        row = connection.execute(
            """
            SELECT o.*, u.display_name AS creator_name
            FROM orders o
            JOIN users u ON u.id = o.creator_id
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()
    return _order_from_row(row)


def submit_order(order_id: int, comment: str | None, current_user: dict) -> dict:
    if current_user["role"] != "enterprise":
        raise APIException(403, "当前角色无权提交订单")
    return _transition_order(
        order_id=order_id,
        current_user=current_user,
        expected_status=OrderStatus.draft.value,
        target_status=OrderStatus.pending_operator_review.value,
        action="submit",
        comment=comment or "提交运营审核",
        status_error_message="只有草稿订单可以提交",
        ownership_required=True,
    )


def operator_review_order(order_id: int, decision: str, comment: str, current_user: dict) -> dict:
    if current_user["role"] != "operator":
        raise APIException(403, "当前角色无权执行运营审核")

    target_status = (
        OrderStatus.pending_admin_review.value
        if decision == "approve"
        else OrderStatus.operator_rejected.value
    )
    action = "operator_approve" if decision == "approve" else "operator_reject"
    return _transition_order(
        order_id=order_id,
        current_user=current_user,
        expected_status=OrderStatus.pending_operator_review.value,
        target_status=target_status,
        action=action,
        comment=comment,
        status_error_message="只有待运营审核订单可以执行运营审核",
    )


def admin_review_order(order_id: int, decision: str, comment: str, current_user: dict) -> dict:
    if current_user["role"] != "admin":
        raise APIException(403, "当前角色无权执行管理员终审")

    target_status = OrderStatus.completed.value if decision == "approve" else OrderStatus.admin_rejected.value
    action = "admin_approve" if decision == "approve" else "admin_reject"
    return _transition_order(
        order_id=order_id,
        current_user=current_user,
        expected_status=OrderStatus.pending_admin_review.value,
        target_status=target_status,
        action=action,
        comment=comment,
        status_error_message="只有待管理员终审订单可以执行终审",
    )


def _transition_order(
    order_id: int,
    current_user: dict,
    expected_status: str,
    target_status: str,
    action: str,
    comment: str,
    status_error_message: str,
    ownership_required: bool = False,
) -> dict:
    timestamp = now_iso()
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, status, creator_id
            FROM orders
            WHERE id = ?
            """,
            (order_id,),
        ).fetchone()

        if row is None:
            raise APIException(404, "订单不存在")
        if ownership_required and row["creator_id"] != current_user["id"]:
            raise APIException(403, "无权操作该订单")
        if row["status"] != expected_status:
            raise APIException(409, status_error_message)

        connection.execute(
            """
            UPDATE orders
            SET status = ?, updated_at = ?
            WHERE id = ?
            """,
            (target_status, timestamp, order_id),
        )
        cursor = connection.execute(
            """
            INSERT INTO approval_logs (
                order_id, action, operator_id, operator_role,
                from_status, to_status, comment, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                action,
                current_user["id"],
                current_user["role"],
                row["status"],
                target_status,
                comment,
                timestamp,
            ),
        )

    return {
        "id": order_id,
        "from_status": expected_status,
        "to_status": target_status,
        "status": target_status,
        "status_text": _status_text(target_status),
        "approval_log_id": cursor.lastrowid,
        "updated_at": timestamp,
    }


def get_order_for_user(order_id: int, current_user: dict) -> dict:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT o.*, u.display_name AS creator_name
            FROM orders o
            JOIN users u ON u.id = o.creator_id
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()

    if row is None:
        raise APIException(404, "订单不存在")

    order = _order_from_row(row)
    role = current_user["role"]
    if role == "enterprise" and order["creator_id"] != current_user["id"]:
        raise APIException(403, "无权查看该订单")
    if role == "operator" and order["status"] != OrderStatus.pending_operator_review.value:
        raise APIException(403, "无权查看该订单")
    if role not in {"enterprise", "operator", "admin"}:
        raise APIException(403, "无权查看该订单")
    return order
