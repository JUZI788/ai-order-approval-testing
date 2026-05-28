const defaultApiBaseUrl = ["localhost", "127.0.0.1"].includes(window.location.hostname)
  ? "http://127.0.0.1:8000/api/v1"
  : "/api/v1";
const API_BASE_URL = window.localStorage.getItem("apiBaseUrl") || defaultApiBaseUrl;
const TOKEN_KEY = "approval_access_token";
const USER_KEY = "approval_current_user";

export function getToken() {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const raw = window.localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function saveSession({ access_token, user }) {
  window.localStorage.setItem(TOKEN_KEY, access_token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

export async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  const payload = await response.json();

  if (response.status === 401) {
    clearSession();
  }

  if (!response.ok || payload.code !== 0) {
    const error = new Error(payload.message || "请求失败");
    error.status = response.status;
    error.payload = payload;
    throw error;
  }

  return payload.data;
}

export async function login(username, password) {
  return request("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function fetchCurrentUser() {
  return request("/auth/me");
}

function toQuery(params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      query.set(key, value);
    }
  });
  const text = query.toString();
  return text ? `?${text}` : "";
}

export async function fetchOrders(params = {}) {
  return request(`/orders${toQuery(params)}`);
}

export async function fetchOrder(orderId) {
  return request(`/orders/${orderId}`);
}

export async function createOrder(payload) {
  return request("/orders", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function saveDraft(orderId, payload) {
  return request(`/orders/${orderId}/draft`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function submitOrder(orderId, comment = "提交运营审核") {
  return request(`/orders/${orderId}/submit`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export async function operatorReview(orderId, decision, comment) {
  return request(`/orders/${orderId}/operator-review`, {
    method: "POST",
    body: JSON.stringify({ decision, comment }),
  });
}

export async function adminReview(orderId, decision, comment) {
  return request(`/orders/${orderId}/admin-review`, {
    method: "POST",
    body: JSON.stringify({ decision, comment }),
  });
}

export async function generateAiSummary(orderId, force_regenerate = false) {
  return request(`/orders/${orderId}/ai/summary`, {
    method: "POST",
    body: JSON.stringify({ force_regenerate }),
  });
}

export async function generateAiSuggestion(orderId, force_regenerate = false) {
  return request(`/orders/${orderId}/ai/approval-suggestion`, {
    method: "POST",
    body: JSON.stringify({ force_regenerate }),
  });
}

export async function generateAiRisk(orderId, force_regenerate = false) {
  return request(`/orders/${orderId}/ai/risk`, {
    method: "POST",
    body: JSON.stringify({ force_regenerate }),
  });
}
