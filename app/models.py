from enum import StrEnum


class UserRole(StrEnum):
    enterprise = "enterprise"
    operator = "operator"
    admin = "admin"


class OrderStatus(StrEnum):
    draft = "draft"
    pending_operator_review = "pending_operator_review"
    operator_rejected = "operator_rejected"
    pending_admin_review = "pending_admin_review"
    admin_rejected = "admin_rejected"
    completed = "completed"


ORDER_STATUS_TEXT = {
    OrderStatus.draft: "草稿",
    OrderStatus.pending_operator_review: "待运营审核",
    OrderStatus.operator_rejected: "运营驳回",
    OrderStatus.pending_admin_review: "待管理员终审",
    OrderStatus.admin_rejected: "终审驳回",
    OrderStatus.completed: "已完成",
}
