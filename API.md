# AI 订单审批流自动化测试平台 API 设计文档

## 1. 文档说明

本文档基于 `PRD.md` 编写，用于指导 Python FastAPI 后端开发、SQLite 数据落库设计和接口自动化测试设计。

接口设计目标：

- 保持接口语义清晰，便于前后端联调
- 保持订单状态流转可控，便于状态机测试
- 保持权限边界明确，便于权限测试
- 保持 AI 功能输出结构稳定，便于 AI 专项测试和 Mock 测试

## 2. 基础约定

### 2.1 基础路径

```text
/api/v1
```

### 2.2 鉴权方式

除登录接口外，其余接口均需要在请求头中携带 Token。

```http
Authorization: Bearer <access_token>
```

### 2.3 用户角色枚举

| 枚举值 | 中文说明 |
| --- | --- |
| enterprise | 企业用户 |
| operator | 运营人员 |
| admin | 管理员 |

### 2.4 订单状态枚举

| 枚举值 | 中文说明 |
| --- | --- |
| draft | 草稿 |
| pending_operator_review | 待运营审核 |
| operator_rejected | 运营驳回 |
| pending_admin_review | 待管理员终审 |
| admin_rejected | 终审驳回 |
| completed | 已完成 |

### 2.5 审批动作枚举

| 枚举值 | 中文说明 |
| --- | --- |
| submit | 提交订单 |
| operator_approve | 运营审核通过 |
| operator_reject | 运营驳回 |
| admin_approve | 终审通过 |
| admin_reject | 终审驳回 |

### 2.6 AI 生成状态枚举

| 枚举值 | 中文说明 |
| --- | --- |
| not_generated | 未生成 |
| generating | 生成中 |
| success | 生成成功 |
| failed | 生成失败 |

### 2.7 通用成功返回结构

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

### 2.8 通用异常返回结构

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "amount",
      "reason": "金额必须大于 0"
    }
  ]
}
```

### 2.9 常用错误码

| HTTP 状态码 | 业务 code | 说明 |
| --- | --- | --- |
| 400 | 40001 | 请求参数错误 |
| 401 | 40101 | 未登录或 Token 无效 |
| 403 | 40301 | 无权限访问 |
| 404 | 40401 | 资源不存在 |
| 409 | 40901 | 当前状态不允许该操作 |
| 422 | 42201 | 业务规则校验失败 |
| 500 | 50001 | 系统内部错误 |
| 502 | 50201 | AI 服务调用失败 |
| 504 | 50401 | AI 服务超时 |

## 3. 通用数据模型

### 3.1 User

```json
{
  "id": 1,
  "username": "enterprise_user",
  "display_name": "企业用户",
  "role": "enterprise",
  "created_at": "2026-05-27T10:00:00+08:00"
}
```

### 3.2 Order

```json
{
  "id": 1001,
  "title": "办公设备采购订单",
  "customer_name": "上海示例科技有限公司",
  "amount": 58000.0,
  "description": "采购一批办公电脑和显示器。",
  "remark": "希望本月内完成审批。",
  "status": "draft",
  "status_text": "草稿",
  "creator_id": 1,
  "creator_name": "企业用户",
  "created_at": "2026-05-27T10:00:00+08:00",
  "updated_at": "2026-05-27T10:10:00+08:00"
}
```

### 3.3 ApprovalLog

```json
{
  "id": 501,
  "order_id": 1001,
  "action": "submit",
  "action_text": "提交订单",
  "operator_id": 1,
  "operator_name": "企业用户",
  "operator_role": "enterprise",
  "from_status": "draft",
  "to_status": "pending_operator_review",
  "comment": "提交运营审核",
  "created_at": "2026-05-27T10:20:00+08:00"
}
```

## 4. 接口设计

## 4.1 登录接口

### 请求方法

```http
POST /api/v1/auth/login
```

### 请求参数

Body:

```json
{
  "username": "enterprise_user",
  "password": "password123"
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "access_token": "mock.jwt.token",
    "token_type": "Bearer",
    "expires_in": 7200,
    "user": {
      "id": 1,
      "username": "enterprise_user",
      "display_name": "企业用户",
      "role": "enterprise"
    }
  }
}
```

### 异常返回

用户名或密码错误：

```json
{
  "code": 40101,
  "message": "用户名或密码错误",
  "data": null
}
```

参数缺失：

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "username",
      "reason": "用户名不能为空"
    }
  ]
}
```

### 权限说明

- 无需登录
- 所有角色均可通过该接口登录

### 状态流转规则

- 不涉及订单状态流转

### 自动化测试关注点

- 正确账号密码登录成功
- 错误密码登录失败
- 不存在用户登录失败
- 缺少用户名或密码时返回参数错误
- 三类角色登录后返回正确 role
- 返回 Token 后可访问需要鉴权的接口

## 4.2 获取当前用户信息接口

### 请求方法

```http
GET /api/v1/auth/me
```

### 请求参数

Header:

```http
Authorization: Bearer <access_token>
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1,
    "username": "enterprise_user",
    "display_name": "企业用户",
    "role": "enterprise",
    "created_at": "2026-05-27T10:00:00+08:00"
  }
}
```

### 异常返回

未登录或 Token 无效：

```json
{
  "code": 40101,
  "message": "未登录或 Token 无效",
  "data": null
}
```

### 权限说明

- 登录用户可访问
- 只能返回当前 Token 对应用户信息

### 状态流转规则

- 不涉及订单状态流转

### 自动化测试关注点

- 有效 Token 返回当前用户
- 无 Token 返回 401
- 伪造或过期 Token 返回 401
- 不同角色返回的 role 正确

## 4.3 创建订单接口

### 请求方法

```http
POST /api/v1/orders
```

### 请求参数

Body:

```json
{
  "title": "办公设备采购订单",
  "customer_name": "上海示例科技有限公司",
  "amount": 58000.0,
  "description": "采购一批办公电脑和显示器。",
  "remark": "希望本月内完成审批。"
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| title | string | 是 | 订单标题，长度 1-100 |
| customer_name | string | 是 | 客户名称，长度 1-100 |
| amount | number | 是 | 订单金额，必须大于 0 |
| description | string | 是 | 订单说明，长度 1-1000 |
| remark | string | 否 | 附加备注，长度 0-500 |

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "title": "办公设备采购订单",
    "customer_name": "上海示例科技有限公司",
    "amount": 58000.0,
    "description": "采购一批办公电脑和显示器。",
    "remark": "希望本月内完成审批。",
    "status": "draft",
    "status_text": "草稿",
    "creator_id": 1,
    "creator_name": "企业用户",
    "created_at": "2026-05-27T10:00:00+08:00",
    "updated_at": "2026-05-27T10:00:00+08:00"
  }
}
```

### 异常返回

金额非法：

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "amount",
      "reason": "金额必须大于 0"
    }
  ]
}
```

无权限：

```json
{
  "code": 40301,
  "message": "当前角色无权创建订单",
  "data": null
}
```

### 权限说明

- 仅企业用户可创建订单
- 运营人员和管理员不可创建订单
- 创建后的订单归属于当前企业用户

### 状态流转规则

- 创建成功后订单状态固定为 `draft`
- 创建订单不生成审批流转记录，可按需要生成业务操作日志

### 自动化测试关注点

- 企业用户创建订单成功
- 创建后状态为 `draft`
- 必填字段缺失返回 400
- 金额为 0、负数、非数字返回 400
- 运营人员和管理员调用返回 403
- 创建后只能由创建人查询到该订单

## 4.4 查询订单列表接口

### 请求方法

```http
GET /api/v1/orders
```

### 请求参数

Query:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| status | string | 否 | 订单状态枚举 |
| keyword | string | 否 | 按标题或客户名称模糊查询 |
| page | integer | 否 | 页码，默认 1 |
| page_size | integer | 否 | 每页数量，默认 10，最大 100 |

请求示例：

```http
GET /api/v1/orders?status=pending_operator_review&page=1&page_size=10
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "items": [
      {
        "id": 1001,
        "title": "办公设备采购订单",
        "customer_name": "上海示例科技有限公司",
        "amount": 58000.0,
        "status": "pending_operator_review",
        "status_text": "待运营审核",
        "creator_id": 1,
        "creator_name": "企业用户",
        "created_at": "2026-05-27T10:00:00+08:00",
        "updated_at": "2026-05-27T10:20:00+08:00"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 10
  }
}
```

### 异常返回

非法状态：

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "status",
      "reason": "订单状态不存在"
    }
  ]
}
```

未登录：

```json
{
  "code": 40101,
  "message": "未登录或 Token 无效",
  "data": null
}
```

### 权限说明

- 企业用户只能查询本人创建的订单
- 运营人员可查询运营审核范围内订单，默认重点查询 `pending_operator_review`
- 管理员可查询全部订单

### 状态流转规则

- 查询接口不改变订单状态

### 自动化测试关注点

- 企业用户只能看到本人订单
- 运营人员能查询待运营审核订单
- 管理员能查询全部订单
- 状态筛选结果正确
- 关键字查询结果正确
- 分页参数边界校验正确
- 非法状态返回 400

## 4.5 查询订单详情接口

### 请求方法

```http
GET /api/v1/orders/{order_id}
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "title": "办公设备采购订单",
    "customer_name": "上海示例科技有限公司",
    "amount": 58000.0,
    "description": "采购一批办公电脑和显示器。",
    "remark": "希望本月内完成审批。",
    "status": "pending_operator_review",
    "status_text": "待运营审核",
    "creator_id": 1,
    "creator_name": "企业用户",
    "created_at": "2026-05-27T10:00:00+08:00",
    "updated_at": "2026-05-27T10:20:00+08:00",
    "ai_summary": {
      "status": "success",
      "content": "该订单为上海示例科技有限公司办公设备采购，金额 58000 元，主要内容为电脑和显示器采购。",
      "generated_at": "2026-05-27T10:22:00+08:00"
    },
    "ai_approval_suggestion": {
      "status": "not_generated",
      "suggestion": null,
      "reason": null,
      "confidence": null,
      "generated_at": null
    },
    "ai_risk": {
      "status": "success",
      "risk_level": "low",
      "risk_tags": [],
      "risk_description": "未识别到明显风险。",
      "generated_at": "2026-05-27T10:23:00+08:00"
    },
    "approval_logs": [
      {
        "id": 501,
        "action": "submit",
        "action_text": "提交订单",
        "operator_id": 1,
        "operator_name": "企业用户",
        "operator_role": "enterprise",
        "from_status": "draft",
        "to_status": "pending_operator_review",
        "comment": "提交运营审核",
        "created_at": "2026-05-27T10:20:00+08:00"
      }
    ]
  }
}
```

### 异常返回

订单不存在：

```json
{
  "code": 40401,
  "message": "订单不存在",
  "data": null
}
```

无权查看：

```json
{
  "code": 40301,
  "message": "无权查看该订单",
  "data": null
}
```

### 权限说明

- 企业用户只能查看本人订单
- 运营人员可查看运营审核范围内订单
- 管理员可查看全部订单

### 状态流转规则

- 查询接口不改变订单状态

### 自动化测试关注点

- 企业用户查看本人订单成功
- 企业用户查看他人订单返回 403
- 管理员查看任意订单成功
- 不存在订单返回 404
- 返回审批记录按时间顺序排列
- AI 结果为空、失败、成功时结构保持一致

## 4.6 保存草稿接口

### 请求方法

```http
PUT /api/v1/orders/{order_id}/draft
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "title": "办公设备采购订单",
  "customer_name": "上海示例科技有限公司",
  "amount": 62000.0,
  "description": "采购一批办公电脑、显示器和会议设备。",
  "remark": "更新采购范围。"
}
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "title": "办公设备采购订单",
    "customer_name": "上海示例科技有限公司",
    "amount": 62000.0,
    "description": "采购一批办公电脑、显示器和会议设备。",
    "remark": "更新采购范围。",
    "status": "draft",
    "status_text": "草稿",
    "updated_at": "2026-05-27T10:15:00+08:00"
  }
}
```

### 异常返回

非草稿状态：

```json
{
  "code": 40901,
  "message": "当前订单状态不允许保存草稿",
  "data": null
}
```

无权修改：

```json
{
  "code": 40301,
  "message": "无权修改该订单",
  "data": null
}
```

### 权限说明

- 仅企业用户可保存本人草稿订单
- 运营人员和管理员不可保存草稿

### 状态流转规则

- 仅 `draft` 状态可保存
- 保存成功后仍为 `draft`
- 保存草稿不生成审批记录，可生成普通操作日志

### 自动化测试关注点

- 创建人保存草稿成功
- 保存后状态仍为 `draft`
- 非创建人保存返回 403
- 非草稿订单保存返回 409
- 金额和必填字段校验生效
- 重复保存不会产生审批流转记录

## 4.7 提交订单接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/submit
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "comment": "提交运营审核"
}
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "from_status": "draft",
    "to_status": "pending_operator_review",
    "status": "pending_operator_review",
    "status_text": "待运营审核",
    "approval_log_id": 501,
    "updated_at": "2026-05-27T10:20:00+08:00"
  }
}
```

### 异常返回

状态不允许：

```json
{
  "code": 40901,
  "message": "只有草稿订单可以提交",
  "data": null
}
```

### 权限说明

- 仅企业用户可提交本人草稿订单
- 运营人员和管理员不可提交订单

### 状态流转规则

- `draft` -> `pending_operator_review`
- 成功后生成审批记录，action 为 `submit`
- `operator_rejected` 和 `admin_rejected` 当前版本不支持重新提交

### 自动化测试关注点

- 草稿订单提交成功
- 提交后状态变为 `pending_operator_review`
- 提交后生成审批记录
- 重复提交返回 409
- 非创建人提交返回 403
- 运营人员和管理员提交返回 403

## 4.8 运营审核接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/operator-review
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "decision": "approve",
  "comment": "订单信息完整，建议进入终审。"
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| decision | string | 是 | approve：通过；reject：驳回 |
| comment | string | 是 | 审核意见，长度 1-500 |

### 返回示例

运营通过：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "from_status": "pending_operator_review",
    "to_status": "pending_admin_review",
    "status": "pending_admin_review",
    "status_text": "待管理员终审",
    "approval_log_id": 502,
    "updated_at": "2026-05-27T11:00:00+08:00"
  }
}
```

运营驳回：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "from_status": "pending_operator_review",
    "to_status": "operator_rejected",
    "status": "operator_rejected",
    "status_text": "运营驳回",
    "approval_log_id": 503,
    "updated_at": "2026-05-27T11:05:00+08:00"
  }
}
```

### 异常返回

状态不允许：

```json
{
  "code": 40901,
  "message": "只有待运营审核订单可以执行运营审核",
  "data": null
}
```

审核意见为空：

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "comment",
      "reason": "审核意见不能为空"
    }
  ]
}
```

### 权限说明

- 仅运营人员可调用
- 企业用户和管理员不可调用

### 状态流转规则

- decision 为 `approve`：`pending_operator_review` -> `pending_admin_review`
- decision 为 `reject`：`pending_operator_review` -> `operator_rejected`
- 成功后生成审批记录
- 非 `pending_operator_review` 状态一律返回 409

### 自动化测试关注点

- 运营审核通过后状态正确
- 运营驳回后状态正确
- 审核意见写入审批记录
- 非运营人员调用返回 403
- 非待运营审核状态调用返回 409
- decision 非法值返回 400
- 重复审核同一订单第二次返回 409

## 4.9 管理员终审接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/admin-review
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "decision": "approve",
  "comment": "终审通过，订单可完成。"
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| decision | string | 是 | approve：通过；reject：驳回 |
| comment | string | 是 | 终审意见，长度 1-500 |

### 返回示例

终审通过：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "from_status": "pending_admin_review",
    "to_status": "completed",
    "status": "completed",
    "status_text": "已完成",
    "approval_log_id": 504,
    "updated_at": "2026-05-27T12:00:00+08:00"
  }
}
```

终审驳回：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "id": 1001,
    "from_status": "pending_admin_review",
    "to_status": "admin_rejected",
    "status": "admin_rejected",
    "status_text": "终审驳回",
    "approval_log_id": 505,
    "updated_at": "2026-05-27T12:05:00+08:00"
  }
}
```

### 异常返回

状态不允许：

```json
{
  "code": 40901,
  "message": "只有待管理员终审订单可以执行终审",
  "data": null
}
```

无权限：

```json
{
  "code": 40301,
  "message": "当前角色无权执行管理员终审",
  "data": null
}
```

### 权限说明

- 仅管理员可调用
- 企业用户和运营人员不可调用

### 状态流转规则

- decision 为 `approve`：`pending_admin_review` -> `completed`
- decision 为 `reject`：`pending_admin_review` -> `admin_rejected`
- 成功后生成审批记录
- 非 `pending_admin_review` 状态一律返回 409

### 自动化测试关注点

- 管理员终审通过后状态为 `completed`
- 管理员终审驳回后状态为 `admin_rejected`
- 终审意见写入审批记录
- 非管理员调用返回 403
- 非待管理员终审状态调用返回 409
- 管理员不能跳过运营审核直接完成订单
- 已完成订单再次终审返回 409

## 4.10 AI 订单摘要生成接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/ai/summary
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "force_regenerate": false
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| force_regenerate | boolean | 否 | 是否强制重新生成，默认 false |

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "order_id": 1001,
    "status": "success",
    "content": "该订单为上海示例科技有限公司办公设备采购，金额 58000 元，主要内容为电脑和显示器采购。",
    "generated_at": "2026-05-27T10:22:00+08:00"
  }
}
```

### 异常返回

AI 服务失败：

```json
{
  "code": 50201,
  "message": "AI 订单摘要生成失败",
  "data": {
    "order_id": 1001,
    "status": "failed",
    "content": null,
    "generated_at": null
  }
}
```

AI 服务超时：

```json
{
  "code": 50401,
  "message": "AI 服务超时",
  "data": {
    "order_id": 1001,
    "status": "failed"
  }
}
```

### 权限说明

- 企业用户可对本人订单生成摘要
- 运营人员可对审核范围内订单生成摘要
- 管理员可对全部订单生成摘要

### 状态流转规则

- 不改变订单审批状态
- 仅更新订单关联的 AI 摘要结果和生成状态
- AI 失败不影响人工审批流程

### 自动化测试关注点

- 正常订单生成摘要成功
- 摘要字段结构稳定
- 摘要内容与订单基本信息相关
- 无权限订单返回 403
- 不存在订单返回 404
- AI 超时返回 504 并记录 failed 状态
- `force_regenerate=false` 时已有成功结果可直接返回缓存结果
- `force_regenerate=true` 时应重新生成

## 4.11 AI 审批建议接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/ai/approval-suggestion
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "force_regenerate": false
}
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "order_id": 1001,
    "status": "success",
    "suggestion": "manual_review",
    "suggestion_text": "建议人工复核",
    "reason": "订单金额较高，建议结合客户信息和采购明细进一步确认。",
    "confidence": "medium",
    "generated_at": "2026-05-27T10:25:00+08:00"
  }
}
```

字段枚举：

| 字段 | 枚举值 | 说明 |
| --- | --- | --- |
| suggestion | approve | 建议通过 |
| suggestion | manual_review | 建议人工复核 |
| suggestion | reject | 建议驳回 |
| confidence | high | 高 |
| confidence | medium | 中 |
| confidence | low | 低 |

### 异常返回

AI 返回格式错误：

```json
{
  "code": 50201,
  "message": "AI 审批建议返回格式错误",
  "data": {
    "order_id": 1001,
    "status": "failed"
  }
}
```

### 权限说明

- 企业用户可查看并生成本人订单的 AI 审批建议
- 运营人员可对审核范围内订单生成 AI 审批建议
- 管理员可对全部订单生成 AI 审批建议

### 状态流转规则

- 不改变订单审批状态
- AI 审批建议不能自动触发通过或驳回
- 最终状态必须由运营审核接口或管理员终审接口改变

### 自动化测试关注点

- 返回 suggestion、reason、confidence 字段
- 高风险或高金额订单建议人工复核或驳回
- AI 建议不改变订单状态
- AI 建议与人工审批结果可以不一致
- AI 返回非法枚举时接口应落 failed 状态
- AI 服务异常不阻塞人工审核接口

## 4.12 AI 风险识别接口

### 请求方法

```http
POST /api/v1/orders/{order_id}/ai/risk
```

### 请求参数

Path:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 是 | 订单 ID |

Body:

```json
{
  "force_regenerate": false
}
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "order_id": 1001,
    "status": "success",
    "risk_level": "medium",
    "risk_level_text": "中",
    "risk_tags": [
      "金额异常",
      "描述含糊"
    ],
    "risk_description": "订单金额较高，且订单说明缺少具体采购明细，建议人工复核。",
    "generated_at": "2026-05-27T10:23:00+08:00"
  }
}
```

字段枚举：

| 字段 | 枚举值 | 说明 |
| --- | --- | --- |
| risk_level | low | 低 |
| risk_level | medium | 中 |
| risk_level | high | 高 |

### 异常返回

AI 服务失败：

```json
{
  "code": 50201,
  "message": "AI 风险识别失败",
  "data": {
    "order_id": 1001,
    "status": "failed",
    "risk_level": null,
    "risk_tags": [],
    "risk_description": null
  }
}
```

### 权限说明

- 企业用户可对本人订单执行风险识别
- 运营人员可对审核范围内订单执行风险识别
- 管理员可对全部订单执行风险识别

### 状态流转规则

- 不改变订单审批状态
- 仅更新订单关联的 AI 风险识别结果
- 风险等级不直接决定订单通过或驳回

### 自动化测试关注点

- 正常订单返回低风险
- 高金额订单识别金额异常
- 信息不完整订单识别信息不完整
- 包含敏感词订单识别对应风险标签
- AI 风险识别结果不改变订单状态
- AI 返回空内容时记录 failed 状态

## 4.13 操作日志查询接口

### 请求方法

```http
GET /api/v1/operation-logs
```

### 请求参数

Query:

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| order_id | integer | 否 | 按订单 ID 查询 |
| operator_id | integer | 否 | 按操作人查询 |
| action | string | 否 | 按操作动作查询 |
| page | integer | 否 | 页码，默认 1 |
| page_size | integer | 否 | 每页数量，默认 10，最大 100 |

请求示例：

```http
GET /api/v1/operation-logs?order_id=1001&page=1&page_size=10
```

### 返回示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "items": [
      {
        "id": 501,
        "order_id": 1001,
        "action": "submit",
        "action_text": "提交订单",
        "operator_id": 1,
        "operator_name": "企业用户",
        "operator_role": "enterprise",
        "from_status": "draft",
        "to_status": "pending_operator_review",
        "comment": "提交运营审核",
        "created_at": "2026-05-27T10:20:00+08:00"
      },
      {
        "id": 7001,
        "order_id": 1001,
        "action": "ai_risk_generate",
        "action_text": "AI 风险识别",
        "operator_id": 2,
        "operator_name": "运营人员",
        "operator_role": "operator",
        "from_status": "pending_operator_review",
        "to_status": "pending_operator_review",
        "comment": "AI 风险识别生成成功",
        "created_at": "2026-05-27T10:23:00+08:00"
      }
    ],
    "total": 2,
    "page": 1,
    "page_size": 10
  }
}
```

### 异常返回

无权限：

```json
{
  "code": 40301,
  "message": "当前角色无权查询操作日志",
  "data": null
}
```

非法分页参数：

```json
{
  "code": 40001,
  "message": "请求参数错误",
  "data": null,
  "errors": [
    {
      "field": "page_size",
      "reason": "每页数量不能超过 100"
    }
  ]
}
```

### 权限说明

- 管理员可查询全部操作日志
- 运营人员可查询与运营审核范围相关的订单日志
- 企业用户仅可查询本人订单相关日志

### 状态流转规则

- 查询接口不改变订单状态
- 日志中的 `from_status` 和 `to_status` 用于验证状态流转
- AI 生成类日志的 `from_status` 和 `to_status` 应保持一致

### 自动化测试关注点

- 提交、运营审核、管理员终审均生成日志
- 日志记录操作人、角色、动作、前后状态和时间
- 企业用户不能查询他人订单日志
- 管理员可查询全部日志
- 按 order_id、operator_id、action 筛选正确
- 分页参数校验正确

## 5. 推荐 SQLite 表设计

### 5.1 users

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | INTEGER PRIMARY KEY | 用户 ID |
| username | TEXT UNIQUE NOT NULL | 用户名 |
| password_hash | TEXT NOT NULL | 密码哈希 |
| display_name | TEXT NOT NULL | 展示名称 |
| role | TEXT NOT NULL | enterprise / operator / admin |
| created_at | TEXT NOT NULL | 创建时间 |

### 5.2 orders

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | INTEGER PRIMARY KEY | 订单 ID |
| title | TEXT NOT NULL | 订单标题 |
| customer_name | TEXT NOT NULL | 客户名称 |
| amount | REAL NOT NULL | 订单金额 |
| description | TEXT NOT NULL | 订单说明 |
| remark | TEXT | 附加备注 |
| status | TEXT NOT NULL | 订单状态 |
| creator_id | INTEGER NOT NULL | 创建人 ID |
| created_at | TEXT NOT NULL | 创建时间 |
| updated_at | TEXT NOT NULL | 更新时间 |

### 5.3 approval_logs

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | INTEGER PRIMARY KEY | 日志 ID |
| order_id | INTEGER NOT NULL | 订单 ID |
| action | TEXT NOT NULL | 操作动作 |
| operator_id | INTEGER NOT NULL | 操作人 ID |
| operator_role | TEXT NOT NULL | 操作人角色 |
| from_status | TEXT NOT NULL | 操作前状态 |
| to_status | TEXT NOT NULL | 操作后状态 |
| comment | TEXT | 操作意见 |
| created_at | TEXT NOT NULL | 创建时间 |

### 5.4 ai_results

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | INTEGER PRIMARY KEY | AI 结果 ID |
| order_id | INTEGER NOT NULL | 订单 ID |
| result_type | TEXT NOT NULL | summary / approval_suggestion / risk |
| status | TEXT NOT NULL | 生成状态 |
| content_json | TEXT | JSON 字符串结果 |
| error_message | TEXT | 失败原因 |
| generated_at | TEXT | 生成时间 |
| updated_at | TEXT NOT NULL | 更新时间 |

## 6. 接口自动化测试建议

### 6.1 核心正向链路

1. 企业用户登录
2. 企业用户创建订单
3. 企业用户保存草稿
4. 企业用户提交订单
5. 运营人员登录
6. 运营审核通过
7. 管理员登录
8. 管理员终审通过
9. 查询订单详情验证状态为 `completed`
10. 查询操作日志验证完整流转

### 6.2 核心反向链路

- 运营驳回链路：`draft` -> `pending_operator_review` -> `operator_rejected`
- 管理员驳回链路：`draft` -> `pending_operator_review` -> `pending_admin_review` -> `admin_rejected`

### 6.3 权限测试矩阵

| 接口 | 企业用户 | 运营人员 | 管理员 |
| --- | --- | --- | --- |
| 创建订单 | 允许 | 禁止 | 禁止 |
| 保存草稿 | 允许本人草稿 | 禁止 | 禁止 |
| 提交订单 | 允许本人草稿 | 禁止 | 禁止 |
| 运营审核 | 禁止 | 允许 | 禁止 |
| 管理员终审 | 禁止 | 禁止 | 允许 |
| 查询订单详情 | 本人订单 | 审核范围订单 | 全部订单 |
| 操作日志查询 | 本人订单日志 | 审核范围日志 | 全部日志 |

### 6.4 AI Mock 测试建议

- 使用环境变量开启 AI Mock 模式，例如 `AI_MOCK_ENABLED=true`
- 为摘要、审批建议、风险识别分别准备稳定 Mock 返回
- 为 AI 超时、空内容、格式错误准备异常 Mock 场景
- 接口自动化中优先验证结构、状态和流程不被 AI 结果破坏

### 6.5 幂等和并发测试建议

- 同一草稿订单重复提交，第一次成功，第二次返回 409
- 同一待运营审核订单重复审核，第一次成功，第二次返回 409
- 同一待管理员终审订单重复终审，第一次成功，第二次返回 409
- 并发审核同一订单时只能有一个请求成功
- AI 生成接口重复调用时应遵循 `force_regenerate` 规则
