import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, initialize_database
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_database():
    initialize_database()
    with get_connection() as connection:
        connection.execute("DELETE FROM ai_results")
        connection.execute("DELETE FROM approval_logs")
        connection.execute("DELETE FROM orders")


def login(username: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "password123"},
    )
    assert response.status_code == 200
    return response.json()["data"]["access_token"]


def auth_header(username: str) -> dict:
    return {"Authorization": f"Bearer {login(username)}"}


def create_order(amount: float = 58000.0, description: str = "采购办公设备和显示器。", remark: str = "正常订单") -> dict:
    response = client.post(
        "/api/v1/orders",
        json={
            "title": "AI 测试订单",
            "customer_name": "测试客户",
            "amount": amount,
            "description": description,
            "remark": remark,
        },
        headers=auth_header("enterprise_user"),
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_ai_summary_success_is_persisted_and_cached():
    order = create_order()

    first = client.post(
        f"/api/v1/orders/{order['id']}/ai/summary",
        json={"force_regenerate": False},
        headers=auth_header("enterprise_user"),
    )
    second = client.post(
        f"/api/v1/orders/{order['id']}/ai/summary",
        json={"force_regenerate": False},
        headers=auth_header("enterprise_user"),
    )

    assert first.status_code == 200
    assert first.json()["data"]["status"] == "success"
    assert second.status_code == 200
    assert second.json()["data"] == first.json()["data"]

    detail = client.get(f"/api/v1/orders/{order['id']}", headers=auth_header("enterprise_user")).json()["data"]
    assert detail["status"] == "draft"
    assert detail["ai_summary"]["status"] == "success"
    assert detail["ai_summary"]["content"]


def test_force_regenerate_writes_another_ai_log():
    order = create_order()
    url = f"/api/v1/orders/{order['id']}/ai/summary"

    client.post(url, json={"force_regenerate": False}, headers=auth_header("enterprise_user"))
    client.post(url, json={"force_regenerate": True}, headers=auth_header("enterprise_user"))

    logs = client.get(
        f"/api/v1/operation-logs?order_id={order['id']}&action=ai_summary_generate&page=1&page_size=10",
        headers=auth_header("admin_user"),
    )

    assert logs.status_code == 200
    assert logs.json()["data"]["total"] == 2


def test_ai_approval_suggestion_and_risk_success_shapes():
    order = create_order(amount=150000.0, description="简短", remark="含敏感备注")

    suggestion = client.post(
        f"/api/v1/orders/{order['id']}/ai/approval-suggestion",
        json={},
        headers=auth_header("enterprise_user"),
    )
    risk = client.post(
        f"/api/v1/orders/{order['id']}/ai/risk",
        json={},
        headers=auth_header("enterprise_user"),
    )

    assert suggestion.status_code == 200
    assert suggestion.json()["data"]["suggestion"] == "manual_review"
    assert suggestion.json()["data"]["confidence"] == "medium"
    assert risk.status_code == 200
    assert risk.json()["data"]["risk_level"] == "high"
    assert "金额异常" in risk.json()["data"]["risk_tags"]


@pytest.mark.parametrize(
    "endpoint,scenario,status_code,code",
    [
        ("summary", "failure", 502, 50201),
        ("summary", "timeout", 504, 50401),
        ("approval-suggestion", "format_error", 502, 50201),
        ("risk", "failure", 502, 50201),
    ],
)
def test_ai_failure_scenarios_return_failed_payload(endpoint, scenario, status_code, code):
    order = create_order()

    response = client.post(
        f"/api/v1/orders/{order['id']}/ai/{endpoint}",
        json={"mock_scenario": scenario},
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == status_code
    assert response.json()["code"] == code
    assert response.json()["data"]["status"] == "failed"


def test_ai_generation_does_not_change_order_status():
    order = create_order()

    client.post(
        f"/api/v1/orders/{order['id']}/ai/risk",
        json={},
        headers=auth_header("enterprise_user"),
    )

    detail = client.get(f"/api/v1/orders/{order['id']}", headers=auth_header("enterprise_user"))
    assert detail.json()["data"]["status"] == "draft"


def test_operation_logs_include_approval_and_ai_logs_with_filters():
    order = create_order()
    client.post(
        f"/api/v1/orders/{order['id']}/submit",
        json={"comment": "提交运营审核"},
        headers=auth_header("enterprise_user"),
    )
    client.post(
        f"/api/v1/orders/{order['id']}/ai/risk",
        json={},
        headers=auth_header("operator_user"),
    )

    all_logs = client.get(
        f"/api/v1/operation-logs?order_id={order['id']}&page=1&page_size=10",
        headers=auth_header("admin_user"),
    )
    ai_logs = client.get(
        f"/api/v1/operation-logs?order_id={order['id']}&action=ai_risk_generate",
        headers=auth_header("admin_user"),
    )

    assert all_logs.status_code == 200
    assert all_logs.json()["data"]["total"] == 2
    assert ai_logs.status_code == 200
    assert ai_logs.json()["data"]["total"] == 1
    assert ai_logs.json()["data"]["items"][0]["from_status"] == ai_logs.json()["data"]["items"][0]["to_status"]


def test_enterprise_user_cannot_query_other_order_logs():
    order = create_order()

    response = client.get(
        f"/api/v1/operation-logs?order_id={order['id']}",
        headers=auth_header("operator_user"),
    )

    assert response.status_code == 200
    assert response.json()["data"]["total"] == 0


def test_operation_logs_reject_invalid_page_size():
    response = client.get(
        "/api/v1/operation-logs?page_size=101",
        headers=auth_header("admin_user"),
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001
