from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.core.auth import get_current_user, require_roles
from app.core.responses import success_response
from app.models import UserRole
from app.schemas import AIRequest, OrderRequest, ReviewRequest, SubmitOrderRequest
from app.services.ai import AIServiceException, generate_ai_result
from app.services.orders import (
    admin_review_order,
    create_order,
    get_order_detail,
    list_orders,
    operator_review_order,
    submit_order,
    update_draft_order,
)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("")
def create_order_endpoint(
    payload: OrderRequest,
    current_user: dict = Depends(require_roles(UserRole.enterprise)),
):
    return success_response(create_order(payload.model_dump(), current_user))


@router.get("")
def list_orders_endpoint(
    status: str | None = None,
    keyword: str | None = None,
    page: int = Query(default=1),
    page_size: int = Query(default=10),
    current_user: dict = Depends(get_current_user),
):
    return success_response(list_orders(current_user, status, keyword, page, page_size))


@router.get("/{order_id}")
def get_order_detail_endpoint(
    order_id: int,
    current_user: dict = Depends(get_current_user),
):
    return success_response(get_order_detail(order_id, current_user))


@router.put("/{order_id}/draft")
def update_draft_order_endpoint(
    order_id: int,
    payload: OrderRequest,
    current_user: dict = Depends(require_roles(UserRole.enterprise)),
):
    return success_response(update_draft_order(order_id, payload.model_dump(), current_user))


@router.post("/{order_id}/submit")
def submit_order_endpoint(
    order_id: int,
    payload: SubmitOrderRequest | None = None,
    current_user: dict = Depends(require_roles(UserRole.enterprise)),
):
    comment = payload.comment if payload else None
    return success_response(submit_order(order_id, comment, current_user))


@router.post("/{order_id}/operator-review")
def operator_review_order_endpoint(
    order_id: int,
    payload: ReviewRequest,
    current_user: dict = Depends(require_roles(UserRole.operator)),
):
    return success_response(operator_review_order(order_id, payload.decision, payload.comment, current_user))


@router.post("/{order_id}/admin-review")
def admin_review_order_endpoint(
    order_id: int,
    payload: ReviewRequest,
    current_user: dict = Depends(require_roles(UserRole.admin)),
):
    return success_response(admin_review_order(order_id, payload.decision, payload.comment, current_user))


@router.post("/{order_id}/ai/summary")
def generate_summary_endpoint(
    order_id: int,
    payload: AIRequest | None = None,
    current_user: dict = Depends(get_current_user),
):
    return _ai_response(order_id, "summary", payload, current_user)


@router.post("/{order_id}/ai/approval-suggestion")
def generate_approval_suggestion_endpoint(
    order_id: int,
    payload: AIRequest | None = None,
    current_user: dict = Depends(get_current_user),
):
    return _ai_response(order_id, "approval_suggestion", payload, current_user)


@router.post("/{order_id}/ai/risk")
def generate_risk_endpoint(
    order_id: int,
    payload: AIRequest | None = None,
    current_user: dict = Depends(get_current_user),
):
    return _ai_response(order_id, "risk", payload, current_user)


def _ai_response(order_id: int, result_type: str, payload: AIRequest | None, current_user: dict):
    payload = payload or AIRequest()
    try:
        data = generate_ai_result(order_id, result_type, payload.force_regenerate, payload.mock_scenario, current_user)
    except AIServiceException as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "data": exc.data},
        )
    return success_response(data)
