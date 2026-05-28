from pydantic import BaseModel, Field

from app.models import OrderStatus, UserRole


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UserResponse(BaseModel):
    id: int
    username: str
    display_name: str
    role: UserRole
    created_at: str | None = None


class LoginUserResponse(BaseModel):
    id: int
    username: str
    display_name: str
    role: UserRole


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: LoginUserResponse


class OrderRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    customer_name: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    description: str = Field(min_length=1, max_length=1000)
    remark: str | None = Field(default=None, max_length=500)


class SubmitOrderRequest(BaseModel):
    comment: str | None = Field(default="提交运营审核", max_length=500)


class ReviewRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    comment: str = Field(min_length=1, max_length=500)


class AIRequest(BaseModel):
    force_regenerate: bool = False
    mock_scenario: str | None = Field(default=None, pattern="^(success|failure|timeout|format_error)$")


class OrderSummaryResponse(BaseModel):
    id: int
    title: str
    customer_name: str
    amount: float
    status: OrderStatus
    status_text: str
    creator_id: int
    creator_name: str
    created_at: str
    updated_at: str


class OrderResponse(OrderSummaryResponse):
    description: str
    remark: str | None


class ApprovalLogResponse(BaseModel):
    id: int
    action: str
    action_text: str
    operator_id: int
    operator_name: str
    operator_role: UserRole
    from_status: OrderStatus
    to_status: OrderStatus
    comment: str | None
    created_at: str


class AIResultResponse(BaseModel):
    status: str = "not_generated"
    content: str | None = None
    generated_at: str | None = None
    suggestion: str | None = None
    reason: str | None = None
    confidence: str | None = None
    risk_level: str | None = None
    risk_tags: list[str] = []
    risk_description: str | None = None


class OrderDetailResponse(OrderResponse):
    ai_summary: AIResultResponse
    ai_approval_suggestion: AIResultResponse
    ai_risk: AIResultResponse
    approval_logs: list[ApprovalLogResponse]
