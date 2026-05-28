from fastapi import APIRouter, Depends, Query

from app.core.auth import get_current_user
from app.core.responses import success_response
from app.services.logs import list_operation_logs

router = APIRouter(prefix="/operation-logs", tags=["operation-logs"])


@router.get("")
def list_operation_logs_endpoint(
    order_id: int | None = None,
    operator_id: int | None = None,
    action: str | None = None,
    page: int = Query(default=1),
    page_size: int = Query(default=10),
    current_user: dict = Depends(get_current_user),
):
    return success_response(list_operation_logs(current_user, order_id, operator_id, action, page, page_size))
