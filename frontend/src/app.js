import {
  adminReview,
  clearSession,
  createOrder,
  fetchCurrentUser,
  fetchOrder,
  fetchOrders,
  generateAiRisk,
  generateAiSuggestion,
  generateAiSummary,
  getStoredUser,
  getToken,
  login,
  operatorReview,
  saveDraft,
  saveSession,
  submitOrder,
} from "./api.js?v=20260528-ai";

const app = document.querySelector("#app");

const roleHome = { enterprise: "#/app/orders", operator: "#/app/operator-review", admin: "#/app/admin-review" };
const roleLabels = { enterprise: "企业用户", operator: "运营人员", admin: "管理员" };
const statusOptions = [["", "全部状态"], ["draft", "草稿"], ["pending_operator_review", "待运营审核"], ["operator_rejected", "运营驳回"], ["pending_admin_review", "待管理员终审"], ["admin_rejected", "终审驳回"], ["completed", "已完成"]];
const statusLabels = Object.fromEntries(statusOptions.filter(([value]) => value));
const menuByRole = {
  enterprise: [{ href: "#/app/orders", label: "订单列表", icon: "list" }, { href: "#/app/new-order", label: "新建订单", icon: "plus" }],
  operator: [{ href: "#/app/operator-review", label: "运营审核", icon: "check" }],
  admin: [{ href: "#/app/admin-review", label: "管理员终审", icon: "shield" }, { href: "#/app/all-orders", label: "全部订单", icon: "list" }],
};
const iconPath = {
  list: "M8 7h8M8 12h8M8 17h8M4 7h.01M4 12h.01M4 17h.01",
  plus: "M12 5v14M5 12h14",
  check: "M5 13l4 4L19 7",
  shield: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6l7-3z",
  logout: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
  search: "M21 21l-4.3-4.3M10 18a8 8 0 1 1 0-16 8 8 0 0 1 0 16z",
};
function icon(name) { return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${iconPath[name]}" /></svg>`; }
function route() { return window.location.hash || "#/login"; }
function navigate(hash) { window.location.hash = hash; }
function escapeHtml(value = "") { return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#039;"); }
function money(value) { return Number(value || 0).toLocaleString("zh-CN", { style: "currency", currency: "CNY" }); }
function getRouteInfo(hash) {
  const clean = hash.split("?")[0];
  let match = clean.match(/^#\/app\/orders\/(\d+)\/edit$/);
  if (match) return { name: "edit-order", orderId: match[1], title: "编辑草稿" };
  match = clean.match(/^#\/app\/orders\/(\d+)$/);
  if (match) return { name: "order-detail", orderId: match[1], title: "订单详情" };
  return { "#/app/orders": { name: "orders", title: "订单列表" }, "#/app/new-order": { name: "new-order", title: "新建订单" }, "#/app/operator-review": { name: "operator-review", title: "运营审核" }, "#/app/admin-review": { name: "admin-review", title: "管理员终审" }, "#/app/all-orders": { name: "all-orders", title: "全部订单" } }[clean] || { name: "unknown", title: "工作台" };
}
function canAccess(routeInfo, role) {
  return ({ enterprise: ["orders", "new-order", "order-detail", "edit-order"], operator: ["operator-review", "order-detail"], admin: ["admin-review", "all-orders", "order-detail"] }[role] || []).includes(routeInfo.name);
}
async function requireUser() {
  if (!getToken()) { navigate("#/login"); return null; }
  try { const user = await fetchCurrentUser(); window.localStorage.setItem("approval_current_user", JSON.stringify(user)); return user; } catch { navigate("#/login"); return null; }
}
function setWorkspace(html) { app.querySelector("[data-view]").innerHTML = html; }
function showToast(message, type = "success") {
  const toast = app.querySelector("[data-toast]");
  if (!toast) return;
  toast.textContent = message;
  toast.className = `toast ${type}`;
  toast.hidden = false;
  window.setTimeout(() => { toast.hidden = true; }, 2600);
}

function renderLogin() {
  app.innerHTML = `
    <main class="login-shell">
      <section class="login-panel" aria-labelledby="login-title">
        <div class="brand-row"><img src="./assets/flow-mark.svg" alt="" class="brand-mark" /><div><p class="eyebrow">AI 订单审批流</p><h1 id="login-title">登录工作台</h1></div></div>
        <form class="login-form" data-login-form>
          <label><span>用户名</span><input name="username" autocomplete="username" value="enterprise_user" required /></label>
          <label><span>密码</span><input name="password" type="password" autocomplete="current-password" value="password123" required /></label>
          <p class="error-message" data-error hidden></p><button class="primary-button" type="submit">登录</button>
        </form>
        <div class="account-strip" aria-label="测试账号"><button type="button" data-account="enterprise_user">企业用户</button><button type="button" data-account="operator_user">运营人员</button><button type="button" data-account="admin_user">管理员</button></div>
      </section>
      <aside class="login-aside"><h2>审批链路验证入口</h2><p>使用三类固定测试账号进入对应工作台，前端会保存 Token 并在刷新后校验当前用户。</p></aside>
    </main>`;
  const form = app.querySelector("[data-login-form]");
  const error = app.querySelector("[data-error]");
  app.querySelectorAll("[data-account]").forEach((button) => button.addEventListener("click", () => { form.elements.username.value = button.dataset.account; form.elements.password.value = "password123"; form.elements.username.focus(); }));
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); error.hidden = true; const button = form.querySelector("button[type='submit']"); button.disabled = true;
    try { const data = await login(form.elements.username.value.trim(), form.elements.password.value); saveSession(data); navigate(roleHome[data.user.role]); }
    catch (err) { error.textContent = err.payload?.message || "登录失败，请检查账号和密码"; error.hidden = false; }
    finally { button.disabled = false; }
  });
}

function renderShell(user, routeInfo) {
  const items = menuByRole[user.role] || [];
  app.innerHTML = `<div class="app-shell"><aside class="sidebar"><div class="brand-row compact"><img src="./assets/flow-mark.svg" alt="" class="brand-mark" /><div><p class="eyebrow">Approval QA</p><strong>订单审批测试台</strong></div></div><nav class="nav-menu" aria-label="角色菜单">${items.map((item) => `<a class="${item.href === route().split("?")[0] ? "active" : ""}" href="${item.href}">${icon(item.icon)}<span>${item.label}</span></a>`).join("")}</nav></aside><main class="workspace"><header class="topbar"><div><p class="eyebrow">${roleLabels[user.role]}</p><h1>${routeInfo.title}</h1></div><div class="user-chip"><span>${escapeHtml(user.display_name)}</span><button class="icon-button" type="button" title="退出登录" data-logout>${icon("logout")}</button></div></header><div class="toast" data-toast hidden></div><section data-view></section></main></div>`;
  app.querySelector("[data-logout]").addEventListener("click", () => { clearSession(); navigate("#/login"); });
}

function orderRow(order, mode) {
  const action = mode === "operator" ? "审核" : mode === "admin" ? "终审" : "详情";
  return `<tr><td><strong>${escapeHtml(order.title)}</strong><small>#${order.id} / ${escapeHtml(order.creator_name || "-")}</small></td><td>${escapeHtml(order.customer_name)}</td><td>${money(order.amount)}</td><td><span class="status-pill status-${order.status}">${escapeHtml(order.status_text || statusLabels[order.status] || order.status)}</span></td><td>${escapeHtml(order.updated_at || order.created_at || "-")}</td><td><a class="text-link" href="#/app/orders/${order.id}">${action}</a></td></tr>`;
}
async function renderOrderList({ user, mode }) {
  const params = new URLSearchParams(route().split("?")[1] || "");
  const page = Number(params.get("page") || 1);
  const status = params.get("status") || (mode === "operator" ? "pending_operator_review" : mode === "admin" ? "pending_admin_review" : "");
  const keyword = params.get("keyword") || "";
  const data = await fetchOrders({ status, keyword, page, page_size: 8 });
  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
  setWorkspace(`<div class="toolbar"><form class="filters" data-filter-form><label><span>状态</span><select name="status">${statusOptions.map(([value, label]) => `<option value="${value}" ${value === status ? "selected" : ""}>${label}</option>`).join("")}</select></label><label><span>关键字</span><input name="keyword" value="${escapeHtml(keyword)}" placeholder="标题或客户名称" /></label><button class="secondary-button" type="submit">${icon("search")}查询</button></form>${user.role === "enterprise" ? `<a class="primary-link" href="#/app/new-order">${icon("plus")}新建订单</a>` : ""}</div><div class="table-card"><table><thead><tr><th>订单</th><th>客户</th><th>金额</th><th>状态</th><th>更新时间</th><th>操作</th></tr></thead><tbody>${data.items.length ? data.items.map((order) => orderRow(order, mode)).join("") : `<tr><td colspan="6" class="empty-cell">暂无订单</td></tr>`}</tbody></table></div><div class="pager"><button type="button" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>上一页</button><span>第 ${data.page} / ${totalPages} 页，共 ${data.total} 条</span><button type="button" data-page="${page + 1}" ${page >= totalPages ? "disabled" : ""}>下一页</button></div>`);
  const base = mode === "operator" ? "#/app/operator-review" : mode === "admin" ? "#/app/admin-review" : mode === "all" ? "#/app/all-orders" : "#/app/orders";
  app.querySelector("[data-filter-form]").addEventListener("submit", (event) => { event.preventDefault(); const form = event.currentTarget; const next = new URLSearchParams(); if (form.elements.status.value) next.set("status", form.elements.status.value); if (form.elements.keyword.value.trim()) next.set("keyword", form.elements.keyword.value.trim()); next.set("page", "1"); navigate(`${base}?${next.toString()}`); });
  app.querySelectorAll("[data-page]").forEach((button) => button.addEventListener("click", () => { const next = new URLSearchParams(params); next.set("page", button.dataset.page); navigate(`${base}?${next.toString()}`); }));
}

function orderPayloadFromForm(form) { return { title: form.elements.title.value.trim(), customer_name: form.elements.customer_name.value.trim(), amount: Number(form.elements.amount.value), description: form.elements.description.value.trim(), remark: form.elements.remark.value.trim() }; }
function validateOrderPayload(payload) { const errors = []; if (!payload.title) errors.push("订单标题不能为空"); if (!payload.customer_name) errors.push("客户名称不能为空"); if (!Number.isFinite(payload.amount) || payload.amount <= 0) errors.push("订单金额必须大于 0"); if (!payload.description) errors.push("订单说明不能为空"); return errors; }
async function renderOrderForm({ orderId }) {
  const editing = Boolean(orderId);
  const order = editing ? await fetchOrder(orderId) : {};
  if (editing && order.status !== "draft") { setWorkspace(`<div class="notice-panel danger">只有草稿订单可以编辑。</div>`); return; }
  setWorkspace(`<form class="form-panel" data-order-form><div class="form-grid"><label><span>订单标题</span><input name="title" value="${escapeHtml(order.title || "")}" maxlength="100" required /></label><label><span>客户名称</span><input name="customer_name" value="${escapeHtml(order.customer_name || "")}" maxlength="100" required /></label><label><span>订单金额</span><input name="amount" type="number" min="0.01" step="0.01" value="${escapeHtml(order.amount || "")}" required /></label></div><label><span>订单说明</span><textarea name="description" maxlength="1000" required>${escapeHtml(order.description || "")}</textarea></label><label><span>备注</span><textarea name="remark" maxlength="500">${escapeHtml(order.remark || "")}</textarea></label><p class="error-message" data-form-error hidden></p><div class="actions"><button class="secondary-button" type="submit" data-action="draft">保存草稿</button><button class="primary-button" type="submit" data-action="submit">提交审核</button></div></form>`);
  let action = "draft";
  app.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", () => { action = button.dataset.action; }));
  app.querySelector("[data-order-form]").addEventListener("submit", async (event) => { event.preventDefault(); const form = event.currentTarget; const error = form.querySelector("[data-form-error]"); error.hidden = true; const payload = orderPayloadFromForm(form); const errors = validateOrderPayload(payload); if (errors.length) { error.textContent = errors.join("；"); error.hidden = false; return; } try { const saved = editing ? await saveDraft(orderId, payload) : await createOrder(payload); if (action === "submit") { await submitOrder(saved.id, "提交运营审核"); showToast("订单已提交运营审核"); } else { showToast("草稿已保存"); } navigate(`#/app/orders/${saved.id}`); } catch (err) { error.textContent = err.payload?.message || err.message; error.hidden = false; } });
}

function renderApprovalLogs(logs) { return `<section class="log-section"><h3>审批记录</h3>${logs.length ? `<ol class="timeline">${logs.map((log) => `<li><strong>${escapeHtml(log.action_text || log.action)}</strong><span>${escapeHtml(log.operator_name || "-")} / ${escapeHtml(roleLabels[log.operator_role] || log.operator_role || "-")}</span><p>${escapeHtml(log.comment || "无意见")}</p><small>${escapeHtml(log.from_status)} -> ${escapeHtml(log.to_status)} · ${escapeHtml(log.created_at || "-")}</small></li>`).join("")}</ol>` : `<p class="muted">暂无审批记录</p>`}</section>`; }
const aiStatusLabels = { not_generated: "未生成", generating: "生成中", success: "生成成功", failed: "生成失败" };
const suggestionLabels = { approve: "建议通过", manual_review: "建议人工复核", reject: "建议驳回" };
const confidenceLabels = { high: "高", medium: "中", low: "低" };
const riskLevelLabels = { low: "低风险", medium: "中风险", high: "高风险" };
function aiStatusBadge(status = "not_generated") { return `<span class="ai-status ${status}">${escapeHtml(aiStatusLabels[status] || status)}</span>`; }
function renderAiSnapshot(order) {
  const summary = order.ai_summary || {};
  const suggestion = order.ai_approval_suggestion || {};
  const risk = order.ai_risk || {};
  const summaryStatus = summary.status || "not_generated";
  const suggestionStatus = suggestion.status || "not_generated";
  const riskStatus = risk.status || "not_generated";
  const riskLevel = risk.risk_level || "low";
  const riskTags = risk.risk_tags || [];
  return `<section class="ai-panel"><div class="ai-panel-head"><h3>AI 辅助信息</h3><p>AI 结果仅供人工审批参考，不会自动触发通过或驳回。</p></div><article class="ai-card"><div class="ai-card-head"><div><span class="muted">订单摘要</span>${aiStatusBadge(summaryStatus)}</div><div class="ai-actions"><button class="secondary-button small-button" type="button" data-ai-action="summary" data-force="false">生成摘要</button><button class="secondary-button small-button" type="button" data-ai-action="summary" data-force="true">重新生成</button></div></div><p class="${summaryStatus === "failed" ? "danger-text" : ""}">${escapeHtml(summary.content || (summaryStatus === "failed" ? "摘要生成失败，可重新生成。" : "尚未生成摘要。"))}</p>${summary.generated_at ? `<small>生成时间：${escapeHtml(summary.generated_at)}</small>` : ""}</article><article class="ai-card"><div class="ai-card-head"><div><span class="muted">审批建议</span>${aiStatusBadge(suggestionStatus)}</div><div class="ai-actions"><button class="secondary-button small-button" type="button" data-ai-suggestion-modal>查看 AI 建议</button><button class="secondary-button small-button" type="button" data-ai-action="suggestion" data-force="${suggestionStatus === "success" ? "true" : "false"}">${suggestionStatus === "success" ? "重新生成" : "生成建议"}</button></div></div><p class="${suggestionStatus === "failed" ? "danger-text" : ""}">${escapeHtml(suggestion.suggestion_text || suggestionLabels[suggestion.suggestion] || (suggestionStatus === "failed" ? "建议生成失败，可重新生成。" : "尚未生成审批建议。"))}</p>${suggestion.confidence ? `<small>置信度：${escapeHtml(confidenceLabels[suggestion.confidence] || suggestion.confidence)}</small>` : ""}</article><article class="ai-card"><div class="ai-card-head"><div><span class="muted">风险识别</span>${aiStatusBadge(riskStatus)}</div><div class="ai-actions"><button class="secondary-button small-button" type="button" data-ai-action="risk" data-force="${riskStatus === "success" ? "true" : "false"}">${riskStatus === "success" ? "重新识别" : "生成风险"}</button></div></div><div class="risk-line"><span class="risk-level ${riskLevel}">${escapeHtml(riskLevelLabels[riskLevel] || "未识别")}</span>${riskTags.length ? riskTags.map((tag) => `<span class="risk-tag">${escapeHtml(tag)}</span>`).join("") : `<span class="risk-tag quiet">暂无风险标签</span>`}</div><p class="${riskStatus === "failed" ? "danger-text" : ""}">${escapeHtml(risk.risk_description || (riskStatus === "failed" ? "风险识别失败，可重新识别。" : "尚未生成风险说明。"))}</p>${risk.generated_at ? `<small>生成时间：${escapeHtml(risk.generated_at)}</small>` : ""}</article></section>`;
}
function openSuggestionModal(suggestion = {}) {
  closeSuggestionModal();
  const status = suggestion.status || "not_generated";
  const modal = document.createElement("div");
  modal.className = "modal-backdrop";
  modal.dataset.aiModal = "true";
  modal.innerHTML = `<section class="modal-dialog" role="dialog" aria-modal="true" aria-labelledby="ai-suggestion-title"><div class="modal-header"><div><h2 id="ai-suggestion-title">AI 审批建议</h2>${aiStatusBadge(status)}</div><button class="icon-button" type="button" title="关闭" data-close-modal>×</button></div><div class="modal-body"><dl class="suggestion-grid"><div><dt>建议类型</dt><dd>${escapeHtml(suggestion.suggestion_text || suggestionLabels[suggestion.suggestion] || "未生成")}</dd></div><div><dt>置信度</dt><dd>${escapeHtml(confidenceLabels[suggestion.confidence] || suggestion.confidence || "未生成")}</dd></div></dl><h3>建议理由</h3><p class="${status === "failed" ? "danger-text" : ""}">${escapeHtml(suggestion.reason || (status === "failed" ? "AI 建议生成失败，请重新生成。" : "尚未生成建议理由。"))}</p><p class="reference-note">AI 建议仅供参考，不会自动触发通过或驳回，最终审批仍由人工操作。</p></div><div class="modal-footer"><button class="primary-button" type="button" data-close-modal>知道了</button></div></section>`;
  app.appendChild(modal);
  modal.querySelectorAll("[data-close-modal]").forEach((button) => button.addEventListener("click", closeSuggestionModal));
  modal.addEventListener("click", (event) => { if (event.target === modal) closeSuggestionModal(); });
}
function closeSuggestionModal() { app.querySelector("[data-ai-modal]")?.remove(); }
function bindAiActions(order, user, routeOrderId) {
  app.querySelector("[data-ai-suggestion-modal]")?.addEventListener("click", () => openSuggestionModal(order.ai_approval_suggestion || {}));
  app.querySelectorAll("[data-ai-action]").forEach((button) => button.addEventListener("click", async () => {
    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = "生成中...";
    const force = button.dataset.force === "true";
    try {
      if (button.dataset.aiAction === "summary") await generateAiSummary(order.id, force);
      if (button.dataset.aiAction === "suggestion") await generateAiSuggestion(order.id, force);
      if (button.dataset.aiAction === "risk") await generateAiRisk(order.id, force);
      showToast("AI 结果已更新");
      await renderOrderDetail({ user, orderId: routeOrderId });
    } catch (err) {
      showToast(err.payload?.message || err.message || "AI 生成失败", "error");
      await renderOrderDetail({ user, orderId: routeOrderId });
    } finally {
      button.disabled = false;
      button.textContent = originalText;
    }
  }));
}
function reviewForm(type) { const label = type === "operator" ? "审核意见" : "终审意见"; return `<form class="review-form" data-review-form="${type}"><label><span>${label}</span><textarea name="comment" required placeholder="请输入不少于 1 个字符的意见"></textarea></label><div class="actions"><button class="secondary-button" type="submit" data-decision="reject">驳回</button><button class="primary-button" type="submit" data-decision="approve">通过</button></div></form>`; }
function bindReviewForm(type, orderId, user, routeOrderId) { const form = app.querySelector(`[data-review-form="${type}"]`); if (!form) return; let decision = "approve"; form.querySelectorAll("[data-decision]").forEach((button) => button.addEventListener("click", () => { decision = button.dataset.decision; })); form.addEventListener("submit", async (event) => { event.preventDefault(); const comment = form.elements.comment.value.trim(); if (!comment) { showToast("审批意见不能为空", "error"); return; } try { if (type === "operator") await operatorReview(orderId, decision, comment); else await adminReview(orderId, decision, comment); showToast("审批操作已完成"); await renderOrderDetail({ user, orderId: routeOrderId }); } catch (err) { showToast(err.payload?.message || err.message, "error"); } }); }
async function renderOrderDetail({ user, orderId }) {
  const order = await fetchOrder(orderId);
  const canEdit = user.role === "enterprise" && order.status === "draft";
  const canOperatorReview = user.role === "operator" && order.status === "pending_operator_review";
  const canAdminReview = user.role === "admin" && order.status === "pending_admin_review";
  setWorkspace(`<div class="detail-layout"><section class="detail-main"><div class="section-head"><div><h2>${escapeHtml(order.title)}</h2><p>#${order.id} / ${escapeHtml(order.creator_name || "-")}</p></div><span class="status-pill status-${order.status}">${escapeHtml(order.status_text || statusLabels[order.status] || order.status)}</span></div><dl class="detail-grid"><div><dt>客户名称</dt><dd>${escapeHtml(order.customer_name)}</dd></div><div><dt>订单金额</dt><dd>${money(order.amount)}</dd></div><div><dt>创建时间</dt><dd>${escapeHtml(order.created_at || "-")}</dd></div><div><dt>更新时间</dt><dd>${escapeHtml(order.updated_at || "-")}</dd></div></dl><div class="text-block"><h3>订单说明</h3><p>${escapeHtml(order.description)}</p></div><div class="text-block"><h3>备注</h3><p>${escapeHtml(order.remark || "无")}</p></div>${renderApprovalLogs(order.approval_logs || [])}</section><aside class="side-panel"><h3>可用操作</h3><div class="actions vertical">${canEdit ? `<a class="secondary-link" href="#/app/orders/${order.id}/edit">编辑草稿</a><button class="primary-button" data-submit-order>提交审核</button>` : ""}${canOperatorReview ? reviewForm("operator") : ""}${canAdminReview ? reviewForm("admin") : ""}${!canEdit && !canOperatorReview && !canAdminReview ? `<p class="muted">当前状态下无可执行操作。</p>` : ""}</div>${renderAiSnapshot(order)}</aside></div>`);
  const submitButton = app.querySelector("[data-submit-order]");
  if (submitButton) submitButton.addEventListener("click", async () => { try { await submitOrder(order.id, "提交运营审核"); showToast("订单已提交运营审核"); await renderOrderDetail({ user, orderId }); } catch (err) { showToast(err.payload?.message || err.message, "error"); } });
  bindReviewForm("operator", order.id, user, orderId);
  bindReviewForm("admin", order.id, user, orderId);
  bindAiActions(order, user, orderId);
}

async function renderContent(user, routeInfo) {
  if (routeInfo.name === "orders") return renderOrderList({ user, mode: "enterprise" });
  if (routeInfo.name === "all-orders") return renderOrderList({ user, mode: "all" });
  if (routeInfo.name === "operator-review") return renderOrderList({ user, mode: "operator" });
  if (routeInfo.name === "admin-review") return renderOrderList({ user, mode: "admin" });
  if (routeInfo.name === "new-order") return renderOrderForm({});
  if (routeInfo.name === "edit-order") return renderOrderForm({ orderId: routeInfo.orderId });
  if (routeInfo.name === "order-detail") return renderOrderDetail({ user, orderId: routeInfo.orderId });
  setWorkspace(`<div class="notice-panel danger">页面不存在。</div>`);
}
async function render() {
  const currentRoute = route();
  if (currentRoute === "#/login") { const cachedUser = getStoredUser(); if (getToken() && cachedUser?.role) { navigate(roleHome[cachedUser.role]); return; } renderLogin(); return; }
  const user = await requireUser(); if (!user) return;
  const routeInfo = getRouteInfo(currentRoute);
  if (!canAccess(routeInfo, user.role)) { navigate(roleHome[user.role]); return; }
  renderShell(user, routeInfo);
  try { await renderContent(user, routeInfo); } catch (err) { setWorkspace(`<div class="notice-panel danger">${escapeHtml(err.payload?.message || err.message || "页面加载失败")}</div>`); }
}
window.addEventListener("hashchange", render);
render();
