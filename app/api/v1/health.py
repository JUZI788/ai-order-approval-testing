from fastapi import APIRouter

from app.core.responses import success_response
from app.db import check_database

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check():
    return success_response(
        {
            "status": "ok",
            "service": "ai-order-approval-testing-api",
            "database": check_database(),
        }
    )
