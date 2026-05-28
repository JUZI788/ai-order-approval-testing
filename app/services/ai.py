from __future__ import annotations

import json
import os

from app.core.exceptions import APIException
from app.db import get_connection, now_iso
from app.models import OrderStatus
from app.services.orders import get_order_row_for_ai


RESULT_TYPES = {"summary", "approval_suggestion", "risk"}


def generate_ai_result(order_id: int, result_type: str, force_regenerate: bool, mock_scenario: str | None, current_user: dict):
    if result_type not in RESULT_TYPES:
        raise APIException(404, "资源不存在")

    order = get_order_row_for_ai(order_id, current_user)
    cached = _get_cached_result(order_id, result_type)
    if cached is not None and cached["status"] == "success" and not force_regenerate:
        return cached

    scenario = mock_scenario or os.getenv("AI_MOCK_SCENARIO", "success")
    if scenario == "timeout":
        failed = _persist_failed_result(order, result_type, "AI 服务超时", current_user)
        raise AIServiceException(504, 50401, "AI 服务超时", failed)
    if scenario in {"failure", "format_error"}:
        message = _failure_message(result_type, scenario)
        failed = _persist_failed_result(order, result_type, message, current_user)
        raise AIServiceException(502, 50201, message, failed)

    content = _build_success_content(order, result_type)
    return _persist_success_result(order, result_type, content, current_user)


class AIServiceException(Exception):
    def __init__(self, status_code: int, code: int, message: str, data: dict):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.data = data


def _get_cached_result(order_id: int, result_type: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT status, content_json, generated_at
            FROM ai_results
            WHERE order_id = ? AND result_type = ?
            """,
            (order_id, result_type),
        ).fetchone()
    if row is None:
        return None
    content = json.loads(row["content_json"] or "{}")
    content["order_id"] = order_id
    content["status"] = row["status"]
    content["generated_at"] = row["generated_at"]
    return content


def _persist_success_result(order: dict, result_type: str, content: dict, current_user: dict) -> dict:
    timestamp = now_iso()
    data = {"order_id": order["id"], "status": "success", **content, "generated_at": timestamp}
    _upsert_ai_result(order["id"], result_type, "success", content, None, timestamp)
    _write_ai_log(order, result_type, current_user, "AI 生成成功", timestamp)
    return data


def _persist_failed_result(order: dict, result_type: str, message: str, current_user: dict) -> dict:
    timestamp = now_iso()
    data = _failed_payload(order["id"], result_type)
    _upsert_ai_result(order["id"], result_type, "failed", data, message, None)
    _write_ai_log(order, result_type, current_user, message, timestamp)
    return data


def _upsert_ai_result(order_id: int, result_type: str, status: str, content: dict, error_message: str | None, generated_at: str | None):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO ai_results (order_id, result_type, status, content_json, error_message, generated_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_id, result_type) DO UPDATE SET
                status = excluded.status,
                content_json = excluded.content_json,
                error_message = excluded.error_message,
                generated_at = excluded.generated_at,
                updated_at = excluded.updated_at
            """,
            (order_id, result_type, status, json.dumps(content, ensure_ascii=False), error_message, generated_at, now_iso()),
        )


def _write_ai_log(order: dict, result_type: str, current_user: dict, comment: str, timestamp: str):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO approval_logs (
                order_id, action, operator_id, operator_role,
                from_status, to_status, comment, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order["id"],
                f"ai_{result_type}_generate",
                current_user["id"],
                current_user["role"],
                order["status"],
                order["status"],
                comment,
                timestamp,
            ),
        )


def _build_success_content(order: dict, result_type: str) -> dict:
    if result_type == "summary":
        return {
            "content": f"该订单面向{order['customer_name']}，金额 {order['amount']:.2f} 元，主要内容为{order['title']}：{order['description'][:40]}。"
        }
    if result_type == "approval_suggestion":
        high_amount = order["amount"] >= 100000
        return {
            "suggestion": "manual_review" if high_amount else "approve",
            "suggestion_text": "建议人工复核" if high_amount else "建议通过",
            "reason": "订单金额较高，建议结合客户信息和采购明细进一步确认。" if high_amount else "订单信息较完整，未发现明显异常。",
            "confidence": "medium" if high_amount else "high",
        }
    risk_tags = []
    if order["amount"] >= 100000:
        risk_tags.append("金额异常")
    if len(order["description"].strip()) < 10:
        risk_tags.append("信息不完整")
    if any(word in (order.get("remark") or "") for word in ["敏感", "违规"]):
        risk_tags.append("备注存在敏感词")
    risk_level = "high" if len(risk_tags) >= 2 else "medium" if risk_tags else "low"
    return {
        "risk_level": risk_level,
        "risk_level_text": {"low": "低", "medium": "中", "high": "高"}[risk_level],
        "risk_tags": risk_tags,
        "risk_description": "识别到潜在风险，建议人工复核。" if risk_tags else "未识别到明显风险。",
    }


def _failed_payload(order_id: int, result_type: str) -> dict:
    base = {"order_id": order_id, "status": "failed"}
    if result_type == "summary":
        return {**base, "content": None, "generated_at": None}
    if result_type == "approval_suggestion":
        return {**base, "suggestion": None, "reason": None, "confidence": None, "generated_at": None}
    return {**base, "risk_level": None, "risk_tags": [], "risk_description": None, "generated_at": None}


def _failure_message(result_type: str, scenario: str) -> str:
    if result_type == "summary":
        return "AI 订单摘要生成失败"
    if result_type == "approval_suggestion":
        return "AI 审批建议返回格式错误" if scenario == "format_error" else "AI 审批建议生成失败"
    return "AI 风险识别失败"
