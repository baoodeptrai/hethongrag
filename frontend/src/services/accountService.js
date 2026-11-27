import { getApiBaseUrl } from "./chatService";

export const ACCOUNT_TOKEN_KEY = "uniassist-account-token-v1";

async function request(path, { token, method = "GET", body } = {}) {
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  const response = await fetch(`${getApiBaseUrl()}/api${path}`, {
    method,
    headers: {
      ...(body && !isForm ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...(body ? { body: isForm ? body : JSON.stringify(body) } : {}),
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || data.message || `Yêu cầu thất bại (${response.status}).`);
  return data;
}

export function authenticate(email, password, register = false) {
  return request(register ? "/auth/register" : "/auth/login", { method: "POST", body: { email, password } });
}
export function getCurrentUser(token) { return request("/auth/me", { token }); }
export function logout(token) { return request("/auth/logout", { token, method: "POST" }); }
export function saveProfile(token, profile) { return request("/profile", { token, method: "PUT", body: profile }); }
export function getTasks(token) { return request("/tasks", { token }); }
export function createTask(token, task) { return request("/tasks", { token, method: "POST", body: task }); }
export function updateTask(token, id, patch) { return request(`/tasks/${id}`, { token, method: "PATCH", body: patch }); }
export function deleteTask(token, id) { return request(`/tasks/${id}`, { token, method: "DELETE" }); }

export function getMyDocuments(token) { return request("/my/documents", { token }); }
export function uploadMyDocument(token, file) {
  const form = new FormData(); form.append("file", file);
  return request("/my/documents", { token, method: "POST", body: form });
}
export function deleteMyDocument(token, fileName) {
  return request(`/my/documents/${encodeURIComponent(fileName)}`, { token, method: "DELETE" });
}
export function getMyWebSources(token) { return request("/my/web-sources", { token }); }
export function getMyWebSourceContent(token, fileName) { return request(`/my/web-sources/${encodeURIComponent(fileName)}`, { token }); }
export function addMyWebSource(token, source) { return request("/my/web-sources", { token, method: "POST", body: source }); }
export function deleteMyWebSource(token, fileName) { return request(`/my/web-sources/${encodeURIComponent(fileName)}`, { token, method: "DELETE" }); }
export async function openMyPdf(token, fileName) {
  const tab = window.open("about:blank", "_blank");
  if (!tab) throw new Error("Trình duyệt đã chặn cửa sổ mở tài liệu.");
  try {
    const response = await fetch(`${getApiBaseUrl()}/api/my/documents/pdf?file_name=${encodeURIComponent(fileName)}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error("Không mở được tài liệu riêng.");
    const url = URL.createObjectURL(await response.blob());
    tab.location.href = url;
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (error) {
    tab.close();
    throw error;
  }
}
